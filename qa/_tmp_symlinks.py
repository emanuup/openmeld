import asyncio, io, stat, sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.herramientas import github

async def main():
    z = zipfile.ZipFile(io.BytesIO(await github.descargar("franwer-ranger/agendao", "48380e45a44d53ca6a40858fc8a47d8483f60115")))
    for i in z.infolist():
        if stat.S_ISLNK(i.external_attr >> 16):
            print("SYMLINK:", i.filename, "->", z.read(i).decode("utf-8", "replace")[:120])
    print("entries:", len(z.infolist()))

asyncio.run(main())
