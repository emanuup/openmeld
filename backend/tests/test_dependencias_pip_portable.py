"""Real pip dependency, verified Docker volume, full runtime, portable Compose.
No AI or mocked scanner. All generated resources are specific to this QA.
"""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_neutralidad_go_docker import LICENSE

SOURCE='import colorama\nprint(colorama.__version__)\n'
LOCK='colorama==0.4.6 --hash=sha256:4f1d9991f5acc0ca119f9d443620b77f9d6b33703e51011c16baf57afb285fc6\n'
EXPECTED="0.4.6"
def contract():
    return {"modo":"comando","servicios":[{"nombre":"cli","imagen":"python:3.12-alpine","comando":["python","main.py"],
        "entorno":{"PYTHONPATH":"/openmeld-deps","PYTHONDONTWRITEBYTECODE":"1","PIP_DISABLE_PIP_VERSION_CHECK":"1",
            "PIP_NO_CACHE_DIR":"1","PIP_INDEX_URL":"https://pypi.org/simple"}}],
        "entrada":"cli","build":[],
        "aprovisionamiento":[{"servicio":"cli","declaraciones":["requirements.txt"],"registros":["pypi.org","files.pythonhosted.org"],
            "comando":["python","-m","pip","install","--require-hashes","--no-deps","--only-binary=:all:","--no-compile","--target","/openmeld-deps","-r","requirements.txt"],
            "verificar":["python","-m","pip","check"],"runtime":True,
            "avisos":[{"purl":"pkg:pypi/colorama@0.4.6","ruta":"colorama-0.4.6.dist-info/licenses/LICENSE.txt","licencia":"BSD-3-Clause"}]}]}

async def run(root):
    from app import runtime_deps as dep, runtime_docker as d, workspace
    from app.runtime_multiservicio import _docker
    from unittest.mock import patch
    workspace.inicializar()
    source=root/"source";source.mkdir()
    for n,t in {"main.py":SOURCE,"requirements.txt":LOCK,"LICENSE":LICENSE}.items():(source/n).write_text(t,encoding="utf8",newline="")
    runtime=await asyncio.to_thread(d.planificar,contract())
    pid="qa-pip-portable-"+secrets.token_hex(8);version=secrets.token_hex(8)
    portable=pid+"-zip"
    h={"id":"H001","criterio":"Mostrar version real de colorama instalada","comprobacion":{"tipo":"comando","texto":EXPECTED,"argumentos":[]}}
    record=None;clean=None
    def compose(folder,config,*args,capturar=False):
        return _docker("compose","-p",portable,"--project-directory",str(folder),"-f",str(folder/config),*args,
                       timeout=300,**({"capturar":True} if capturar else {}))
    try:
        checks,hf,url,ev=await d.validar(pid,version,runtime,source,"Colorama",root/"preview.png",historias=[h])
        assert url is None and all(x["estado"]=="ok" for x in checks),(checks,ev)
        assert ev["comandos"]["H001"]["ok"],ev
        record=d._config(pid,version)["cache_dependencias"]["cli"]
        assert not record["reutilizada"] and record["inventario"]["bytes"]>0
        print("PASS full real Python image/source/cache/artifact/security and CLI gates",flush=True)
        with patch.object(dep,"_descargar",side_effect=AssertionError("re-download forbidden")):
            again=await dep.preparar(runtime,source)
        assert again["cli"]["volumen"]==record["volumen"] and again["cli"]["reutilizada"]
        assert again["cli"]["inventario"]==record["inventario"]
        print("PASS pip cache reused read-only without download",flush=True)
        export=root/"export";export.mkdir();d.exportar(export,runtime,pid,version)
        target=Path(".openmeld/qa-docker-deps")/pid;target.mkdir(parents=True,exist_ok=False)
        zp=target/"delivery.zip"
        with ZipFile(zp,"w",ZIP_DEFLATED) as z:
            for p in sorted(export.rglob("*")):
                if p.is_file():z.write(p,p.relative_to(export).as_posix())
        assert not any("dist-info" in p.name or p.name=="colorama" for p in export.rglob("*"))
        clean=root/"clean"
        with ZipFile(zp) as z:z.extractall(clean)
        folder=clean/"openmeld-runtime"
        assert (folder/"aprovisionamiento.yaml").is_file()
        # Run the standalone Docker-native recipe without invoking any OpenMeld
        # provision/build/runtime functions against the extracted folder.
        compose(folder,"aprovisionamiento.yaml","run","--rm","init-cli")
        compose(folder,"aprovisionamiento.yaml","run","--rm","download-cli")
        compose(folder,"aprovisionamiento.yaml","stop","relay-cli")
        compose(folder,"aprovisionamiento.yaml","run","--rm","verify-cli")
        compose(folder,"aprovisionamiento.yaml","--profile","preparar","down")
        assert not _docker("network","ls","--filter","label=com.docker.compose.project="+portable,"-q",timeout=15).strip(),"acquisition networks leaked"
        output=compose(folder,"compose.yaml","run","--rm","-T","cli","python","main.py",capturar=True)
        assert output=={"codigo":0,"salida":EXPECTED,"truncado":False},output
        info=json.loads(_docker("volume","inspect",portable+"_deps-cli",timeout=15))
        assert info[0]["Name"]!=record["volumen"]
        print("PASS standalone ZIP reconstruction with fresh private Compose volume and runtime mount",flush=True)
        report={"scope":"actual_pip_full_gates_portable_zip","model":"none","scanners":"real","no_paid_ai":True,
                "image":runtime["imagenes"]["cli"],"purls":record["purls"],"volume_bytes":record["inventario"]["bytes"],
                "files":record["inventario"]["archivos"],"reuse_without_download":True,
                "standalone_compose_rebuild":True,"runtime_read_only_mount":True,"controls":checks,
                "zip":str(zp),"zip_bytes":zp.stat().st_size,"zip_sha256":hashlib.sha256(zp.read_bytes()).hexdigest()}
        out=Path("qa/reports")/(pid+".json");out.write_text(json.dumps(report,indent=2),encoding="utf8");print(json.dumps(report),flush=True)
    finally:
        if clean:
            for config in ("compose.yaml","aprovisionamiento.yaml"):
                try:compose(clean/"openmeld-runtime",config,*( ["--profile","preparar"] if config=="aprovisionamiento.yaml" else [] ),"down","--volumes","--remove-orphans")
                except RuntimeError as exc:print("cleanup",config,str(exc),flush=True)
        await asyncio.to_thread(d.detener,pid,True)
        if record:await asyncio.to_thread(dep._remove,"volume",record["volumen"])

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="openmeld-pip-portable-") as td:
        root=Path(td)
        os.environ.update(OPENFORGE_DATA=str(root/"db.json"),OPENFORGE_LOCAL="1",OPENFORGE_MOCK="1",
            OPENFORGE_SESIONES=str(root/"sessions"),SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
        asyncio.run(run(root))
