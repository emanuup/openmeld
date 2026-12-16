"""Opt-in dependency discovery without predeclared package IDs, using real Docker.
The reviewer is controlled; registry, native resolver and scanners are real.
Does not overwrite existing QA reports or use paid AI.
"""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import secrets
import shlex
import sys
import tempfile
from unittest.mock import patch
from zipfile import ZipFile,ZIP_DEFLATED

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_dependencias_pip_portable import contract, LOCK, SOURCE, EXPECTED, LICENSE

def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("invalid dependency evidence accepted")

async def run(root):
    from app import runtime_docker as d, runtime_deps as dep, runtime_dependency_evidence as evidence, workspace, ia, orquestacion_v2 as v2
    from app.agentes import constructor_workspace_v2 as cv
    from app.runtime_multiservicio import _docker
    workspace.inicializar()
    source=root/"source";source.mkdir()
    initial="# dependency to be discovered\n"
    for n,t in {"main.py":SOURCE,"requirements.txt":initial,"LICENSE":LICENSE}.items():
        (source/n).write_text(t,encoding="utf8",newline="")
    c=contract()
    p=c["aprovisionamiento"][0]
    fixed=p.pop("avisos")
    p["licencias_dinamicas"]=["BSD-3-Clause"]
    formatter="""import json
from pathlib import Path
rows=json.loads(Path('/tmp/pip-report.json').read_text())['install']
lines=[]
for row in rows:
    md=row['metadata']
    sha=row['download_info']['archive_info']['hashes']['sha256']
    assert len(sha)==64
    lines.append(md['name'].lower()+'=='+md['version']+' --hash=sha256:'+sha)
Path('requirements.txt').write_text('\\n'.join(sorted(lines))+'\\n')
"""
    command="python -m pip install --dry-run --ignore-installed --only-binary=:all: --report /tmp/pip-report.json -r requirements.txt && python -c "+shlex.quote(formatter)
    p["resolver"]=["/bin/sh","-c",command]
    assert not dep.Aprovisionamiento.model_validate(p).avisos
    reject(lambda:dep.Aprovisionamiento.model_validate({**p,"avisos":fixed}))
    reject(lambda:dep.Aprovisionamiento.model_validate({**p,"licencias_dinamicas":["NOASSERTION"]}))
    simulated_capacity=None
    if "--perfil-pequeno" in sys.argv:
        from app import runtime_policy as policy
        simulated_capacity={"cpus":2,"memoria_mib":2048}
        # Constrain the actual Docker workload to an independently simulated
        # small-machine budget. This is not a test on another physical PC.
        with patch.object(policy,"host_capacity",return_value=(2,2*1024**3)):
            runtime=await asyncio.to_thread(d.planificar,c)
        fitted=d.ContratoGeneral.model_validate(runtime["contrato"])
        policy.validate_host(fitted.servicios,2,2*1024**3,provision=True,aux=policy.helper_limits(fitted))
        assert fitted.recursos_aux is not None
        print("PASS constrained plan",json.dumps(runtime["contrato"]["recursos_aux"]),flush=True)
    else:
        runtime=await asyncio.to_thread(d.planificar,c)
    h={"id":"H001","criterio":"Descubrir, resolver, instalar y usar dependencia externa",
       "archivos":["requirements.txt"],"nuevos":[],"metodologia":"skills-v1","infraestructura":runtime["contrato"],
       "trasplante":{"destinos":["requirements.txt"],"fuentes":[]},"revision":None,"firmas":[],
       "comprobacion":{"tipo":"comando","texto":EXPECTED,"argumentos":[]}}
    plan={"version":"fixture-dynamic-1","trasplante_hash":"fixture-dynamic-scope","runtime":runtime}
    original=json.dumps(runtime,sort_keys=True)
    antes=v2.entrada_historia(source,h)
    work=cv.Trabajo(h,antes,{},source,plan,None,None,None)
    async def review(tarea,system,prompt,schema,max_tokens=1000):
        ctx=json.loads(prompt)
        assert ctx["archivo"]=="requirements.txt"
        return schema(decision="aprobar",evidencia="Fixture: dependency change reviewed in the authorized manifest")
    with patch.object(ia,"estructurado",side_effect=review):
        ref=work.leer("requirements.txt",0)["referencia"]
        r=await work.paso(cv.Accion(accion="editar",archivo="requirements.txt",referencia=ref,
              buscar=initial,reemplazar="colorama==0.4.6\n",motivo="Use the discovered color formatting dependency"))
        assert r["estado"]=="preparado",r
        r=await work.paso(cv.Accion(accion="resolver_dependencias",servicio="cli",motivo="Resolve actual wheel and hash"))
    assert r["estado"]=="preparado" and work.actuales["requirements.txt"]==LOCK,r
    assert json.dumps(runtime,sort_keys=True)==original
    assert (source/"requirements.txt").read_text(encoding="utf8")==initial
    print("PASS V2 discovered dependency after sealed policy, reviewed native resolution, plan and original unchanged",flush=True)
    pid="qa-dynamic-deps-"+secrets.token_hex(8);version=secrets.token_hex(8)
    record=None;clean=None;folder=None
    portable=pid+"-zip"
    def compose(folder,config,*args,capturar=False):
        return _docker("compose","-p",portable,"--project-directory",str(folder),"-f",str(folder/config),*args,
                       timeout=300,**({"capturar":True} if capturar else {}))
    try:
        with cv.copia(source,h,antes,work.actuales) as (_,copy):
            checks,stamp,url,ev=await d.validar(pid,version,runtime,copy,"Dynamic dependency",root/"preview.png",historias=[h])
            assert stamp and url is None and all(x["estado"]=="ok" for x in checks),(checks,ev)
            assert ev["comandos"]["H001"]["ok"],ev
            record=d._config(pid,version)["cache_dependencias"]["cli"]
            assert record["purls"]==["pkg:pypi/colorama@0.4.6"]
            assert all(a["licencia"]=="BSD-3-Clause" for a in record["avisos"])
            assert not record["reutilizada"]
            print("PASS dynamic dependency installed and licensed from actual package metadata, full gates, offline CLI",flush=True)
            with patch.object(dep,"_descargar",side_effect=AssertionError("download not allowed on cache hit")):
                again=(await dep.preparar(runtime,copy))["cli"]
            assert again["reutilizada"] and again["volumen"]==record["volumen"]
            snapshot=root/"snapshot"
            await asyncio.to_thread(dep._snapshot,runtime,record,snapshot)
            assert evidence.descubrir(snapshot,record["purls"])
            (snapshot/"unowned.txt").write_text("not in package record")
            reject(lambda:evidence.descubrir(snapshot,record["purls"]))
            (snapshot/"unowned.txt").unlink()
            notice=snapshot/record["avisos"][0]["ruta"]
            notice.write_bytes(notice.read_bytes()+b"changed")
            reject(lambda:evidence.descubrir(snapshot,record["purls"]))
            print("PASS immutable cache reuse; unowned and altered package files rejected",flush=True)
            export=root/"export";export.mkdir();d.exportar(export,runtime,pid,version)
            target=Path(".openmeld/qa-docker-deps")/pid;target.mkdir(parents=True,exist_ok=False)
            zp=target/"delivery.zip"
            with ZipFile(zp,"w",ZIP_DEFLATED) as z:
                for f in export.rglob("*"):
                    if f.is_file():z.write(f,f.relative_to(export).as_posix())
            clean=root/"clean"
            with ZipFile(zp) as z:z.extractall(clean)
            folder=clean/"openmeld-runtime"
            compose(folder,"aprovisionamiento.yaml","run","--rm","init-cli")
            compose(folder,"aprovisionamiento.yaml","run","--rm","download-cli")
            compose(folder,"aprovisionamiento.yaml","stop","relay-cli")
            compose(folder,"aprovisionamiento.yaml","run","--rm","verify-cli")
            compose(folder,"aprovisionamiento.yaml","--profile","preparar","down")
            assert not _docker("network","ls","--filter","label=com.docker.compose.project="+portable,"-q",timeout=15).strip(),"acquisition networks leaked"
            result=compose(folder,"compose.yaml","run","--rm","-T","cli","python","main.py",capturar=True)
            assert result=={"codigo":0,"salida":EXPECTED,"truncado":False},result
            report={"scope":"dynamic_policy_real_pip_fixture","reviewer":"controlled","scanners":"real",
                    "no_paid_ai":True,"simulated_capacity":simulated_capacity,"sealed_resources":runtime["contrato"].get("recursos_aux"),"plan_unchanged":True,"original_unchanged":True,"purls":record["purls"],
                    "license_evidence":[{k:v for k,v in a.items() if k!="texto"} for a in record["avisos"]],
                    "cache_reuse":True,"unowned_and_tampered_rejected":True,"independent_zip_rebuild":True,
                    "controls":checks,"zip":zp.as_posix(),"zip_sha256":hashlib.sha256(zp.read_bytes()).hexdigest()}
            path=Path("qa/reports")/(pid+".json");path.write_text(json.dumps(report,indent=2),encoding="utf8")
            print("PASS independent ZIP rebuild of newly discovered dependency",path,flush=True)
    finally:
        if folder:
            for config in ("compose.yaml","aprovisionamiento.yaml"):
                try:compose(folder,config,*( ["--profile","preparar"] if config=="aprovisionamiento.yaml" else [] ),"down","--volumes","--remove-orphans")
                except RuntimeError as exc:print("cleanup",config,str(exc),flush=True)
        await asyncio.to_thread(d.detener,pid,True)
        for idx in (workspace.RAIZ/"docker-dependencies").glob("*.json"):
            r=json.loads(idx.read_text(encoding="utf8"))
            await asyncio.to_thread(dep._remove,"volume",dep._volumen(r))

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="openmeld-dynamic-qa-") as td:
        root=Path(td)
        os.environ.update(OPENFORGE_DATA=str(root/"db.json"),OPENFORGE_LOCAL="1",OPENFORGE_MOCK="1",
            OPENFORGE_SESIONES=str(root/"sessions"),SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
        asyncio.run(run(root))
