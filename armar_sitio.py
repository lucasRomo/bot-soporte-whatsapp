"""Junta la página y el código del bot en _sitio/, que es lo que se publica."""

import shutil
from pathlib import Path

raiz = Path(__file__).parent
sitio = raiz / "_sitio"
shutil.rmtree(sitio, ignore_errors=True)
shutil.copytree(raiz / "web", sitio)
(sitio / "bot").mkdir()
for archivo in ("__init__", "texto", "arboles", "base", "motor"):
    shutil.copy(raiz / "bot" / f"{archivo}.py", sitio / "bot")
print(f"Listo: python -m http.server -d {sitio.name}")
