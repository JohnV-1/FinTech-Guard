# FinTech Guard: reglas para trabajar con Claude Code

Proyecto final de Bases de Datos No Relacionales (ITESO, otoño 2026). App de consola en Python para analistas de fraude que integra Cassandra, MongoDB y Dgraph con 24 consultas (8 por base).

## Lo más importante

- **Todo el equipo debe poder explicar cada línea.** En la entrega intermedia nos penalizaron por no saber defender el diseño. Prefiere siempre la solución más simple que cumpla el requerimiento; no agregues complejidad "por si acaso".
- Código corto, legible y **comentado en español**. Los comentarios explican el *por qué* (por qué esa llave, por qué ese índice), no repiten el código.
- Antes de dar algo por terminado, **córrelo con Docker y muestra la salida real**.
- **Nunca hagas push, PR ni merge sin permiso explícito.** Commits locales sí, en la rama de la tarea.

## Equipo y carpetas

| Base | Responsable | Carpeta |
|---|---|---|
| Cassandra + integración, arquitectura, repo y README | Juan Pablo Burgos | `Cassandra/` |
| MongoDB + interfaz, introducción y descripción | por confirmar | `Mongo/` |
| Dgraph + reporte, conclusiones, presentación y video | por confirmar | `Dgraph/` |

- Trabaja solo en la carpeta de la tarea actual. No modifiques la carpeta de otra base sin que se pida.
- Archivos compartidos (`main.py`, `connect.py`, `config.py`, `catalogs.py`, `docker-compose.yml`, `generator/`): cámbialos solo lo necesario y dilo explícitamente en el resumen.

## Diseño

- La referencia del modelo de datos es el documento **"FinTech Guard — Modelo de datos y diccionario"** (John, 4 nov 2026): catálogos, IDs, tablas, colecciones, esquema de Dgraph y escenarios sembrados.
- Cada base responde un tipo de pregunta: MongoDB = entidades (quién es quién), Cassandra = eventos en el tiempo (qué pasó y cuándo), Dgraph = relaciones (quién está conectado con quién).
- Los IDs se comparten entre bases: `CUS-00001`, `ACC-00001`, `CARD-00001`, `MER-00001`, `DEV-00001`, `TRX-0000001`, `SPEI-0000001`, `ATM-0000001`, `LOG-0000001`, `ALR-000001`.
- Valores fijos solo desde `catalogs.py` (español, minúsculas, sin acentos: `bajo/medio/alto`, etc.).
- Instantes en UTC; buckets de día/mes en hora de México (`config.MX_TZ`, UTC-6). La app usa `config.REFERENCE_DATE` (2026-10-31) como "hoy".

## Estructura y flujo

`generator/` crea los datos (semilla fija) → `data/*.json` → `populate.py` llama al `loader.py` de cada base → `<Base>/queries.py` tiene las consultas → `main.py` las muestra en el menú (Mongo 1-8, Cassandra 9-16, Dgraph 17-24).

Cada base sigue el mismo patrón: `loader.py` (esquema/índices + carga) y `queries.py` (una función por requerimiento que regresa una lista de diccionarios). `main.py` imprime con `print_table`.

Si una consulta necesita un caso concreto para la demo, agrégalo a los escenarios sembrados de `generator/events.py` y a `SCENARIOS`, sin romper los existentes.

## Comandos

```bash
docker compose up -d              # levanta las tres bases (Cassandra tarda 30-60 s)
venv\Scripts\activate             # Windows
pip install -r requirements.txt
python populate.py                # genera datos y carga todo (o: cassandra | mongo | dgraph)
python connect.py                 # prueba las tres conexiones
python main.py                    # menú
```

En Python 3.12+ `cassandra-driver` necesita `pyasyncore` (ya está en `requirements.txt`).

## Reglas por base

- **Cassandra:** una tabla por consulta; cada consulta lee una sola partición (partition key completa + rango opcional sobre la primera clustering key). Sin índices secundarios ni `ALLOW FILTERING`. Consultas preparadas para insertar. Usa `decimal` para montos.
- **MongoDB:** justificar embebido vs referencia; índices con la regla ESR; `$elemMatch` cuando se filtra más de un campo del mismo elemento de un arreglo; agregaciones solo cuando el requerimiento agrupa o calcula; mostrar `explain()` antes y después de crear índices.
- **Dgraph:** esquema con índices en los predicados que sirven de punto de entrada; `@reverse` en las aristas que se recorren al revés; la transferencia es un nodo `Transfer` (fecha y monto). Si una regla de tiempo no se puede expresar en DQL, Dgraph trae candidatos y Python filtra; dejarlo explicado en un comentario.

## Al terminar una tarea

Resume: qué archivos cambiaron, cómo se probó (con la salida real) y qué falta. Si la tarea es de una consulta, incluye en 3 o 4 líneas cómo explicarla en la revisión.
