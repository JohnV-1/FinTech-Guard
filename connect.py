import time

from cassandra.cluster import Cluster
from pymongo import MongoClient
import pydgraph

import config


def connect_cassandra(retries=12, wait_seconds=5):
    # se reintenta porque cassandra tarda en arrancar en docker
    for attempt in range(1, retries + 1):
        try:
            cluster = Cluster(config.CASSANDRA_HOSTS, port=config.CASSANDRA_PORT)
            session = cluster.connect()
            session.execute(f"""
                CREATE KEYSPACE IF NOT EXISTS {config.CASSANDRA_KEYSPACE}
                WITH replication = {{'class': 'SimpleStrategy', 'replication_factor': 1}}
            """)
            session.set_keyspace(config.CASSANDRA_KEYSPACE)
            print("Conexión exitosa a Cassandra.")
            return session
        except Exception as e:
            print(f"Cassandra todavía no responde (intento {attempt}/{retries}): {e}")
            time.sleep(wait_seconds)
    print("No se pudo conectar a Cassandra.")
    return None


def connect_mongo():
    try:
        client = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")
        db = client[config.MONGO_DB]
        print("Conexión exitosa a MongoDB.")
        return db
    except Exception as e:
        print(f"Error conectando a MongoDB: {e}")
        return None


def connect_dgraph():
    try:
        stub = pydgraph.DgraphClientStub(config.DGRAPH_GRPC)
        client = pydgraph.DgraphClient(stub)

        # consulta sencilla para comprobar la conexion
        txn = client.txn(read_only=True)
        try:
            txn.query("{ test(func: uid(0x1)) { uid } }")
        finally:
            txn.discard()

        print("Conexión exitosa a Dgraph.")
        return client
    except Exception as e:
        print(f"Error conectando a Dgraph: {e}")
        return None


if __name__ == "__main__":
    connect_cassandra()
    connect_mongo()
    connect_dgraph()
