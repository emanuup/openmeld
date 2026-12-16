"""ADR-0040: actual native Go module download and immutable Docker cache.
No provider invocation. Scanners are real unless explicitly noted in report.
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
from unittest.mock import AsyncMock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
MOD="module example.test/quote\n\ngo 1.25.0\n\nrequire github.com/google/uuid v1.6.0\n"
SUM="github.com/google/uuid v1.6.0 h1:NIvaJDMOsjHA8n1jAhLSgzrAzy1Hgr+hNrb57e+94F0=\ngithub.com/google/uuid v1.6.0/go.mod h1:TIyPZe4MgqvfeYDBFedMoGGpEw/LqOeaOT+nhxU+yHo=\n"
SOURCE="""package main
import (
    "fmt"
    "os"
    "strconv"
    "github.com/google/uuid"
)
func main() {
    n, err := strconv.Atoi(os.Args[1])
    if err != nil { os.Exit(2) }
    id, err := uuid.Parse("123e4567-e89b-42d3-a456-426614174000")
    if err != nil || id.Version() != 4 { os.Exit(3) }
    fmt.Println(n * 125)
}
"""
from test_neutralidad_go_docker import LICENSE

def contrato():
    return {"modo":"comando","servicios":[{"nombre":"cli","imagen":os.getenv("OPENMELD_QA_GO_IMAGE","golang:1.26.10-alpine"),"comando":["./quote"],
        "entorno":{"GOMODCACHE":"/openmeld-deps","GOPROXY":"https://proxy.golang.org","GOSUMDB":"sum.golang.org",
            "GOTOOLCHAIN":"local","GOCACHE":"/tmp/gocache","CGO_ENABLED":"0","GOFLAGS":"-mod=readonly"}}],
        "entrada":"cli","build":[{"servicio":"cli","comando":["go","build","-p","1","-o","quote","."]}],
        "aprovisionamiento":[{"servicio":"cli","declaraciones":["go.mod","go.sum"],
            "registros":["proxy.golang.org","sum.golang.org","storage.googleapis.com"],
            "comando":["go","mod","download"],"verificar":["go","mod","verify"],
            "avisos":[{"purl":"pkg:golang/github.com/google/uuid@v1.6.0","ruta":"github.com/google/uuid@v1.6.0/LICENSE","licencia":"BSD-3-Clause"}]}]}

async def run(root):
    from app import runtime_deps as dep, runtime_docker as d, workspace, ia
    from app.validacion import preflight, fuentes_docker
    from app.runtime_multiservicio import _docker
    workspace.inicializar()
    source=root/"source";source.mkdir()
    for n,t in {"main.go":SOURCE,"go.mod":MOD,"go.sum":SUM,"LICENSE":LICENSE}.items():
        (source/n).write_text(t,encoding="utf8",newline="")
    runtime=await asyncio.to_thread(d.planificar,contrato())
    pid="qa-docker-deps-"+secrets.token_hex(8);version=secrets.token_hex(8)
    h={"id":"H001","criterio":"CLI devuelve 250 para dos noches","comprobacion":{"tipo":"comando","texto":"250","argumentos":["2"]}}
    first=None;second=None;fresh=None
    try:
        # Exercise real download, native Go verification and mandatory scanners.
        with patch.object(ia,"estructurado",side_effect=AssertionError("No AI in dependency QA")):
            await d.auditar_imagenes(runtime)
            records=await dep.preparar(runtime,source);first=records["cli"]
            assert not first["reutilizada"] and first["inventario"]["bytes"]>0
            print("PASS actual native Go dependency download, cache sealed after AV/Trivy/OSV/licenses",first["inventario"],flush=True)
            with patch.object(dep,"_descargar",side_effect=AssertionError("Repeated download")):
                reused=await dep.preparar(runtime,source);second=reused["cli"]
                assert second["reutilizada"] and second["volumen"]==first["volumen"] and second["inventario"]==first["inventario"]
                print("PASS same immutable volume reused by a recreated container without download",flush=True)
                hf=await d.preparar(pid,version,runtime,source)
            ev=await d.verificar_comandos(pid,version,hf,[h])
            assert ev["comandos"]["H001"]["ok"] and ev["comandos"]["H001"]["salida"]=="250",ev
            print("PASS real offline Go compilation and execution of external module",flush=True)
            # Verify cache cannot be written from a build/runtime mount.
            probe=_docker("run","--rm","--network","none","--read-only","--cap-drop","ALL","--user","1000:1000",*dep.montajes(reused,"cli"),
                "--entrypoint","/bin/sh",runtime["imagenes"]["cli"]["id"],"-c","! touch /openmeld-deps/should-not-write",capturar=True,timeout=30)
            assert probe["codigo"]==0
            print("PASS read-only dependency mount",flush=True)
            # Actual exported package, source and dependency evidence; no cache payload.
            export=root/"export";export.mkdir()
            d.exportar(export,runtime,pid,version)
            rr=export/"openmeld-runtime"
            assert (rr/"dependencias-docker/inventario.json").is_file()
            assert not any(p.name=="uuid@v1.6.0" for p in export.rglob("*"))
            from zipfile import ZipFile,ZIP_DEFLATED
            target=Path(".openmeld/qa-docker-deps")/pid
            target.mkdir(parents=True,exist_ok=False)
            zpath=target/"delivery.zip"
            with ZipFile(zpath,"w",ZIP_DEFLATED) as z:
                for p in sorted(export.rglob("*")):
                    if p.is_file():z.write(p,p.relative_to(export).as_posix())
            clean=root/"clean"
            with ZipFile(zpath) as z:z.extractall(clean)
            # Empty cache namespace (distinct local index) and fresh volume.
            with patch.object(workspace,"RAIZ",root/"independent-cache"):
                independent=await asyncio.to_thread(d.planificar,json.loads((clean/"openmeld-runtime/contrato.json").read_text(encoding="utf8")))
                rebuilt=root/"rebuilt";rebuilt.mkdir()
                for n in ("main.go","go.mod","go.sum","LICENSE"):
                    shutil.copyfile(clean/"openmeld-runtime/app"/n,rebuilt/n)
                fresh=(await dep.preparar(independent,rebuilt))["cli"]
                assert not fresh["reutilizada"] and fresh["volumen"]!=first["volumen"]
                hf2=await d.preparar(pid+"-clean",version,independent,rebuilt)
                ev2=await d.verificar_comandos(pid+"-clean",version,hf2,[h])
                assert ev2["comandos"]["H001"]["ok"],ev2
                print("PASS independent ZIP reconstruction with empty dependency cache",flush=True)
            # Only mutate the QA-owned volume deliberately. The verified
            # previous artifacts and other projects are never touched.
            _docker("run","--rm","--network","none","--read-only","--cap-drop","ALL","--user","1000:1000",*dep._montaje(first,False),
                "--entrypoint","/bin/sh",runtime["imagenes"]["cli"]["id"],"-c","printf test > /openmeld-deps/qa-tamper",timeout=30)
            try:await dep.preparar(runtime,source)
            except ValueError as exc:assert "Cache alterada" in str(exc),str(exc)
            else:raise AssertionError("Tampered cache reused")
            print("PASS tampered cache rejected",flush=True)
            report={"scope":"native_docker_dependency_cache","model":"none","scanners":"real",
                "no_paid_ai":True,"package":first["purls"],"volume_bytes":first["inventario"]["bytes"],
                "files":first["inventario"]["archivos"],"first_download":True,"reuse_without_download":True,
                "offline_compile":True,"read_only_mount":True,"clean_zip_rebuild":True,
                "tamper_rejected":True,"zip":str(zpath),"zip_bytes":zpath.stat().st_size,
                "zip_sha256":hashlib.sha256(zpath.read_bytes()).hexdigest()}
            out=Path("qa/reports")/(pid+".json");out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2),encoding="utf8")
            print(json.dumps(report),flush=True)
    finally:
        for p in (pid,pid+"-clean"):
            await asyncio.to_thread(d.detener,p,True)
        for rec in (first,fresh):
            if rec:
                await asyncio.to_thread(dep._remove,"volume",rec["volumen"])

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="openmeld-deps-qa-") as td:
        root=Path(td)
        os.environ.update(OPENFORGE_DATA=str(root/"db.json"),OPENFORGE_LOCAL="1",OPENFORGE_MOCK="1",
            OPENFORGE_SESIONES=str(root/"sessions"),SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
        asyncio.run(run(root))
