"""Genera los datos de prueba y los carga en las bases de datos.

Uso:
    python populate.py              genera data/*.json y carga todas las bases disponibles
    python populate.py cassandra    genera los datos y carga solo Cassandra
"""
import sys

from connect import connect_cassandra
from generator import generate_all


def populate_cassandra(data):
    from Cassandra.loader import load
    session = connect_cassandra()
    if session is None:
        return
    print("\nCargando Cassandra...")
    load(session, data)


def populate_mongo(data):
    # Pendiente: Mongo/loader.py (colecciones e índices)
    print("\nMongoDB: carga pendiente de implementar.")


def populate_dgraph(data):
    # Pendiente: Dgraph/loader.py (esquema y mutaciones)
    print("\nDgraph: carga pendiente de implementar.")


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
