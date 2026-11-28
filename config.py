from datetime import date, timedelta, timezone
from pathlib import Path

# conexiones
CASSANDRA_HOSTS = ["127.0.0.1"]
CASSANDRA_PORT = 9042
CASSANDRA_KEYSPACE = "fintech_guard"

MONGO_URI = "mongodb://localhost:27017/"
MONGO_DB = "fintech_guard"

DGRAPH_GRPC = "localhost:9080"

# datos de prueba
DATA_DIR = Path(__file__).parent / "data"
SEED = 42

# fecha que tomamos como "hoy" porque los datos son de octubre 2026
REFERENCE_DATE = date(2026, 10, 31)

# hora de mexico (UTC-6)
MX_TZ = timezone(timedelta(hours=-6))
