"""Crea las tablas de Cassandra y carga los datos de prueba desde data/*.json."""
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from cassandra.concurrent import execute_concurrent_with_args

from config import MX_TZ

SCHEMA_FILE = Path(__file__).parent / "schema.cql"


def parse_ts(utc_str):
    """'2026-10-15T20:31:00Z' -> datetime en UTC (así lo guarda Cassandra)."""
    return datetime.strptime(utc_str, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def mx_date(ts):
    """Día en hora de México. Se usa como bucket de día (alert_date, transaction_date)."""
    return ts.astimezone(MX_TZ).date()


def mx_month(ts):
    """Mes en hora de México con formato 'YYYY-MM'. Bucket de mes para las tablas SPEI."""
    return ts.astimezone(MX_TZ).strftime("%Y-%m")


def create_schema(session):
    """Ejecuta schema.cql sentencia por sentencia."""
    text = SCHEMA_FILE.read_text(encoding="utf-8")
    lines = [l for l in text.splitlines() if not l.strip().startswith("--")]
    for statement in "\n".join(lines).split(";"):
        if statement.strip():
            session.execute(statement)
    print("  Esquema de Cassandra creado (keyspace y 7 tablas).")


def insert_many(session, cql, rows, table):
    """Inserta muchas filas con una consulta preparada, en paralelo."""
    prepared = session.prepare(cql)
    execute_concurrent_with_args(session, prepared, rows, concurrency=50, raise_on_first_error=True)
    print(f"  {table}: {len(rows)} filas")


def load(session, data):
    create_schema(session)
    purchases, spei = data["purchases"], data["spei"]
    internal = {a["account_id"] for a in data["accounts"]}

    # Una misma compra se guarda en dos tablas (desnormalización):
    # por tarjeta (Req. 1 y 2) y por comercio y día (Req. 8).
    insert_many(session, """
        INSERT INTO transactions_by_card (card_id, transaction_timestamp, transaction_id, account_id,
            merchant_id, merchant_name, amount, channel, status, risk_score)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [(p["card_id"], parse_ts(p["timestamp"]), p["transaction_id"], p["account_id"], p["merchant_id"],
          p["merchant_name"], Decimal(str(p["amount"])), p["channel"], p["status"], p["risk_score"])
         for p in purchases], "transactions_by_card")

    insert_many(session, """
        INSERT INTO transactions_by_merchant_day (merchant_id, transaction_date, transaction_timestamp,
            transaction_id, card_id, amount, status, risk_score)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        [(p["merchant_id"], mx_date(parse_ts(p["timestamp"])), parse_ts(p["timestamp"]),
          p["transaction_id"], p["card_id"], Decimal(str(p["amount"])), p["status"], p["risk_score"])
         for p in purchases], "transactions_by_merchant_day")

    # Una transferencia entre dos cuentas del banco aparece como enviada y como recibida.
    insert_many(session, """
        INSERT INTO spei_sent_by_account_month (account_id, transfer_month, transfer_timestamp, transfer_id,
            destination_account, destination_bank, amount, concept, risk_score)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [(s["from_account"], mx_month(parse_ts(s["timestamp"])), parse_ts(s["timestamp"]), s["transfer_id"],
          s["to_account"], s["to_bank"], Decimal(str(s["amount"])), s["concept"], s["risk_score"])
         for s in spei if s["from_account"] in internal], "spei_sent_by_account_month")

    insert_many(session, """
        INSERT INTO spei_received_by_account_month (account_id, received_month, received_timestamp,
            transfer_id, origin_account, origin_bank, amount, risk_score)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        [(s["to_account"], mx_month(parse_ts(s["timestamp"])), parse_ts(s["timestamp"]), s["transfer_id"],
          s["from_account"], s["from_bank"], Decimal(str(s["amount"])), s["risk_score"])
         for s in spei if s["to_account"] in internal], "spei_received_by_account_month")

    insert_many(session, """
        INSERT INTO atm_withdrawals_by_account (account_id, withdrawal_timestamp, withdrawal_id,
            card_id, atm_id, atm_city, amount)
        VALUES (?, ?, ?, ?, ?, ?, ?)""",
        [(w["account_id"], parse_ts(w["timestamp"]), w["withdrawal_id"], w["card_id"], w["atm_id"],
          w["atm_city"], Decimal(str(w["amount"]))) for w in data["atm_withdrawals"]],
        "atm_withdrawals_by_account")

    insert_many(session, """
        INSERT INTO logins_by_customer (customer_id, login_timestamp, login_id, device_id,
            ip_address, city, login_result)
        VALUES (?, ?, ?, ?, ?, ?, ?)""",
        [(l["customer_id"], parse_ts(l["timestamp"]), l["login_id"], l["device_id"], l["ip_address"],
          l["city"], l["login_result"]) for l in data["logins"]], "logins_by_customer")

    insert_many(session, """
        INSERT INTO fraud_alerts_by_day_severity (alert_date, severity, alert_timestamp, alert_id,
            rule_id, entity_type, entity_id, customer_id, risk_score)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [(mx_date(parse_ts(a["timestamp"])), a["severity"], parse_ts(a["timestamp"]), a["alert_id"],
          a["rule_id"], a["entity_type"], a["entity_id"], a["customer_id"], a["risk_score"])
         for a in data["alerts"]], "fraud_alerts_by_day_severity")
