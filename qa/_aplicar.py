"""Temporary helper: exact, EOL-preserving replacements. Usage: _aplicar.py cambios.json"""
import json
import sys
from pathlib import Path

raiz = Path(__file__).resolve().parents[1]
fallos = 0
for c in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")):
    ruta = raiz / c["path"]
    texto = ruta.read_bytes().decode("utf-8")
    crlf = texto.count("\r\n") * 2 > texto.count("\n")
    viejo = next((v for v in (c["old"], c["old"].replace("\n", "\r\n")) if texto.count(v) == 1), None)
    if viejo is None:
        print(f"FALLO ({texto.count(c['old'])} coincidencias): {c['path']}: {c['old'][:70]!r}")
        fallos += 1
        continue
    nuevo = c["new"].replace("\r\n", "\n")
    if crlf:
        nuevo = nuevo.replace("\n", "\r\n")
    ruta.write_bytes(texto.replace(viejo, nuevo).encode("utf-8"))
    print("ok:", c["path"])
sys.exit(1 if fallos else 0)
