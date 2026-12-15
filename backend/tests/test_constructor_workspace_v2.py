"""V2 regression: vendored mini-SWE core, real Docker isolation, controlled model.
No paid inference, no modification of any previous project or delivery.
"""
import asyncio
import copy
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_ensamblaje_v4 as fixture
from app import ia, trasplante as tr, runtime_docker
from app.agentes import constructor_universal as u, constructor_workspace_v2 as v, planificador
from app.orquestacion_v2 import Revision
from app.validacion import sandbox


def sello(plan):
    plan["trasplante_version"]=tr.VERSION
    plan["trasplante_revision"]=tr.REVISION
    plan["trasplante_hash"]=tr.sello(plan)
    plan["trasplante_aprobado"]=plan["trasplante_hash"]
    return plan


def planificar(h, data):
    image={"id":"sha256:"+"a"*64,"digest":"python@sha256:"+"b"*64}
    runtime={"perfil":"docker-general-v1","contrato":runtime_docker.ContratoGeneral(
        servicios=[{"nombre":"web","imagen":"python:3.12-alpine","comando":["python","server.py"]}],
        entrada="web",puerto=8081).model_dump(),
        "imagenes":{"web":image},"proxy":image,"imagen":image["id"]}
    return sello({"version":"w"*16,"componentes":[c for c,_ in data],"runtime":runtime,
        "criterios":[h["criterio"]],"historias":[h],"roles":{},"ciclos":None,
        "bloqueos":[],"aprobado":True,"propuesta":{"constructor_workspace":v.VERSION}})


async def test_incremental():
    files=copy.deepcopy(fixture.FILES)
    files[0]["src/main.js"]="/* "+("long context data\n"*2200)+"*/\n"+files[0]["src/main.js"]
    with tempfile.TemporaryDirectory(prefix="openmeld-v2-test-") as tmp:
        with patch.object(fixture,"FILES",files):
            h,antes,data,roots=fixture.setup(Path(tmp))
        assert len(antes["src/main.js"].encode())>u.MAX_RESULT
        base=roots[data[0][0]["repo"]]
        initial=tr.inventario(base)
        cats={c["repo"]:(c,roots[c["repo"]],planificador._catalogo_archivos(roots[c["repo"]]))
              for c,_ in data[1:]}
        plan=planificar(h,data)
        u.comprobar_plan(plan)
        # An identical runtime is not eligible for the legacy V1.
        old=copy.deepcopy(plan);old["propuesta"]["constructor_workspace"]=u.VERSION;sello(old)
        try:u.comprobar_plan(old)
        except ValueError:pass
        else:raise AssertionError("V1 changed scope")
        tampered=copy.deepcopy(plan);tampered["runtime"]["contrato"]["puerto"]=9090
        try:u.comprobar_plan(tampered)
        except ValueError:pass
        else:raise AssertionError("Unsealed runtime change")
        drafts=[]
        reviews=[]
        calls=[]
        async def save(b):drafts.append(copy.deepcopy(b))
        async def review(tarea,system,prompt,schema,max_tokens=8000):
            assert tarea=="pruebas" and schema==Revision
            reviews.append(prompt)
            return Revision(decision="aprobar",evidencia="Controlled review")
        class Model:
            async def proponer(self,c):
                i=len(calls);calls.append(c)
                last=c["ultimo_resultado"] or {}
                if i==0:return v.Accion(accion="leer_fuente",repo="fixture/math",archivo="src/total.js")
                if i==1:return v.Accion(accion="copiar",archivo="src/total.js",referencia=last["referencia"],motivo="Copiar funcion")
                if i==2:
                    assert "src/total.js" in c["cambios_preparados"]
                    return v.Accion(accion="leer_fuente",repo="fixture/math",archivo="src/round.js")
                if i==3:return v.Accion(accion="copiar",archivo="src/round.js",referencia=last["referencia"],motivo="Copiar dependencia")
                if i==4:return v.Accion(accion="leer_fuente",repo="fixture/format",archivo="src/format.js")
                if i==5:return v.Accion(accion="copiar",archivo="src/format.js",referencia=last["referencia"],motivo="Copiar formato")
                if i==6:return v.Accion(accion="crear",archivo="package.json",reemplazar="{}",motivo="Test scope")
                if i==7:
                    assert "error" in last
                    return v.Accion(accion="leer",archivo="src/main.js",desde=len(antes["src/main.js"])-100)
                if i==8:return v.Accion(accion="editar",archivo="src/main.js",referencia=last["referencia"],buscar="'Sin calcular'",reemplazar="'Total verificado'",motivo="Editar al final del archivo grande")
                if i==9:return v.Accion(accion="editar",archivo="src/main.js",referencia=calls[8]["ultimo_resultado"]["referencia"],buscar="'Total verificado'",reemplazar="'Stale'",motivo="Test stale reference")
                if i==10:
                    assert "error" in last
                    return v.Accion(accion="finalizar",motivo="Integracion lista para pruebas")
                raise AssertionError("Unexpected step")
        paused=False
        async def pause():
            nonlocal paused
            if not paused and drafts and "src/total.js" in drafts[-1]["estado"]["cambios"]:
                paused=True
                return True
            return False
        with patch.object(ia,"estructurado",side_effect=review):
            m=Model()
            assert await u.ejecutar(h,antes,cats,base,plan,pause,guardar=save,motor_ia=m)==(None,None,None)
            assert len(calls)==2 and drafts[-1]["estado"]["cambios"]["src/total.js"]==files[1]["src/total.js"]
            after,rev,sig=await u.ejecutar(h,antes,cats,base,plan,pause,borrador=drafts[-1],guardar=save,motor_ia=m)
        assert rev["decision"]=="aprobar" and rev["constructor"]["operaciones"]>=10
        assert len(calls)==11 and len(reviews)>=5
        assert "Total verificado" in after["src/main.js"] and len(after["src/main.js"])>u.MAX_RESULT
        assert after["src/total.js"]==files[1]["src/total.js"] and after["src/format.js"]==files[2]["src/format.js"]
        assert len(rev["fuentes"])==3 and all(x["modo"]=="copia_exacta" for x in rev["fuentes"])
        assert tr.inventario(base)==initial and "package.json" not in after
        print("PASS V2: 11 operations, large source, three pinned donor copies, pause/resume, stale refs and scope; review and original intact",flush=True)

        # Pause after model response but before its execution: resume the exact
        # pending action without another inference or broadening its authority.
        drafts.clear()
        pending_calls=[]
        class PendingModel:
            async def proponer(self,c):
                pending_calls.append(c)
                if len(pending_calls)==1:
                    return v.Accion(accion="leer",archivo="src/main.js")
                assert len(pending_calls)==2 and c["ultimo_resultado"]["referencia"]
                return v.Accion(accion="bloqueo",motivo="Fin deliberado de regresion")
        paused_pending=False
        async def pause_pending():
            nonlocal paused_pending
            if not paused_pending and drafts and drafts[-1]["estado"]["pendiente"]:
                paused_pending=True
                return True
            return False
        m=PendingModel()
        assert await u.ejecutar(h,antes,cats,base,plan,pause_pending,guardar=save,motor_ia=m)==(None,None,None)
        assert len(pending_calls)==1 and drafts[-1]["estado"]["pendiente"]["accion"]=="leer"
        resumed=await u.ejecutar(h,antes,cats,base,plan,pause_pending,borrador=drafts[-1],guardar=save,motor_ia=m)
        assert len(pending_calls)==2 and resumed[0] is None
        assert tr.inventario(base)==initial
        print("PASS V2: persisted pending action resumed without repeated inference",flush=True)


