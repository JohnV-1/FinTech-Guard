# eventos de octubre 2026: compras, spei, retiros, logins y alertas
# ademas de los aleatorios hay casos fijos para probar las consultas (SCENARIOS)
import random
from datetime import datetime, timedelta, timezone

from catalogs import FRAUD_RULES, risk_level_from_score
from config import MX_TZ
from generator.world import BANCOS

OCT_START = datetime(2026, 10, 1, tzinfo=MX_TZ)
ISO_UTC = "%Y-%m-%dT%H:%M:%SZ"


# fecha de octubre en hora de mexico
def mx(day, hour, minute=0, second=0):
    return datetime(2026, 10, day, hour, minute, second, tzinfo=MX_TZ)


# se guarda en UTC, ej. 2026-10-15T20:31:00Z
def to_utc_str(dt):
    return dt.astimezone(timezone.utc).strftime(ISO_UTC)


def random_moment(rng):
    return OCT_START + timedelta(seconds=rng.randint(0, 31 * 24 * 3600 - 1))


def base_score(rng):
    return rng.randint(5, 35)


class EventBuilder:
    def __init__(self, world, rng):
        self.w = world
        self.rng = rng
        self.purchases, self.spei, self.atm, self.logins, self.alerts = [], [], [], [], []
        self.counters = {"TRX": 0, "SPEI": 0, "ATM": 0, "LOG": 0, "ALR": 0}
        # dispositivo, ip y ciudad que usa normalmente cada cliente
        self.home = {}
        for i, c in enumerate(world["customers"]):
            self.home[c["customer_id"]] = {
                "device_id": world["devices"][i % len(world["devices"])]["device_id"],
                "ip": f"187.{rng.randint(10, 250)}.{rng.randint(0, 255)}.{rng.randint(1, 254)}",
                "city": c["city"],
            }
        self.cards_by_account = {}
        for card in world["cards"]:
            self.cards_by_account.setdefault(card["account_id"], []).append(card)

    def next_id(self, prefix, width=7):
        self.counters[prefix] += 1
        return f"{prefix}-{self.counters[prefix]:0{width}d}"

    def purchase(self, card, merchant, when, amount, channel, status="aprobada", score=None):
        if score is None:
            score = base_score(self.rng)
            if amount > 15000:
                score += 40
            if channel == "en_linea" and when.hour < 5:
                score += 35
        score = min(score, 100)
        ev = {"transaction_id": self.next_id("TRX"), "card_id": card["card_id"],
              "account_id": card["account_id"], "customer_id": card["customer_id"],
              "merchant_id": merchant["merchant_id"], "merchant_name": merchant["merchant_name"],
              "amount": round(amount, 2), "channel": channel, "status": status,
              "risk_score": score, "timestamp": to_utc_str(when)}
        self.purchases.append(ev)
        return ev

    def transfer(self, from_acc, from_bank, to_acc, to_bank, when, amount, concept, score=None):
        if score is None:
            score = base_score(self.rng) + (40 if amount > 15000 else 0)
        ev = {"transfer_id": self.next_id("SPEI"), "from_account": from_acc, "from_bank": from_bank,
              "to_account": to_acc, "to_bank": to_bank, "amount": round(amount, 2),
              "concept": concept, "risk_score": min(score, 100), "timestamp": to_utc_str(when)}
        self.spei.append(ev)
        return ev

    def withdrawal(self, account_id, card_id, city, when, amount, score=None):
        if score is None:
            score = base_score(self.rng)
        ev = {"withdrawal_id": self.next_id("ATM"), "account_id": account_id, "card_id": card_id,
              "atm_id": f"ATM-{city[:3].upper()}-{self.rng.randint(1, 40):03d}", "atm_city": city,
              "amount": round(amount, 2), "risk_score": min(score, 100), "timestamp": to_utc_str(when)}
        self.atm.append(ev)
        return ev

    def login(self, customer_id, device_id, ip, city, result, when):
        ev = {"login_id": self.next_id("LOG"), "customer_id": customer_id, "device_id": device_id,
              "ip_address": ip, "city": city, "login_result": result, "timestamp": to_utc_str(when)}
        self.logins.append(ev)
        return ev

    def alert(self, rule_id, entity_type, entity_id, customer_id, when, score, description,
              account_id=None, card_id=None, related_id=None):
        rule = FRAUD_RULES[rule_id]
        ev = {"alert_id": self.next_id("ALR", 6), "rule_id": rule_id, "alert_type": rule["alert_type"],
              "entity_type": entity_type, "entity_id": entity_id, "customer_id": customer_id,
              "account_id": account_id, "card_id": card_id, "risk_score": score,
              "severity": risk_level_from_score(score), "description": description,
              "related_transaction_id": related_id, "timestamp": to_utc_str(when)}
        self.alerts.append(ev)
        return ev

    def random_events(self, n_purchases=2000, n_spei=500, n_atm=200, n_logins=800):
        rng, w = self.rng, self.w
        active_cards = [c for c in w["cards"] if c["card_status"] in ("activa", "bloqueada")]
        for _ in range(n_purchases):
            card = rng.choice(active_cards)
            merchant = rng.choice(w["merchants"])
            amount = rng.uniform(15001, 40000) if rng.random() < 0.02 else rng.uniform(50, 4500)
            channel = rng.choice(["presencial", "en_linea"])
            status = "rechazada" if rng.random() < 0.05 else "aprobada"
            ev = self.purchase(card, merchant, random_moment(rng), amount, channel, status)
            # si es sospechosa se genera una alerta
            if ev["risk_score"] >= 60:
                rule = "RULE-01" if ev["amount"] > 15000 else "RULE-02"
                self.alert(rule, "tarjeta", card["card_id"], card["customer_id"],
                           self._after(ev["timestamp"]), ev["risk_score"],
                           FRAUD_RULES[rule]["description"], card["account_id"], card["card_id"],
                           ev["transaction_id"])

        accounts = w["accounts"]
        for _ in range(n_spei):
            src = rng.choice(accounts)
            if rng.random() < 0.7:
                dst, dst_bank = rng.choice(accounts)["account_id"], "FinTech Bank"
            else:
                dst, dst_bank = f"EXT-{rng.randint(100000, 999999)}", rng.choice(BANCOS)
            amount = rng.uniform(15001, 50000) if rng.random() < 0.03 else rng.uniform(200, 9000)
            concept = rng.choice(["renta", "pago de servicios", "colegiatura", "préstamo", "pago",
                                  "varios", "nómina", "regalo"])
            self.transfer(src["account_id"], "FinTech Bank", dst, dst_bank, random_moment(rng), amount, concept)
        # spei que llegan de otros bancos
        for _ in range(n_spei // 5):
            dst = rng.choice(accounts)["account_id"]
            self.transfer(f"EXT-{rng.randint(100000, 999999)}", rng.choice(BANCOS), dst, "FinTech Bank",
                          random_moment(rng), rng.uniform(200, 9000), "pago")

        for _ in range(n_atm):
            acc = rng.choice(accounts)
            cards = self.cards_by_account.get(acc["account_id"])
            if not cards:
                continue
            city = self.home[acc["customer_id"]]["city"]
            self.withdrawal(acc["account_id"], cards[0]["card_id"], city, random_moment(rng),
                            rng.choice([200, 500, 1000, 1500, 2000, 3000]))

        for _ in range(n_logins):
            c = rng.choice(w["customers"])
            h = self.home[c["customer_id"]]
            result = "fallido" if rng.random() < 0.08 else "exitoso"
            self.login(c["customer_id"], h["device_id"], h["ip"], h["city"], result, random_moment(rng))

    # la alerta se genera unos minutos despues del evento
    def _after(self, utc_str, minutes=3):
        dt = datetime.strptime(utc_str, ISO_UTC).replace(tzinfo=timezone.utc)
        return dt + timedelta(minutes=minutes)

    # casos fijos para probar las consultas de cassandra
    def seeded_scenarios(self):
        w, rng = self.w, self.rng
        card1 = next(c for c in w["cards"] if c["card_id"] == "CARD-00001")
        card1["card_status"] = "activa"

        # CARD-00001: 6 compras en linea en 12 min el 15 oct (req 1 y 2)
        first = None
        for k in range(6):
            ev = self.purchase(card1, w["merchants"][k + 3], mx(15, 14, 20 + 2 * k, 15),
                               rng.uniform(800, 2500), "en_linea", score=82 + k)
            first = first or ev
        self.alert("RULE-03", "tarjeta", card1["card_id"], card1["customer_id"], mx(15, 14, 35), 88,
                   "6 compras en línea en 12 minutos en comercios distintos",
                   card1["account_id"], card1["card_id"], first["transaction_id"])

        # ACC-00002: recibe 8 spei de cuentas distintas del 3 al 6 oct (req 4)
        for k in range(8):
            origin = w["accounts"][10 + k]["account_id"] if k < 4 else f"EXT-{700000 + k}"
            bank = "FinTech Bank" if k < 4 else BANCOS[k % len(BANCOS)]
            self.transfer(origin, bank, "ACC-00002", "FinTech Bank", mx(3 + k // 2, 9 + k, 10),
                          rng.uniform(4000, 9500), "pago", score=74)
        self.alert("RULE-04", "cuenta", "ACC-00002", w["accounts"][1]["customer_id"], mx(6, 18, 0), 79,
                   "8 transferencias recibidas de orígenes distintos en 4 días", account_id="ACC-00002")
        # y tambien envia dinero (req 3)
        for k in range(5):
            self.transfer("ACC-00002", "FinTech Bank", f"EXT-{800000 + k}", BANCOS[(k + 2) % len(BANCOS)],
                          mx(7 + k, 12, 30), rng.uniform(5000, 9000), "varios", score=71)

        # ACC-00003: retiros en 4 ciudades en los ultimos 7 dias (req 5)
        acc3 = w["accounts"][2]
        card3 = self.cards_by_account[acc3["account_id"]][0]
        for k, city in enumerate(["Guadalajara", "Ciudad de México", "Monterrey", "Tijuana"]):
            self.withdrawal(acc3["account_id"], card3["card_id"], city, mx(26 + k, 11 + k, 5), 3000, score=72)
        self.alert("RULE-05", "cuenta", acc3["account_id"], acc3["customer_id"], mx(29, 16, 0), 76,
                   "Retiros en 4 ciudades distintas en 4 días", account_id=acc3["account_id"],
                   card_id=card3["card_id"])

        # CUS-00004: 3 logins fallidos y luego entra desde otro dispositivo (req 6)
        cus4 = "CUS-00004"
        for k in range(3):
            self.login(cus4, "DEV-00060", "201.141.22.9", "Monterrey", "fallido", mx(15, 2, 10 + k))
        self.login(cus4, "DEV-00060", "201.141.22.9", "Monterrey", "exitoso", mx(15, 2, 14))
        self.alert("RULE-06", "cliente", cus4, cus4, mx(15, 2, 20), 81,
                   "3 intentos fallidos y acceso desde un dispositivo nuevo en Monterrey")

        # MER-00010: compran 4 tarjetas robadas o con fraude el 15 oct (req 8)
        merchant = next(m for m in w["merchants"] if m["merchant_id"] == "MER-00010")
        bad_cards = [c for c in w["cards"] if c["card_status"] in ("robada", "fraude")][:4]
        for k, card in enumerate(bad_cards):
            ev = self.purchase(card, merchant, mx(15, 19, 5 + 7 * k), rng.uniform(3000, 8000),
                               "presencial", score=78 + k)
            self.alert("RULE-01", "tarjeta", card["card_id"], card["customer_id"], mx(15, 19, 10 + 7 * k),
                       78 + k, f"Compra con tarjeta {card['card_status']} en {merchant['merchant_name']}",
                       card["account_id"], card["card_id"], ev["transaction_id"])


    # casos fijos para probar las consultas de dgraph
    # se generan al final y sin usar rng, para no cambiar los datos que ya prueban cassandra
    def seeded_graph_scenarios(self):
        # DEV-00055: 4 clientes distintos entran desde el mismo dispositivo (consulta 17)
        for k, cus in enumerate(["CUS-00020", "CUS-00021", "CUS-00022", "CUS-00023"]):
            self.login(cus, "DEV-00055", f"189.203.40.{10 + k}", "Guadalajara", "exitoso", mx(20, 10 + k, 0))

        # cadena de mulas ACC-00030 -> ACC-00031 -> ACC-00032 -> ACC-00033 en 30 h (consultas 18 y 24)
        chain = ["ACC-00030", "ACC-00031", "ACC-00032", "ACC-00033"]
        for k in range(3):
            # una transferencia cada 10 horas a partir del 22 oct 08:00
            self.transfer(chain[k], "FinTech Bank", chain[k + 1], "FinTech Bank",
                          mx(22, 8) + timedelta(hours=10 * k), 9500 - 200 * k, "varios", score=77)


SCENARIOS = {
    "tarjeta_compras_rapidas": "CARD-00001",
    "ventana_inicio": "2026-10-15 14:00",
    "ventana_fin": "2026-10-15 15:00",
    "cuenta_concentradora": "ACC-00002",
    "cuenta_retiros": "ACC-00003",
    "cliente_acceso_sospechoso": "CUS-00004",
    "dia_alertas": "2026-10-15",
    "comercio_tarjetas_reportadas": "MER-00010",
    # dgraph
    "dispositivo_compartido": "DEV-00055",
    "cliente_dispositivo_compartido": "CUS-00020",
    "cadena_origen": "ACC-00030",
    "cadena_destino": "ACC-00033",
    "tarjeta_robada": "CARD-00006",
}


def build_events(world, rng):
    b = EventBuilder(world, rng)
    b.seeded_scenarios()
    b.random_events()
    b.seeded_graph_scenarios()
    return {"purchases": b.purchases, "spei": b.spei, "atm_withdrawals": b.atm,
            "logins": b.logins, "alerts": b.alerts}