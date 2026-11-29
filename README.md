# FinTech Guard: Sistema de Detección de Fraudes Financieros

## Integrantes del equipo:
* Juan Pablo Burgos 755886
* John Daniel Villa 770304
* Josue Delgado 758307

## Descripción del Proyecto
FinTech Guard es una aplicación diseñada para ayudar a identificar posibles fraudes financieros mediante el análisis de información de clientes, cuentas bancarias, tarjetas y transacciones. Está dirigida a analistas de seguridad de instituciones financieras, permitiéndoles consultar expedientes, revisar operaciones sospechosas e identificar redes de fraude.

Este proyecto integra tres bases de datos NoSQL, cada una con un propósito específico:
*   **MongoDB:** Para consultar la información de clientes, cuentas, tarjetas y reportes de riesgo (quién es quién).
*   **Cassandra:** Para consultar historiales de transacciones, transferencias, accesos y alertas de fraude ordenados por fecha (qué pasó y cuándo).
*   **Dgraph:** Para encontrar conexiones y relaciones entre personas, cuentas y dispositivos (quién está conectado con quién).

## Arquitectura

```text
                 generator/  (datos de prueba con semilla fija)
                      │
                      ▼
                 data/*.json
                      │  populate.py
        ┌─────────────┼──────────────┐
        ▼             ▼              ▼
   Cassandra       MongoDB         Dgraph          ← contenedores de Docker
   (9042)          (27017)         (8080 / 9080)
        ▲             ▲              ▲
        └─────────────┼──────────────┘
                      │  connect.py
                   main.py  (menú con las 24 consultas)
```

Las tres bases comparten los mismos identificadores (`CUS-00001`, `ACC-00001`, `CARD-00001`, `MER-00001`, `DEV-00001`), así que desde un resultado de una base se puede consultar el mismo cliente, cuenta o tarjeta en las otras dos.

## Estructura del Proyecto

```text
FinTech-Guard/
├── Cassandra/
│   ├── schema.cql        keyspace y 7 tablas
│   ├── loader.py         crea el esquema y carga los datos
│   └── queries.py        las 8 consultas (opciones 9 a 16 del menú)
├── Mongo/                colecciones, índices y consultas de MongoDB
├── Dgraph/               esquema y consultas de Dgraph
├── generator/
│   ├── world.py          clientes, cuentas, tarjetas, comercios y dispositivos
│   └── events.py         compras, SPEI, retiros, logins, alertas y escenarios de fraude
├── data/                 JSON generados (no se suben al repo, se generan con populate.py)
├── catalogs.py           catálogos de valores (riesgo, estados, canales...)
├── config.py             puertos, semilla y fecha de referencia
├── connect.py            conexión a las tres bases
├── populate.py           genera los datos y los carga
├── main.py               menú de la aplicación
├── docker-compose.yml    levanta Cassandra, MongoDB y Dgraph
└── requirements.txt
```

## Guía de Instalación y Ejecución

1. Clonar el repositorio e ingresar a la carpeta:
```bash
git clone https://github.com/JohnV-1/FinTech-Guard.git
cd FinTech-Guard
```
2. Levantar las bases de datos con Docker (Cassandra tarda entre 30 y 60 segundos en arrancar):
```bash
docker compose up -d
```
3. Crear y activar el entorno virtual:
```bash
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # Mac/Linux
```
4. Instalar las dependencias:
```bash
pip install -r requirements.txt
```
5. Generar los datos de prueba y cargarlos (`cassandra`, `mongo` o `dgraph` para cargar solo una base):
```bash
python populate.py
```
6. Ejecutar la aplicación:
```bash
python main.py
```

Para comprobar solo las conexiones: `python connect.py`. Para apagar las bases: `docker compose down`.

**Puertos:** Cassandra 9042, MongoDB 27017, Dgraph 8080 (HTTP y consola Ratel) y 9080 (gRPC, el que usa `pydgraph`).

> En Python 3.12 o más reciente, `cassandra-driver` necesita el paquete `pyasyncore` (ya está en `requirements.txt`).

## Datos de prueba

`populate.py` genera siempre los mismos datos (semilla fija en `config.py`), todos de octubre de 2026. La app toma el **31 de octubre de 2026** como "hoy" (`REFERENCE_DATE`) para las consultas de "últimos N días".

Los timestamps se guardan en UTC. Las fechas que escribe el usuario y las que se muestran están en hora de México.

Además de eventos aleatorios, se siembran escenarios conocidos para comprobar las consultas. En el menú, al presionar Enter se usan estos valores:

| Escenario | Dato | Consulta |
|---|---|---|
| 6 compras en línea en 12 minutos (15 oct, 14:20 a 14:32) | `CARD-00001` | Cassandra 9 y 10 |
| Cuenta que recibe SPEI de 8 orígenes distintos (3 al 6 oct) y luego envía dinero | `ACC-00002` | Cassandra 11 y 12 |
| Retiros en 4 ciudades distintas en los últimos 7 días | `ACC-00003` | Cassandra 13 |
| 3 intentos fallidos y acceso desde dispositivo nuevo en Monterrey | `CUS-00004` | Cassandra 14 |
| Alertas de severidad alta del 15 de octubre | `2026-10-15`, `alto` | Cassandra 15 |
| 4 tarjetas robadas o con fraude en el mismo comercio | `MER-00010`, `2026-10-15` | Cassandra 16 |

## Cómo trabajamos en el repositorio

* Cada quien trabaja en su propia rama y abre un Pull Request hacia `main`.
* Cada base de datos tiene su carpeta (`Cassandra/`, `Mongo/`, `Dgraph/`) para no pisarnos.
* Los archivos compartidos (`main.py`, `connect.py`, `config.py`, `docker-compose.yml`) se cambian avisando al equipo.
