"""Workspace isolation, legacy compatibility and quarantine lifecycle."""
import asyncio
import io
import os
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as tmp:
    datos=Path(tmp)
    os.environ["OPENFORGE_DATA"]=str(datos/"db.json")
    os.environ["OPENFORGE_LOCAL"]="1"
    from app import workspace as w
    from app.validacion import preflight
    w.inicializar()
    assert w.RAIZ==datos/"workspace"
    assert w.raiz(w.REPO/"backend"/"data", True)==Path.home()/".openmeld"/"workspace"
    assert all(p.is_dir() for p in (w.REPOSITORIOS,w.PROYECTOS,w.CUARENTENA,w.EXPORTACIONES))
    pid="fixture-1"
    for f, old in ((w.entrega, datos/"entregas"/f"{pid}.zip"),
                   (w.captura, datos/"capturas"/f"{pid}.png"),
                   (w.previa, datos/"previas"/pid),
                   (w.despliegue, datos/"despliegues"/pid)):
        old.parent.mkdir(parents=True,exist_ok=True)
        old.write_bytes(b"legacy")
        assert f(pid)==old
        new=f(pid,escribir=True)
        assert new.is_relative_to(w.RAIZ) and new!=old
        new.write_bytes(b"new")
        assert f(pid)==new and old.read_bytes()==b"legacy"
    sha="a"*40
    repo=w.original(pid,sha,b"checked archive")
    assert repo==w.REPOSITORIOS/pid/(sha+".zip") and repo.read_bytes()==b"checked archive"
    assert w.proyecto(pid)!=w.proyecto("fixture-2")
    for bad in ("../x","a/b","C:",""):
        try: w.proyecto(bad)
        except ValueError: pass
        else: raise AssertionError(bad)
    archive=io.BytesIO()
    with zipfile.ZipFile(archive,"w") as z:z.writestr("root/file.txt","inocuo")
    async def scan(p):
        assert p.is_relative_to(w.CUARENTENA)
        assert (p/"file.txt").read_text()=="inocuo"
        return {"estado":"pendiente"}
    with patch.object(preflight,"revisar",new=AsyncMock(side_effect=scan)):
        assert asyncio.run(preflight.archivo(archive.getvalue()))["estado"]=="pendiente"
    assert not list(w.CUARENTENA.iterdir())
    print("Private workspace, project isolation, immutable revision storage, legacy artifacts and quarantine cleanup OK")
