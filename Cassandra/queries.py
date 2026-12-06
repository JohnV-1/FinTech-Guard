# consultas de cassandra (req 1 a 8)
# las fechas que escribe el usuario son hora de mexico, se pasan a UTC para consultar
from datetime import date, datetime, timedelta, timezone

from config import MX_TZ, REFERENCE_DATE


def mx_to_utc(text):
    local = datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=MX_TZ)
    return local.astimezone(timezone.utc)


# 00:00 de un dia de mexico en UTC
def day_start_utc(d):
    return datetime(d.year, d.month, d.day, tzinfo=MX_TZ).astimezone(timezone.utc)


# cassandra regresa UTC, lo mostramos en hora de mexico
def to_mx(ts):
    return ts.replace(tzinfo=timezone.utc).astimezone(MX_TZ).strftime("%Y-%m-%d %H:%M:%S")


# meses 'YYYY-MM' entre dos fechas
def months_between(start_d, end_d):
    months, y, m = [], start_d.year, start_d.month
    while (y, m) <= (end_d.year, end_d.month):
        months.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return months


# req 1: ultimas 50 transacciones de una tarjeta
def ultimas_transacciones_tarjeta(session, card_id):
    # ya estan ordenadas DESC, con LIMIT salen las mas recientes
    rows = session.execute("""
        SELECT card_id, transaction_timestamp, transaction_id, merchant_name, amount,
               channel, status, risk_score
        FROM transactions_by_card
        WHERE card_id = %s
        LIMIT 50""", (card_id,))
    return [{**r._asdict(), "transaction_timestamp": to_mx(r.transaction_timestamp)} for r in rows]


# req 2: transacciones de una tarjeta en una ventana de tiempo
def transacciones_tarjeta_ventana(session, card_id, inicio, fin):
    rows = session.execute("""
        SELECT card_id, transaction_timestamp, transaction_id, merchant_name, amount, status
        FROM transactions_by_card
        WHERE card_id = %s
          AND transaction_timestamp >= %s AND transaction_timestamp <= %s
        ORDER BY transaction_timestamp ASC""", (card_id, mx_to_utc(inicio), mx_to_utc(fin)))
    return [{**r._asdict(), "transaction_timestamp": to_mx(r.transaction_timestamp)} for r in rows]


# req 3: spei enviadas por una cuenta en un mes
def spei_enviadas_mes(session, account_id, mes):
    rows = session.execute("""
        SELECT account_id, transfer_timestamp, transfer_id, destination_account, destination_bank,
               amount, concept, risk_score
        FROM spei_sent_by_account_month
        WHERE account_id = %s AND transfer_month = %s
        LIMIT 100""", (account_id, mes))
    return [{**r._asdict(), "transfer_timestamp": to_mx(r.transfer_timestamp)} for r in rows]


# req 4: spei recibidas por una cuenta en un rango de fechas
def spei_recibidas_rango(session, account_id, desde, hasta):
    # si el rango cruza de un mes a otro se consultan los dos meses y se juntan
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


# req 5: retiros en cajero de los ultimos 7 dias
def retiros_ultimos_7_dias(session, account_id):
    # "hoy" es REFERENCE_DATE
    start = day_start_utc(REFERENCE_DATE - timedelta(days=7))
    end = day_start_utc(REFERENCE_DATE + timedelta(days=1))
    rows = session.execute("""
        SELECT account_id, withdrawal_timestamp, withdrawal_id, card_id, atm_id, atm_city, amount
        FROM atm_withdrawals_by_account
        WHERE account_id = %s
          AND withdrawal_timestamp >= %s AND withdrawal_timestamp < %s""", (account_id, start, end))
    return [{**r._asdict(), "withdrawal_timestamp": to_mx(r.withdrawal_timestamp)} for r in rows]


# req 6: ultimos 30 inicios de sesion de un cliente
def ultimos_logins(session, customer_id):
    rows = session.execute("""
        SELECT customer_id, login_timestamp, device_id, ip_address, city, login_result
        FROM logins_by_customer
        WHERE customer_id = %s
        LIMIT 30""", (customer_id,))
    return [{**r._asdict(), "login_timestamp": to_mx(r.login_timestamp)} for r in rows]


# req 7: alertas de un dia por severidad
def alertas_dia_severidad(session, dia, severidad):
    rows = session.execute("""
        SELECT alert_date, severity, alert_timestamp, alert_id, rule_id, entity_type, entity_id, risk_score
        FROM fraud_alerts_by_day_severity
        WHERE alert_date = %s AND severity = %s
        LIMIT 200""", (date.fromisoformat(dia), severidad))
    return [{**r._asdict(), "alert_date": str(r.alert_date), "alert_timestamp": to_mx(r.alert_timestamp)}
            for r in rows]


# req 8: transacciones en un comercio en un dia
def transacciones_comercio_dia(session, merchant_id, dia):
    rows = session.execute("""
        SELECT merchant_id, transaction_date, transaction_timestamp, transaction_id, card_id,
               amount, status, risk_score
        FROM transactions_by_merchant_day
        WHERE merchant_id = %s AND transaction_date = %s
        LIMIT 200""", (merchant_id, date.fromisoformat(dia)))
    return [{**r._asdict(), "transaction_date": str(r.transaction_date),
             "transaction_timestamp": to_mx(r.transaction_timestamp)} for r in rows]
