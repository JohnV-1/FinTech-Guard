# consultas de dgraph (opciones 17 a 24 del menu)
# dgraph responde "quien esta conectado con quien".
# las reglas de tiempo y de cantidad ("en 48 horas", "5 veces") se dejan a cassandra
import json


def run(client, query, variables=None):
    # consulta de solo lectura; las variables ($id) evitan armar el texto concatenando strings
    txn = client.txn(read_only=True)
    try:
        res = txn.query(query, variables=variables)
        return json.loads(res.json)
    finally:
        txn.discard()


def owner(node):
    # ~owns_account regresa una lista con el cliente duenio de la cuenta
    owners = node.get("dueno", [])
    return owners[0] if owners else {}


# 17: clientes que comparten un dispositivo
def clientes_por_dispositivo(client, device_id):
    # se entra por el dispositivo y se camina la arista al reves (~used_device) hacia sus clientes
    data = run(client, """
        query q($id: string) {
          dispositivo(func: eq(device_id, $id)) {
            device_id
            clientes: ~used_device {
              customer_id
              full_name
              owns_account { account_id }
            }
          }
        }""", {"$id": device_id})
    rows = []
    for d in data["dispositivo"]:
        for c in d.get("clientes", []):
            rows.append({"device_id": d["device_id"], "customer_id": c["customer_id"],
                         "full_name": c["full_name"],
                         "cuentas": ", ".join(a["account_id"] for a in c.get("owns_account", []))})
    return rows


# 18: rutas de transferencias de 2 o 3 saltos entre una cuenta origen y una destino
def rutas_transferencias(client, origen, destino):
    # dgraph trae todas las cuentas alcanzables en 1, 2 y 3 saltos;
    # python se queda con los caminos que terminan en la cuenta destino
    data = run(client, """
        query q($id: string) {
          origen(func: eq(account_id, $id)) {
            account_id
            transferred_to {
              account_id
              transferred_to {
                account_id
                transferred_to { account_id }
              }
            }
          }
        }""", {"$id": origen})

    rutas = []

    def caminar(node, camino):
        camino = camino + [node["account_id"]]
        if node["account_id"] == destino and len(camino) >= 3:  # 3 cuentas = 2 saltos
            rutas.append(camino)
            return
        for siguiente in node.get("transferred_to", []):
            if siguiente["account_id"] not in camino:  # sin ciclos
                caminar(siguiente, camino)

    for node in data["origen"]:
        caminar(node, [])
    return [{"origin_account_id": r[0], "intermediary_accounts": " -> ".join(r[1:-1]),
             "destination_account_id": r[-1], "saltos": len(r) - 1} for r in rutas]


# 19: cuentas que le transfieren dinero a una cuenta (posible cuenta concentradora)
def origenes_de_cuenta(client, account_id):
    data = run(client, """
        query q($id: string) {
          cuenta(func: eq(account_id, $id)) {
            account_id
            origenes: ~transferred_to {
              account_id
              dueno: ~owns_account { customer_id full_name }
            }
          }
        }""", {"$id": account_id})
    rows = []
    for c in data["cuenta"]:
        for o in c.get("origenes", []):
            rows.append({"account_id": c["account_id"], "origin_account": o["account_id"],
                         "customer_id": owner(o).get("customer_id"), "full_name": owner(o).get("full_name")})
    return rows


# 20: comercios donde se usaron 3 o mas tarjetas robadas o con fraude
def comercios_tarjetas_reportadas(client, minimo=3):
    # ~used_at va del comercio a las tarjetas; el filtro usa el indice de status y count las cuenta
    data = run(client, """
        {
          comercios(func: type(Merchant)) {
            merchant_id
            merchant_name
            tarjetas: count(~used_at @filter(eq(status, "robada") OR eq(status, "fraude")))
          }
        }""")
    rows = [{"merchant_id": m["merchant_id"], "merchant_name": m["merchant_name"],
             "distinct_fraudulent_cards_count": m["tarjetas"]}
            for m in data["comercios"] if m["tarjetas"] >= minimo]
    return sorted(rows, key=lambda r: r["distinct_fraudulent_cards_count"], reverse=True)


