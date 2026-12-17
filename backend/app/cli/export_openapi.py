"""Escribe el esquema OpenAPI en un archivo, sin necesitar base de datos.

Uso: ``python -m app.cli.export_openapi ../frontend/openapi.json``
"""

import json
import sys
from pathlib import Path

from app.core.config import Settings
from app.main import create_app


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Uso: python -m app.cli.export_openapi <ruta-de-salida.json>")
    # La URL es ficticia: el esquema se genera sin abrir conexiones.
    settings = Settings(
        database_url="postgresql://export:export@localhost/export", secret_key="x" * 32
    )
    schema = create_app(settings).openapi()
    Path(sys.argv[1]).write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
