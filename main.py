"""Menú principal de FinTech Guard.

Cada opción pide los datos necesarios (Enter usa el valor de ejemplo, que corresponde
a un escenario sembrado en los datos de prueba) y muestra el resultado en una tabla.
"""
from Cassandra import queries as cq
from connect import connect_cassandra
from generator.events import SCENARIOS

_sessions = {}


def cassandra():
    """Conecta a Cassandra solo la primera vez que se usa."""
    if "cassandra" not in _sessions:
        _sessions["cassandra"] = connect_cassandra(retries=3, wait_seconds=2)
    return _sessions["cassandra"]


def ask(label, default):
    value = input(f"{label} [{default}]: ").strip()
    return value or default


def print_table(rows):
    """Imprime una lista de diccionarios como tabla de texto."""
    if not rows:
        print("\nSin resultados.")
        return
    cols = list(rows[0].keys())
    widths = {c: max(len(c), *(len(str(r[c])) for r in rows)) for c in cols}
    line = " | ".join(c.ljust(widths[c]) for c in cols)
    print("\n" + line)
    print("-" * len(line))
    for r in rows:
        print(" | ".join(str(r[c]).ljust(widths[c]) for c in cols))
    print(f"\n{len(rows)} fila(s)")


def mostrar_menu():
    print("\n--- FinTech Guard: Sistema de Detección de Fraudes ---")
    print("\n=== Consultas MongoDB (Expedientes y Riesgo) ===")
    print("1. Consultar expediente completo de un cliente")
    print("2. Ver clientes con nivel de riesgo elevado y alertas")
    print("3. Consultar tarjetas asociadas a un cliente")
    print("4. Buscar comercios con reportes sospechosos por ciudad")
    print("5. Ver cuentas bancarias con restricciones de seguridad")
    print("6. (Agregación) Total de transacciones sospechosas por tipo de operación")
    print("7. (Agregación) Monto promedio de transacciones por nivel de riesgo")
    print("8. Ver detalle completo de una alerta de fraude")

    print("\n=== Consultas Cassandra (Historiales y Series de Tiempo) ===")
    print("9. Ver últimas 50 transacciones de una tarjeta")
    print("10. Buscar transacciones de tarjeta en una ventana de tiempo específica")
    print("11. Consultar transferencias SPEI enviadas por cuenta en un mes")
    print("12. Consultar transferencias SPEI recibidas por cuenta en un rango de fechas")
    print("13. Ver retiros en cajero de los últimos 7 días")
    print("14. Consultar últimos 30 inicios de sesión de un cliente")
    print("15. Buscar alertas de fraude generadas en un día por severidad")
    print("16. Ver transacciones en un comercio específico por día")

    print("\n=== Consultas Dgraph (Redes y Patrones de Relación) ===")
    print("17. Identificar clientes y cuentas asociados a un mismo dispositivo")
    print("18. Buscar rutas de transferencias en cadena (Mulas financieras)")
    print("19. Encontrar clientes conectados por información de contacto compartida")
    print("20. Identificar comercios que concentran tarjetas reportadas fraudulentas")
    print("21. Explorar red de beneficiarios frecuentes de cuenta sospechosa")
    print("22. Identificar clientes operando desde la misma IP en ciudades incongruentes")
    print("23. Recomendar cuentas de alto riesgo por cercanía en la red")
    print("24. Ver conglomerado de cuentas asociadas a un mismo RFC/Identificación")
    print("\n0. Salir")


# ---------- Cassandra (opciones 9 a 16) ----------
def opcion_cassandra(choice):
    s = cassandra()
    if s is None:
        print("Cassandra no está disponible. ¿Ya corriste docker compose up -d y populate.py?")
        return
    if choice == "9":
        card = ask("card_id", SCENARIOS["tarjeta_compras_rapidas"])
        print_table(cq.ultimas_transacciones_tarjeta(s, card))
    elif choice == "10":
        card = ask("card_id", SCENARIOS["tarjeta_compras_rapidas"])
        inicio = ask("Inicio (AAAA-MM-DD HH:MM, hora de México)", SCENARIOS["ventana_inicio"])
        fin = ask("Fin (AAAA-MM-DD HH:MM, hora de México)", SCENARIOS["ventana_fin"])
        print_table(cq.transacciones_tarjeta_ventana(s, card, inicio, fin))
    elif choice == "11":
        acc = ask("account_id", SCENARIOS["cuenta_concentradora"])
        mes = ask("Mes (AAAA-MM)", "2026-10")
        print_table(cq.spei_enviadas_mes(s, acc, mes))
    elif choice == "12":
        acc = ask("account_id", SCENARIOS["cuenta_concentradora"])
        desde = ask("Desde (AAAA-MM-DD)", "2026-10-01")
        hasta = ask("Hasta (AAAA-MM-DD)", "2026-10-08")
        print_table(cq.spei_recibidas_rango(s, acc, desde, hasta))
    elif choice == "13":
        acc = ask("account_id", SCENARIOS["cuenta_retiros"])
        print_table(cq.retiros_ultimos_7_dias(s, acc))
    elif choice == "14":
        cus = ask("customer_id", SCENARIOS["cliente_acceso_sospechoso"])
        print_table(cq.ultimos_logins(s, cus))
    elif choice == "15":
        dia = ask("Día (AAAA-MM-DD)", SCENARIOS["dia_alertas"])
        sev = ask("Severidad (bajo/medio/alto)", "alto")
        print_table(cq.alertas_dia_severidad(s, dia, sev))
    elif choice == "16":
        mer = ask("merchant_id", SCENARIOS["comercio_tarjetas_reportadas"])
        dia = ask("Día (AAAA-MM-DD)", SCENARIOS["dia_alertas"])
        print_table(cq.transacciones_comercio_dia(s, mer, dia))


def main():
    while True:
        mostrar_menu()
        choice = input("\nSeleccione opción: ").strip()
        if choice == "0":
            print("Saliendo del sistema...")
            break
        try:
            if choice in [str(n) for n in range(9, 17)]:
                opcion_cassandra(choice)
            elif choice in [str(n) for n in range(1, 9)]:
                print("Consulta de MongoDB pendiente de implementar.")
            elif choice in [str(n) for n in range(17, 25)]:
                print("Consulta de Dgraph pendiente de implementar.")
            else:
                print("Opción inválida")
        except ValueError as e:
            print(f"Dato inválido: {e}")
        input("\nPresiona Enter para volver al menú...")


if __name__ == "__main__":
    main()
