# clientes, cuentas, tarjetas, comercios y dispositivos
# los mismos ids se usan en las 3 bases
import random

NOMBRES = ["Ana", "Luis", "María", "Carlos", "Sofía", "Jorge", "Valeria", "Miguel", "Fernanda",
           "Diego", "Camila", "Andrés", "Paola", "Ricardo", "Daniela", "Héctor", "Lucía", "Raúl"]
APELLIDOS = ["López", "García", "Hernández", "Martínez", "Pérez", "Ramírez", "Torres", "Flores",
             "Gómez", "Díaz", "Cruz", "Morales", "Reyes", "Ortiz", "Castillo", "Vargas"]
EMPRESAS = ["Comercializadora Delta", "Servicios Integrales Norte", "Grupo Alfa Logística",
            "Distribuidora Occidente", "Consultores Pacífico"]
CIUDADES = ["Guadalajara", "Ciudad de México", "Monterrey", "Puebla", "Querétaro", "Tijuana", "Mérida"]
CATEGORIAS = ["supermercado", "electronica", "restaurante", "gasolinera", "farmacia",
              "ropa", "viajes", "entretenimiento"]
NOMBRES_COMERCIO = ["Super", "Tienda", "Plaza", "Electro", "Café", "Gasolinera", "Farmacia",
                    "Boutique", "Agencia", "Cine"]
BANCOS = ["BBVA", "Banorte", "Santander", "Banamex", "HSBC", "Scotiabank", "Banco Azteca"]


def _id(prefix, n, width=5):
    return f"{prefix}-{n:0{width}d}"


def build_world(rng: random.Random):
    customers, accounts, cards, merchants, devices = [], [], [], [], []

    # 50 clientes, los ultimos 5 son empresas
    for i in range(1, 51):
        kind = "moral" if i > 45 else "fisica"
        if kind == "fisica":
            name = f"{rng.choice(NOMBRES)} {rng.choice(APELLIDOS)} {rng.choice(APELLIDOS)}"
        else:
            name = EMPRESAS[i - 46]
        user = name.lower().split()[0] + str(i)
        customers.append({
            "customer_id": _id("CUS", i),
            "customer_kind": kind,
            "full_name": name,
            "email": f"{user}@mail.com",
            "phone": f"+5233{rng.randint(10000000, 99999999)}",
            "city": rng.choice(CIUDADES),
        })

    # 80 cuentas, todos tienen al menos una
    owners = [c["customer_id"] for c in customers] + rng.sample([c["customer_id"] for c in customers], 30)
    for i, owner in enumerate(owners, 1):
        accounts.append({
            "account_id": _id("ACC", i),
            "customer_id": owner,
            "account_type": rng.choice(["debito", "nomina", "ahorro", "empresarial"]),
            "bank": "FinTech Bank",
        })

    # 100 tarjetas, cada una ligada a una cuenta
    for i in range(1, 101):
        acc = accounts[(i - 1) % len(accounts)]
        status = rng.choices(["activa", "bloqueada", "robada", "fraude", "vencida"],
                             weights=[80, 6, 6, 4, 4])[0]
        cards.append({
            "card_id": _id("CARD", i),
            "account_id": acc["account_id"],
            "customer_id": acc["customer_id"],
            "card_type": rng.choice(["debito", "credito"]),
            "card_status": status,
        })

    # 30 comercios
    for i in range(1, 31):
        merchants.append({
            "merchant_id": _id("MER", i),
            "merchant_name": f"{rng.choice(NOMBRES_COMERCIO)} {rng.choice(APELLIDOS)} {i}",
            "city": rng.choice(CIUDADES),
            "business_category": rng.choice(CATEGORIAS),
        })

    # 60 dispositivos
    for i in range(1, 61):
        devices.append({"device_id": _id("DEV", i),
                        "device_type": rng.choice(["android", "iphone", "web"])})

    return {"customers": customers, "accounts": accounts, "cards": cards,
            "merchants": merchants, "devices": devices}
