"""Generador de datos de prueba. Escribe los archivos JSON en la carpeta data/."""
import json
import random

import config
from generator.events import build_events
from generator.world import build_world


def generate_all():
    """Genera entidades y eventos con una semilla fija y los guarda en data/*.json."""
    rng = random.Random(config.SEED)
    world = build_world(rng)
    events = build_events(world, rng)

    config.DATA_DIR.mkdir(exist_ok=True)
    for name, rows in {**world, **events}.items():
        path = config.DATA_DIR / f"{name}.json"
        path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  data/{name}.json: {len(rows)} registros")
    return {**world, **events}


def load_data():
    """Lee los JSON ya generados."""
    data = {}
    for path in sorted(config.DATA_DIR.glob("*.json")):
        data[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return data
