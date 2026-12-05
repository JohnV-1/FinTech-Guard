# genera los datos de prueba y los carga en las bases
# python populate.py            -> todas
# python populate.py cassandra  -> solo cassandra
import sys

from connect import connect_cassandra, connect_dgraph
from generator import generate_all


def populate_cassandra(data):
    from Cassandra.loader import load
    session = connect_cassandra()
    if session is None:
        return
    print("\nCargando Cassandra...")
    load(session, data)


def populate_mongo(data):
    from connect import connect_mongo
    from Mongo.loader import load

    db = connect_mongo()
    if db is None:
        return

    print("\nCargando MongoDB...")
    load(db, data)


def populate_dgraph(data):
    from Dgraph.loader import load
    client = connect_dgraph()
    if client is None:
        return
    print("\nCargando Dgraph...")
    load(client, data)


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "todas"
    print("Generando datos de prueba en data/ ...")
    data = generate_all()
    if target in ("todas", "cassandra"):
        populate_cassandra(data)
    if target in ("todas", "mongo"):
        populate_mongo(data)
    if target in ("todas", "dgraph"):
        populate_dgraph(data)
    print("\nListo.")