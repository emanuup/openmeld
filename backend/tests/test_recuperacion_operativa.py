"""Recovery checks with an isolated database and no real model calls."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

async def run(root):
    from app import main, store, orquestador, runtime_local
    from fastapi import BackgroundTasks, HTTPException
    from starlette.requests import Request
    from app import runtime_multiservicio
    with patch.object(main.ia,"estado",return_value={}),patch.object(main.despliegue,"estado",return_value={}):
        with patch.object(main.sandbox,"modo",return_value="local"):
            assert main.health()["construccion"]["disponible"] is False
        with patch.object(main.sandbox,"modo",return_value="docker"),patch.object(runtime_multiservicio,"_docker",side_effect=RuntimeError("unavailable")):
            assert main.health()["construccion"]["disponible"] is False
        with patch.object(main.sandbox,"modo",return_value="docker"),patch.object(runtime_multiservicio,"_docker",return_value="linux 8 8589934592"):
            data=main.health()["construccion"]
            assert data["disponible"] and data["cpus"]==8 and data["memoria_mib"]==8192
            assert data["presupuesto"]=={"cpus":7,"memoria_mib":7168} and data["gpu"]=="no_comprobada"
    print("PASS health separates reachable API from actual Docker availability",flush=True)
    store._db={"projects":{},"slugs":{}}
    p={"id":"qa-recovery","status":"trabajando","etapa_orquestacion":"construccion",
       "events":[],"uso":{"agotado":False},"plan_integracion":{"aprobado":True,
       "componentes":[{"repo":"fixture/source"}],"historias":[]}}
    await store.put_project(p)
    # A failed shutdown is not silently treated as a safe paused state.
    def discard(coro):
        coro.close()
    with patch.object(runtime_local,"detener",side_effect=RuntimeError("Docker unavailable")), \
         patch.object(main.sesiones_ia,"limpiar_viejas"), \
         patch.object(main.asyncio,"create_task",side_effect=discard):
        await main._al_arrancar()
    assert p["status"]=="pausado" and p["recuperacion_pendiente"] is True and p["error"]
    request=Request({"type":"http","method":"POST","path":"/","headers":[],"scheme":"http",
                     "server":("127.0.0.1",8000),"client":("127.0.0.1",12345)})
    tasks=BackgroundTasks()
    with patch.object(main,"_dueno_orquestacion"),patch.object(runtime_local,"detener",side_effect=RuntimeError("Docker down")):
        try:await main.retomar_plan(p["id"],request,tasks)
        except HTTPException as exc:assert exc.status_code==409
        else:raise AssertionError("resume before cleanup")
    assert p["recuperacion_pendiente"] and not tasks.tasks
    with patch.object(main,"_dueno_orquestacion"),patch.object(runtime_local,"detener") as stop:
        result=await main.retomar_plan(p["id"],request,tasks)
        assert result=={"ok":True} and len(tasks.tasks)==1
        stop.assert_called_once_with(p["id"])
        try:await main.retomar_plan(p["id"],request,BackgroundTasks())
        except HTTPException as exc:assert exc.status_code==409
        else:raise AssertionError("duplicate resume")
    assert p["status"]=="trabajando" and p["recuperacion_pendiente"] is False
    # BackgroundTasks is deliberately NOT run: no inference or build starts.
    source=root/"checkpoint";source.mkdir();(source/"x.txt").write_text("approved")
    work=root/"repo";work.mkdir();(work/"x.txt").write_text("current")
    def fail_copy(src,dest):
        dest.mkdir();(dest/"partial").write_text("partial")
        raise OSError("simulated disk failure")
    with patch.object(orquestador.shutil,"copytree",side_effect=fail_copy):
        try:orquestador._restaurar(work,source)
        except OSError:pass
        else:raise AssertionError("failed restore accepted")
    assert (work/"x.txt").read_text()=="current" and (source/"x.txt").read_text()=="approved"
    assert not list(root.glob("staging-*"))
    orquestador._restaurar(work,source)
    assert (work/"x.txt").read_text()=="approved"
    assert (source/"x.txt").read_text()=="approved"
    assert not list(root.glob("staging-*"))
    print("PASS startup cleanup failure, denied retry, successful resume, duplicate rejection, staged restore and checkpoint preservation",flush=True)

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="openmeld-qa-recovery-") as td:
        root=Path(td)
        os.environ.update(OPENFORGE_DATA=str(root/"db.json"),OPENFORGE_LOCAL="1",OPENFORGE_MOCK="1",
                          OPENFORGE_SESIONES=str(root/"sessions"),SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
        asyncio.run(run(root))
