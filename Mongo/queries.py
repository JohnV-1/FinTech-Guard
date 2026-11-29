from datetime import datetime

from config import MX_TZ


# Requerimiento 1
def expediente_cliente(db, customer_id):
    return list(db.customers.find(
        {"customer_id": customer_id},
        {
            "_id": 0,
            "customer_id": 1,
            "full_name": 1,
            "email": 1,
            "phone": 1,
            "address": 1,
            "accounts": 1,
            "cards": 1,
            "risk_level": 1
        }
    ))


# Requerimiento 2
def clientes_riesgo_alto(db):
    return list(db.customers.find(
        {
            "risk_level": "alto",
            "fraud_alert_count": {"$gte": 1}
        },
        {
            "_id": 0,
            "customer_id": 1,
            "full_name": 1,
            "risk_level": 1,
            "fraud_alert_count": 1,
            "account_status": 1
        }
    ).sort("fraud_alert_count", -1))


# Requerimiento 3
def tarjetas_cliente(db, customer_id):
    return list(db.cards.find(
        {"customer_id": customer_id},
        {
            "_id": 0,
            "card_id": 1,
            "customer_id": 1,
            "card_type": 1,
            "card_status": 1,
            "expiration_date": 1,
            "security_restrictions": 1
        }
    ))


# Requerimiento 4
def comercios_sospechosos(db, city):
    return list(db.merchants.find(
        {
            "city": city,
            "risk_level": "alto",
            "fraud_report_count": {"$gte": 1}
        },
        {
            "_id": 0,
            "merchant_id": 1,
            "merchant_name": 1,
            "city": 1,
            "business_category": 1,
            "risk_level": 1,
            "fraud_report_count": 1
        }
    ).sort("fraud_report_count", -1))


# Requerimiento 5
def cuentas_restringidas(db, restriction_type):
    return list(db.accounts.aggregate([
        {
            "$match": {
                "security_restrictions": {
                    "$elemMatch": {
                        "restriction_type": restriction_type,
                        "active": True
                    }
                }
            }
        },
        {"$unwind": "$security_restrictions"},
        {
            "$match": {
                "security_restrictions.restriction_type": restriction_type,
                "security_restrictions.active": True
            }
        },
        {
            "$project": {
                "_id": 0,
                "account_id": 1,
                "customer_id": 1,
                "account_type": 1,
                "account_status": 1,
                "restriction_type":
                    "$security_restrictions.restriction_type",
                "restriction_reason":
                    "$security_restrictions.restriction_reason"
            }
        }
    ]))


def limites_mes(month):
    start = datetime.strptime(month, "%Y-%m").replace(tzinfo=MX_TZ)

    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1)
    else:
        end = start.replace(month=start.month + 1)

    return start, end


# Requerimiento 6 - Agregacion
def transacciones_sospechosas(db, month):
    start, end = limites_mes(month)

    return list(db.transactions.aggregate([
        {
            "$match": {
                "risk_level": "alto",
                "transaction_date": {
                    "$gte": start,
                    "$lt": end
                }
            }
        },
        {
            "$group": {
                "_id": "$transaction_type",
                "total_suspicious_transactions": {"$sum": 1}
            }
        },
        {
            "$project": {
                "_id": 0,
                "transaction_type": "$_id",
                "total_suspicious_transactions": 1
            }
        },
        {"$sort": {"total_suspicious_transactions": -1}}
    ]))


# Requerimiento 7 - Agregacion
def monto_promedio_riesgo(db, desde, hasta):
    start = datetime.strptime(desde, "%Y-%m-%d").replace(tzinfo=MX_TZ)
    end = datetime.strptime(hasta, "%Y-%m-%d").replace(tzinfo=MX_TZ)

    if end <= start:
        raise ValueError("La fecha final debe ser posterior a la inicial")

    return list(db.transactions.aggregate([
        {
            "$match": {
                "transaction_date": {
                    "$gte": start,
                    "$lt": end
                }
            }
        },
        {
            "$group": {
                "_id": "$risk_level",
                "average_amount": {"$avg": "$amount"},
                "transaction_count": {"$sum": 1}
            }
        },
        {
            "$project": {
                "_id": 0,
                "risk_level": "$_id",
                "average_amount": {
                    "$round": ["$average_amount", 2]
                },
                "transaction_count": 1
            }
        },
        {"$sort": {"average_amount": -1}}
    ]))


# Requerimiento 8
def detalle_alerta(db, alert_id):
    return list(db.fraud_alerts.aggregate([
        {"$match": {"alert_id": alert_id}},
        {
            "$lookup": {
                "from": "fraud_rules",
                "localField": "rule_id",
                "foreignField": "rule_id",
                "as": "rule"
            }
        },
        {
            "$project": {
                "_id": 0,
                "alert_id": 1,
                "customer_id": 1,
                "account_id": 1,
                "alert_type": 1,
                "risk_level": 1,
                "description": 1,
                "detected_at": 1,
                "related_transaction_id": 1,
                "evidence": 1,
                "rule_id": 1,
                "rule": {
                    "$map": {
                        "input": "$rule",
                        "as": "r",
                        "in": {
                            "name": "$$r.name",
                            "description": "$$r.description"
                        }
                    }
                }
            }
        }
    ]))
