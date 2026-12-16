"""Actual native pip resolution + exact V2 review. No paid model.
The Go image fixture was blocked by real Trivy image checks; use the reviewed
Python toolchain instead. Pip resolves and reports exact wheel identity; the
fixture formats that report as a requirements hash lock, not a resolver.
"""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shlex
import sys
import tempfile
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_dependencias_pip_portable import contract, LOCK, SOURCE, EXPECTED, LICENSE

async def run(root):
    from app import runtime_docker as d, workspace, ia, orquestacion_v2 as v2
    from app.agentes import constructor_workspace_v2 as cv
    workspace.inicializar()
    source=root/"source";source.mkdir()
    unlocked="colorama==0.4.6\n"
    for n,t in {"main.py":SOURCE,"requirements.txt":unlocked,"LICENSE":LICENSE}.items():
        (source/n).write_text(t,encoding="utf8",newline="")
    c=contract()
    formatter="""import json
from pathlib import Path
rows=json.loads(Path('/tmp/pip-report.json').read_text())['install']
assert len(rows)==1
p=rows[0];m=p['metadata'];h=p['download_info']['archive_info']['hashes']['sha256']
assert m['name'].lower()=='colorama' and m['version']=='0.4.6' and len(h)==64
Path('requirements.txt').write_text(m['name'].lower()+'=='+m['version']+' --hash=sha256:'+h+'\\n')
"""
    command="python -m pip install --dry-run --ignore-installed --no-deps --only-binary=:all: --report /tmp/pip-report.json -r requirements.txt && python -c "+shlex.quote(formatter)
    c["aprovisionamiento"][0]["resolver"]=["/bin/sh","-c",command]
    runtime=await asyncio.to_thread(d.planificar,c)
    h={"id":"H001","criterio":"Resolver y fijar dependencia externa y mostrar su version",
        "archivos":["requirements.txt"],"nuevos":[],"metodologia":"skills-v1","infraestructura":runtime["contrato"],
        "trasplante":{"destinos":["requirements.txt"],"fuentes":[]},"revision":None,"firmas":[],
        "comprobacion":{"tipo":"comando","texto":EXPECTED,"argumentos":[]}}
    plan={"version":"fixture-resolve-1","trasplante_hash":"fixture-resolve-scope","runtime":runtime}
    antes=v2.entrada_historia(source,h);assert antes=={"requirements.txt":unlocked}
    assert not v2.ruta_valida("requirements.txt") and v2.ruta_valida("requirements.txt",{"requirements.txt"})
    assert not v2.ruta_valida("tests/requirements.txt",{"tests/requirements.txt"}) and not v2.ruta_valida(".npmrc",{".npmrc"})
    async def review(tarea,system,prompt,schema,max_tokens=1000):
        ctx=json.loads(prompt)
        assert ctx["archivo"]=="requirements.txt" and ctx["origen"]=="salida real gestor nativo Docker"
        assert ctx["despues"]==LOCK
        return schema(decision="aprobar",evidencia="Fixture: exact native wheel hash reviewed")
    work=cv.Trabajo(h,antes,{},source,plan,None,None,None)
    with patch.object(ia,"estructurado",side_effect=review):
        result=await work.paso(cv.Accion(accion="resolver_dependencias",servicio="cli",motivo="Fijar hash exacto del paquete mediante reporte nativo pip"))
    assert result["estado"]=="preparado" and work.actuales["requirements.txt"]==LOCK
    assert (source/"requirements.txt").read_text(encoding="utf8")==unlocked
    assert work.revisiones[0]["revision"]["decision"]=="aprobar"
    print("PASS V2 action resolves actual pip wheel hash, exact reviewed scope, approved source unchanged",flush=True)
    with cv.copia(source,h,antes,work.actuales) as (_,copy):
        assert (copy/"requirements.txt").read_text(encoding="utf8")==LOCK
    result=await work.paso(cv.Accion(accion="ejecutar",servicio="cli",comando="python main.py"))
    assert result["codigo"]==0 and result["salida"]==EXPECTED,result
    assert (source/"requirements.txt").read_text(encoding="utf8")==unlocked
    print("PASS next native V2 diagnostic provisions the reviewed lock and executes offline",flush=True)
    # Explicitly clean only volumes created in the fixture's own index.
    from app import runtime_deps as deps
    for p in (workspace.RAIZ/"docker-dependencies").glob("*.json"):
        r=json.loads(p.read_text(encoding="utf8"))
        await asyncio.to_thread(deps._remove,"volume",deps._volumen(r))
    report={"scope":"V2 native pip resolution and diagnostic","reviewer":"controlled","scanners":"real",
        "actual_native_resolution":True,"native_offline_diagnostic":True,"original_unchanged":True,
        "lock_sha256":hashlib.sha256(LOCK.encode()).hexdigest(),"no_paid_ai":True}
    out=Path("qa/reports")/"native-lock-v2.json";out.write_text(json.dumps(report,indent=2),encoding="utf8")
    print(json.dumps(report),flush=True)

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="openmeld-native-lock-") as td:
        root=Path(td)
        os.environ.update(OPENFORGE_DATA=str(root/"db.json"),OPENFORGE_LOCAL="1",OPENFORGE_MOCK="1",
            OPENFORGE_SESIONES=str(root/"sessions"),SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
        asyncio.run(run(root))