# 21: beneficiarios directos de una cuenta
def beneficiarios_de_cuenta(client, account_id):
    data = run(client, """
        query q($id: string) {
          cuenta(func: eq(account_id, $id)) {
            account_id
            beneficiarios: transferred_to {
              account_id
              dueno: ~owns_account { customer_id full_name }
            }
          }
        }""", {"$id": account_id})
    rows = []
    for c in data["cuenta"]:
        for b in c.get("beneficiarios", []):
            rows.append({"source_account_id": c["account_id"], "beneficiary_account_id": b["account_id"],
                         "customer_id": owner(b).get("customer_id"), "full_name": owner(b).get("full_name")})
    return rows


# 22: red completa de un cliente (sus cuentas, tarjetas y dispositivos)
def red_de_cliente(client, customer_id):
    # count(~used_device) dice cuantos clientes usan cada dispositivo: si es mas de 1 hay que revisarlo
    data = run(client, """
        query q($id: string) {
          cliente(func: eq(customer_id, $id)) {
            customer_id
            full_name
            owns_account { account_id }
            owns_card { card_id status }
            used_device { device_id clientes: count(~used_device) }
          }
        }""", {"$id": customer_id})
    rows = []
    for c in data["cliente"]:
        for a in c.get("owns_account", []):
            rows.append({"customer_id": c["customer_id"], "tipo": "cuenta", "id": a["account_id"], "detalle": ""})
        for t in c.get("owns_card", []):
            rows.append({"customer_id": c["customer_id"], "tipo": "tarjeta", "id": t["card_id"],
                         "detalle": f"estado: {t['status']}"})
        for d in c.get("used_device", []):
            rows.append({"customer_id": c["customer_id"], "tipo": "dispositivo", "id": d["device_id"],
                         "detalle": f"usado por {d['clientes']} cliente(s)"})
    return rows


# 23: otras tarjetas reportadas que compraron en los mismos comercios que una tarjeta
def tarjetas_mismos_comercios(client, card_id):
    # 2 saltos: tarjeta -> comercios (used_at) -> otras tarjetas (~used_at).
    # si varias tarjetas robadas pasaron por el mismo comercio, ahi pudieron clonarlas
    data = run(client, """
        query q($id: string) {
          tarjeta(func: eq(card_id, $id)) {
            card_id
            used_at {
              merchant_id
              merchant_name
              otras: ~used_at @filter(NOT eq(card_id, $id) AND (eq(status, "robada") OR eq(status, "fraude"))) {
                card_id
                status
              }
            }
          }
        }""", {"$id": card_id})
    rows = []
    for t in data["tarjeta"]:
        for m in t.get("used_at", []):
            for o in m.get("otras", []):
                rows.append({"card_id": t["card_id"], "merchant_id": m["merchant_id"],
                             "merchant_name": m["merchant_name"], "other_card_id": o["card_id"],
                             "other_status": o["status"]})
    return rows


# 24: camino mas corto de transferencias entre dos cuentas
def camino_mas_corto(client, origen, destino):
    # shortest es una funcion propia de dgraph: busca el camino con menos saltos siguiendo transferred_to.
    # regresa los uid en orden dentro de "_path_"; la segunda consulta traduce uid -> account_id
    data = run(client, """
        query q($a: string, $b: string) {
          A as var(func: eq(account_id, $a))
          B as var(func: eq(account_id, $b))
          ruta as shortest(from: uid(A), to: uid(B), depth: 6) { transferred_to }
          cuentas(func: uid(ruta)) { uid account_id }
        }""", {"$a": origen, "$b": destino})
    if not data.get("_path_"):
        return []
    nombres = {c["uid"]: c["account_id"] for c in data["cuentas"]}
    rows, node, paso = [], data["_path_"][0], 0
    while node:
        rows.append({"paso": paso, "account_id": nombres.get(node["uid"], node["uid"])})
        siguiente = node.get("transferred_to")
        node = siguiente[0] if isinstance(siguiente, list) else siguiente
        paso += 1
    return rows
