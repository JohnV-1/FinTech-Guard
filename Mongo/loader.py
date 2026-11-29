from collections import Counter, defaultdict
from datetime import datetime, timezone

from catalogs import FRAUD_RULES, risk_level_from_score


def parse_date(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def load(db, data):
    alerts_by_customer = defaultdict(list)
    alerts_by_account = defaultdict(list)
    alerts_by_card = defaultdict(list)

    for alert in data["alerts"]:
        alerts_by_customer[alert["customer_id"]].append(alert)
        alerts_by_account[alert["account_id"]].append(alert)
        alerts_by_card[alert["card_id"]].append(alert)

    accounts = []
    cards = []
    customers = []
    merchants = []
    transactions = []
    fraud_alerts = []

    # Cuentas bancarias
    for original in data["accounts"]:
        account = dict(original)
        restrictions = []

        if any(a["risk_score"] >= 70 for a in
               alerts_by_account[account["account_id"]]):
            restrictions.append({
                "restriction_type": "limite_transferencias",
                "restriction_reason": "Actividad sospechosa registrada",
                "active": True
            })

        account["account_status"] = (
            "restringida" if restrictions else "activa"
        )
        account["security_restrictions"] = restrictions
        accounts.append(account)

    # Tarjetas bancarias
    for i, original in enumerate(data["cards"]):
        card = dict(original)
        restrictions = []

        if card["card_status"] in ("robada", "fraude", "bloqueada"):
            restrictions.append({
                "restriction_type": "bloqueo_preventivo",
                "restriction_reason": "Estado de seguridad de la tarjeta",
                "active": True
            })

        if any(a["risk_score"] >= 70 for a in
               alerts_by_card[card["card_id"]]):
            restrictions.append({
                "restriction_type": "bloqueo_en_linea",
                "restriction_reason": "Alerta de fraude",
                "active": True
            })

        year = 2025 if card["card_status"] == "vencida" else 2027 + i % 4
        card["expiration_date"] = datetime(
            year, 1 + i % 12, 28, tzinfo=timezone.utc
        )
        card["security_restrictions"] = restrictions
        cards.append(card)

    # Expedientes de clientes
    for i, original in enumerate(data["customers"], 1):
        customer = dict(original)
        cid = customer["customer_id"]
        alerts = alerts_by_customer[cid]
        score = max((a["risk_score"] for a in alerts), default=0)

        customer["address"] = (
            f"Calle Ejemplo {100 + i}, {customer['city']}"
        )
        customer["risk_level"] = risk_level_from_score(score)
        customer["fraud_alert_count"] = len(alerts)

        customer["accounts"] = [
            {
                "account_id": a["account_id"],
                "account_type": a["account_type"],
                "account_status": a["account_status"]
            }
            for a in accounts if a["customer_id"] == cid
        ]

        customer["cards"] = [
            {
                "card_id": c["card_id"],
                "card_type": c["card_type"],
                "card_status": c["card_status"]
            }
            for c in cards if c["customer_id"] == cid
        ]

        customer["account_status"] = (
            "restringida"
            if any(a["account_status"] == "restringida"
                   for a in customer["accounts"])
            else "activa"
        )

        customers.append(customer)

    # Comercios con reportes de fraude
    purchase_map = {
        p["transaction_id"]: p for p in data["purchases"]
    }

    merchant_reports = Counter()
    merchant_scores = defaultdict(list)

    for alert in data["alerts"]:
        purchase = purchase_map.get(alert["related_transaction_id"])
        if purchase:
            mid = purchase["merchant_id"]
            merchant_reports[mid] += 1
            merchant_scores[mid].append(alert["risk_score"])

    for original in data["merchants"]:
        merchant = dict(original)
        mid = merchant["merchant_id"]
        merchant["fraud_report_count"] = merchant_reports[mid]
        score = max(merchant_scores[mid], default=0)
        merchant["risk_level"] = risk_level_from_score(score)
        merchants.append(merchant)

    # Compras
    for original in data["purchases"]:
        transaction = dict(original)
        transaction["transaction_type"] = "compra_tarjeta"
        transaction["transaction_date"] = parse_date(original["timestamp"])
        transaction["risk_level"] = risk_level_from_score(original["risk_score"])
        transactions.append(transaction)

    account_map = {
        a["account_id"]: a["customer_id"] for a in accounts
    }

    # Transferencias SPEI
    for original in data["spei"]:
        transaction = dict(original)
        aid = original["from_account"]

        if aid not in account_map:
            aid = original["to_account"]

        transaction.update({
            "transaction_id": original["transfer_id"],
            "account_id": aid,
            "customer_id": account_map.get(aid),
            "transaction_type": "transferencia_spei",
            "transaction_date": parse_date(original["timestamp"]),
            "risk_level": risk_level_from_score(original["risk_score"]),
            "status": "aprobada"
        })
        transactions.append(transaction)

    # Retiros en cajero
    for original in data["atm_withdrawals"]:
        transaction = dict(original)
        transaction.update({
            "transaction_id": original["withdrawal_id"],
            "customer_id": account_map.get(original["account_id"]),
            "transaction_type": "retiro_cajero",
            "transaction_date": parse_date(original["timestamp"]),
            "risk_level": risk_level_from_score(original["risk_score"]),
            "status": "aprobada"
        })
        transactions.append(transaction)

    # Alertas de fraude
    for original in data["alerts"]:
        alert = dict(original)
        alert["risk_level"] = original["severity"]
        alert["detected_at"] = parse_date(original["timestamp"])
        alert["evidence"] = [
            {
                "evidence_type": "actividad_sospechosa",
                "details": original["description"]
            }
        ]
        fraud_alerts.append(alert)

    fraud_rules = [
        {"rule_id": rule_id, **rule}
        for rule_id, rule in FRAUD_RULES.items()
    ]

    collections = {
        "customers": ("customer_id", customers),
        "accounts": ("account_id", accounts),
        "cards": ("card_id", cards),
        "merchants": ("merchant_id", merchants),
        "transactions": ("transaction_id", transactions),
        "fraud_alerts": ("alert_id", fraud_alerts),
        "fraud_rules": ("rule_id", fraud_rules)
    }

    # Carga de documentos sin duplicar identificadores
    for name, (key, documents) in collections.items():
        collection = db[name]
        collection.create_index(key, unique=True)

        for document in documents:
            collection.replace_one(
                {key: document[key]}, document, upsert=True
            )

        print(f"  {name}: {collection.count_documents({})} documentos")

    # Indices para los requerimientos funcionales
    db.customers.create_index([
        ("risk_level", 1),
        ("fraud_alert_count", 1)
    ])

    db.cards.create_index("customer_id")

    db.merchants.create_index([
        ("city", 1),
        ("risk_level", 1)
    ])

    db.accounts.create_index([
        ("security_restrictions.restriction_type", 1),
        ("security_restrictions.active", 1)
    ])

    db.transactions.create_index([
        ("transaction_date", 1),
        ("risk_level", 1)
    ])

    print("Indices de MongoDB creados correctamente.")
