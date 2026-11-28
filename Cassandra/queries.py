"""Las 8 consultas de Cassandra (requerimientos 1 a 8).

Todas leen UNA sola partición: siempre se da la partition key completa y, si hace falta,
un rango sobre la clustering key. Por eso no se usan índices secundarios ni ALLOW FILTERING.

Las fechas que escribe el analista están en hora de México; se convierten a UTC para consultar
y los resultados se muestran otra vez en hora de México.
"""
from datetime import date, datetime, timedelta, timezone

from config import MX_TZ, REFERENCE_DATE


# ---------- utilidades de fechas ----------
def mx_to_utc(text):
    """'2026-10-15 14:00' (hora de México) -> datetime en UTC."""
    local = datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=MX_TZ)
    return local.astimezone(timezone.utc)


def day_start_utc(d):
    """Inicio de un día de México (00:00) expresado en UTC."""
    return datetime(d.year, d.month, d.day, tzinfo=MX_TZ).astimezone(timezone.utc)


def to_mx(ts):
    """Cassandra regresa los timestamps en UTC sin zona; los mostramos en hora de México."""
    return ts.replace(tzinfo=timezone.utc).astimezone(MX_TZ).strftime("%Y-%m-%d %H:%M:%S")


def months_between(start_d, end_d):
    """Meses 'YYYY-MM' que cubre un rango de fechas (para consultar 1 o 2 particiones)."""
    months, y, m = [], start_d.year, start_d.month
    while (y, m) <= (end_d.year, end_d.month):
        months.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return months


# ---------- Req. 1: últimas 50 transacciones de una tarjeta ----------
def ultimas_transacciones_tarjeta(session, card_id):
    # Partición = card_id. Como la clustering key está en orden DESC,
    # las primeras 50 filas de la partición ya son las más recientes.
    rows = session.execute("""
        SELECT card_id, transaction_timestamp, transaction_id, merchant_name, amount,
               channel, status, risk_score
        FROM transactions_by_card
        WHERE card_id = %s
        LIMIT 50""", (card_id,))
    return [{**r._asdict(), "transaction_timestamp": to_mx(r.transaction_timestamp)} for r in rows]


# ---------- Req. 2: transacciones de una tarjeta en una ventana de tiempo ----------
def transacciones_tarjeta_ventana(session, card_id, inicio, fin):
    # Misma partición; el rango se aplica sobre la clustering key transaction_timestamp.
    # ORDER BY ASC invierte el orden guardado, que Cassandra permite sobre la clustering key.
    rows = session.execute("""
        SELECT card_id, transaction_timestamp, transaction_id, merchant_name, amount, status
        FROM transactions_by_card
        WHERE card_id = %s
          AND transaction_timestamp >= %s AND transaction_timestamp <= %s
        ORDER BY transaction_timestamp ASC""", (card_id, mx_to_utc(inicio), mx_to_utc(fin)))
    return [{**r._asdict(), "transaction_timestamp": to_mx(r.transaction_timestamp)} for r in rows]


# ---------- Req. 3: SPEI enviadas por una cuenta en un mes ----------
def spei_enviadas_mes(session, account_id, mes):
    # Partition key compuesta (account_id, transfer_month): una partición por cuenta y mes.
    rows = session.execute("""
        SELECT account_id, transfer_timestamp, transfer_id, destination_account, destination_bank,
               amount, concept, risk_score
        FROM spei_sent_by_account_month
        WHERE account_id = %s AND transfer_month = %s
        LIMIT 100""", (account_id, mes))
    return [{**r._asdict(), "transfer_timestamp": to_mx(r.transfer_timestamp)} for r in rows]


# ---------- Req. 4: SPEI recibidas por una cuenta en un rango de fechas ----------
def spei_recibidas_rango(session, account_id, desde, hasta):
    # El rango puede cruzar de un mes a otro, así que se consulta cada mes (máximo 2 particiones),
    # se juntan los resultados, se ordenan del más reciente al más antiguo y se dejan 100.
    d1 = date.fromisoformat(desde)
    d2 = date.fromisoformat(hasta)
    if (d2 - d1).days > 31:
        raise ValueError("El rango máximo es de 31 días.")
    start, end = day_start_utc(d1), day_start_utc(d2 + timedelta(days=1))
    result = []
    for mes in months_between(d1, d2):
        rows = session.execute("""
            SELECT account_id, received_timestamp, transfer_id, origin_account, origin_bank, amount, risk_score
            FROM spei_received_by_account_month
            WHERE account_id = %s AND received_month = %s
              AND received_timestamp >= %s AND received_timestamp < %s""",
            (account_id, mes, start, end))
        result.extend(rows)
    result.sort(key=lambda r: r.received_timestamp, reverse=True)
    return [{**r._asdict(), "received_timestamp": to_mx(r.received_timestamp)} for r in result[:100]]


# ---------- Req. 5: retiros en cajero de los últimos 7 días ----------
def retiros_ultimos_7_dias(session, account_id):
    # "Hoy" es REFERENCE_DATE (config.py). Se consulta del inicio de hace 7 días
    # hasta el final de hoy, con límite inferior y superior sobre la clustering key.
    start = day_start_utc(REFERENCE_DATE - timedelta(days=7))
    end = day_start_utc(REFERENCE_DATE + timedelta(days=1))
    rows = session.execute("""
        SELECT account_id, withdrawal_timestamp, withdrawal_id, card_id, atm_id, atm_city, amount
        FROM atm_withdrawals_by_account
        WHERE account_id = %s
          AND withdrawal_timestamp >= %s AND withdrawal_timestamp < %s""", (account_id, start, end))
    return [{**r._asdict(), "withdrawal_timestamp": to_mx(r.withdrawal_timestamp)} for r in rows]


# ---------- Req. 6: últimos 30 inicios de sesión de un cliente ----------
def ultimos_logins(session, customer_id):
    rows = session.execute("""
        SELECT customer_id, login_timestamp, device_id, ip_address, city, login_result
        FROM logins_by_customer
        WHERE customer_id = %s
        LIMIT 30""", (customer_id,))
    return [{**r._asdict(), "login_timestamp": to_mx(r.login_timestamp)} for r in rows]


# ---------- Req. 7: alertas de un día por severidad ----------
def alertas_dia_severidad(session, dia, severidad):
    # Partition key compuesta (alert_date, severity): si solo fuera severity,
    # todas las alertas "alto" de la historia quedarían en una sola partición gigante.
    rows = session.execute("""
        SELECT alert_date, severity, alert_timestamp, alert_id, rule_id, entity_type, entity_id, risk_score
        FROM fraud_alerts_by_day_severity
        WHERE alert_date = %s AND severity = %s
        LIMIT 200""", (date.fromisoformat(dia), severidad))
    return [{**r._asdict(), "alert_date": str(r.alert_date), "alert_timestamp": to_mx(r.alert_timestamp)}
            for r in rows]


# ---------- Req. 8: transacciones en un comercio durante un día ----------
def transacciones_comercio_dia(session, merchant_id, dia):
    # Partition key compuesta (merchant_id, transaction_date): un comercio grande
    # tendría miles de compras, así que su información se divide por día.
    rows = session.execute("""
        SELECT merchant_id, transaction_date, transaction_timestamp, transaction_id, card_id,
               amount, status, risk_score
        FROM transactions_by_merchant_day
        WHERE merchant_id = %s AND transaction_date = %s
        LIMIT 200""", (merchant_id, date.fromisoformat(dia)))
    return [{**r._asdict(), "transaction_date": str(r.transaction_date),
             "transaction_timestamp": to_mx(r.transaction_timestamp)} for r in rows]
