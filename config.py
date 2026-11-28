"""Configuración compartida por todo el proyecto (puertos, nombres y fechas)."""
from datetime import date, timedelta, timezone
from pathlib import Path

# --- Conexiones ---
CASSANDRA_HOSTS = ["127.0.0.1"]
CASSANDRA_PORT = 9042
CASSANDRA_KEYSPACE = "fintech_guard"

MONGO_URI = "mongodb://localhost:27017/"
MONGO_DB = "fintech_guard"

DGRAPH_GRPC = "localhost:9080"

# --- Datos de prueba ---
DATA_DIR = Path(__file__).parent / "data"
SEED = 42  # misma semilla = mismos datos cada vez que se genera

# Fecha que la app toma como "hoy". Los datos son de octubre de 2026,
# así que si usáramos la fecha real las consultas de "últimos 7 días" saldrían vacías.
REFERENCE_DATE = date(2026, 10, 31)

# --- Zona horaria ---
# Los timestamps se guardan en UTC. Los campos que agrupan por día o por mes
# (alert_date, transaction_date, transfer_month...) se calculan en hora de México.
# La Ciudad de México no tiene horario de verano desde 2022, así que es UTC-6 fijo.
MX_TZ = timezone(timedelta(hours=-6))