async def test_docker():
    if sandbox.modo()!="docker":
        raise RuntimeError("Docker required for real strict shell test")
    image=(await asyncio.to_thread(runtime_docker._pin,"python:3.12-alpine"))["id"]
    with tempfile.TemporaryDirectory(prefix="openmeld-v2-shell-") as tmp:
        root=Path(tmp);(root/"marker.txt").write_text("original",encoding="utf8")
        command="""python - <<'PY'
import os
from pathlib import Path
assert os.getuid()!=0
assert not Path('/var/run/docker.sock').exists()
assert 'OPENMELD_TEST_SECRET' not in os.environ
assert not any(line.split()[1]=='00000000' for line in Path('/proc/net/route').read_text().splitlines()[1:])
assert Path('marker.txt').read_text()=='original'
try:
    Path('/source/marker.txt').write_text('forbidden')
except OSError: pass
else: raise AssertionError('host bind writable')
Path('marker.txt').write_text('scratch')
print('docker-offline-nonroot-scratch')
PY"""
        with patch.dict(os.environ,{"OPENMELD_TEST_SECRET":"test-only"}), sandbox.imagen_fijada(image):
            r=await sandbox.ejecutar(["/bin/sh","-c",command],root,estricto=True,timeout=30)
            assert r["codigo"]==0 and "docker-offline-nonroot-scratch" in r["salida"],r
            assert (root/"marker.txt").read_text(encoding="utf8")=="original"
            for kwargs in ({"red":True},{"red":False}):
                if kwargs["red"]:
                    try:await sandbox.ejecutar(["/bin/sh","-c","true"],root,estricto=True,**kwargs)
                    except ValueError:pass
                    else:raise AssertionError("Network shell enabled")
            with patch.object(sandbox,"modo",return_value="local"):
                try:await sandbox.ejecutar(["/bin/sh","-c","true"],root,estricto=True)
                except ValueError:pass
                else:raise AssertionError("Host fallback")
        print("PASS real Docker: nonroot, no host secret/socket/network, read-only mount, disposable writes",flush=True)


async def main():
    await test_incremental()
    await test_docker()


if __name__=="__main__":
    asyncio.run(main())
