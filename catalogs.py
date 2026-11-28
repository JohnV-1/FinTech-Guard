"""Catálogos de valores fijos. Todos en español, minúsculas y sin acentos.

Los usan el generador de datos y las consultas, así no hay mezclas como "alto"/"alta".
"""

RISK_LEVELS = ["bajo", "medio", "alto"]
CARD_STATUS = ["activa", "bloqueada", "robada", "fraude", "vencida"]
ACCOUNT_STATUS = ["activa", "restringida", "bloqueada", "cerrada"]
CUSTOMER_STATUS = ["activo", "en_revision", "suspendido"]
TRANSACTION_STATUS = ["aprobada", "rechazada"]
CHANNELS = ["presencial", "en_linea"]
TRANSACTION_TYPES = ["compra_tarjeta", "transferencia_spei", "retiro_cajero"]
LOGIN_RESULTS = ["exitoso", "fallido"]
ENTITY_TYPES = ["cliente", "cuenta", "tarjeta"]
RESTRICTION_TYPES = ["bloqueo_preventivo", "limite_transferencias", "bloqueo_en_linea"]
CONTACT_TYPES = ["telefono", "email"]
DOC_TYPES = ["rfc", "curp", "ine"]
CUSTOMER_KINDS = ["fisica", "moral"]

# Reglas del "motor de reglas" simulado que genera las alertas
FRAUD_RULES = {
    "RULE-01": {"alert_type": "monto_inusual", "name": "Monto inusual",
                "description": "Compra o transferencia mayor a 15,000 pesos"},
    "RULE-02": {"alert_type": "horario_inusual", "name": "Horario inusual",
                "description": "Compra en línea entre las 00:00 y las 05:00"},
    "RULE-03": {"alert_type": "compras_rapidas", "name": "Compras rápidas",
                "description": "5 o más compras de una tarjeta en menos de 15 minutos"},
    "RULE-04": {"alert_type": "cuenta_concentradora", "name": "Cuenta concentradora",
                "description": "Una cuenta recibe SPEI de muchos orígenes distintos en pocos días"},
    "RULE-05": {"alert_type": "retiro_inusual", "name": "Retiro inusual",
                "description": "Retiros en cajero en ciudades distintas en pocos días"},
    "RULE-06": {"alert_type": "acceso_sospechoso", "name": "Acceso sospechoso",
                "description": "Varios intentos fallidos y luego acceso desde un dispositivo nuevo"},
}


def risk_level_from_score(score):
    """Convierte un risk_score (0 a 100) en su etiqueta.

    0-39 bajo, 40-69 medio, 70-100 alto. Así Cassandra (que guarda el número)
    y MongoDB (que guarda la etiqueta) siempre coinciden.
    """
    if score >= 70:
        return "alto"
    if score >= 40:
        return "medio"
    return "bajo"
