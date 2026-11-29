# crea el esquema de dgraph y carga los nodos y aristas a partir de data/*.json
from pathlib import Path

import pydgraph

SCHEMA_FILE = Path(__file__).parent / "schema.dql"


def build_nodes(data):
    # cada nodo se identifica con "_:<id>" (nodo en blanco). dgraph le asigna un uid real al guardar.
    # como todo va en una sola mutacion, las aristas pueden apuntar a esos nombres
    nodes = {}
    for c in data["customers"]:
        nodes[c["customer_id"]] = {"dgraph.type": "Customer", "customer_id": c["customer_id"],
                                   "full_name": c["full_name"]}
    for a in data["accounts"]:
        nodes[a["account_id"]] = {"dgraph.type": "Account", "account_id": a["account_id"]}
    for card in data["cards"]:
        nodes[card["card_id"]] = {"dgraph.type": "Card", "card_id": card["card_id"],
                                  "status": card["card_status"]}
    for m in data["merchants"]:
        nodes[m["merchant_id"]] = {"dgraph.type": "Merchant", "merchant_id": m["merchant_id"],
                                   "merchant_name": m["merchant_name"]}
    for d in data["devices"]:
        nodes[d["device_id"]] = {"dgraph.type": "Device", "device_id": d["device_id"]}

    # un set de (origen, arista, destino) para no repetir aristas:
    # 10 compras de la misma tarjeta en el mismo comercio son una sola arista used_at
    edges = set()
    for a in data["accounts"]:
        edges.add((a["customer_id"], "owns_account", a["account_id"]))
    for card in data["cards"]:
        edges.add((card["customer_id"], "owns_card", card["card_id"]))
    # un cliente "usa" un dispositivo si inicio sesion desde el
    for login in data["logins"]:
        edges.add((login["customer_id"], "used_device", login["device_id"]))
    # una tarjeta "se usa" en un comercio si hubo al menos una compra
    for p in data["purchases"]:
        edges.add((p["card_id"], "used_at", p["merchant_id"]))
    # solo transferencias entre cuentas de nuestro banco; las EXT- no son nodos del grafo
    for s in data["spei"]:
        if s["from_account"] in nodes and s["to_account"] in nodes:
            edges.add((s["from_account"], "transferred_to", s["to_account"]))

    for src, predicate, dst in sorted(edges):
        nodes[src].setdefault(predicate, []).append({"uid": f"_:{dst}"})

    result = [{"uid": f"_:{node_id}", **attrs} for node_id, attrs in nodes.items()]
    return result, len(edges)


def load(client, data):
    # se borra todo para que cargar dos veces no duplique nodos
    client.alter(pydgraph.Operation(drop_all=True))
    client.alter(pydgraph.Operation(schema=SCHEMA_FILE.read_text(encoding="utf-8")))
    print("  Esquema de Dgraph creado (5 tipos de nodo, 5 aristas).")

    nodes, n_edges = build_nodes(data)
    txn = client.txn()
    try:
        txn.mutate(set_obj=nodes, commit_now=True)
    finally:
        txn.discard()
    print(f"  {len(nodes)} nodos y {n_edges} aristas cargados")
