"""GuardDog belongs to source protection; construction retains independent gates."""
import asyncio, hashlib, io, json, os, sys, tempfile, zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="openmeld-guarddog-scope-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),OPENFORGE_LOCAL="1",
                      SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import ensamblaje, orquestacion
    from app.validacion import preflight, cadena_suministro as cs, motor, sandbox
    repo=Path(tmp)/"source";repo.mkdir()
    (repo/"package.json").write_text(json.dumps({"name":"fixture","version":"1.0.0","scripts":{"build":"node index.js"}}))
    (repo/"package-lock.json").write_text(json.dumps({"lockfileVersion":3,"packages":{"":{}}}))
    (repo/"index.js").write_text("console.log('fixture');")
    (repo/"LICENSE").write_text("MIT fixture")
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w") as z:
        for f in repo.iterdir():z.write(f,"root/"+f.name)
    archive=b.getvalue();sha="a"*40;digest=hashlib.sha256(archive).hexdigest()
    ok=lambda n:{"nombre":n,"estado":"ok","detalle":"fixture"}
    async def run():
        with patch.object(preflight,"manifiesto",return_value=ok("Manifiesto npm")),patch.object(preflight,"antivirus",AsyncMock(return_value=ok("Antivirus"))) as av,patch.object(preflight,"semgrep",AsyncMock(return_value=ok("Semgrep"))),patch.object(preflight,"trivy",AsyncMock(return_value=ok("Trivy"))),patch.object(cs,"openssf",AsyncMock(return_value=ok("OpenSSF Malicious Packages"))) as osv,patch.object(cs,"guarddog",AsyncMock(return_value=ok("GuardDog"))) as guard:
            report=await preflight.archivo(archive)
            assert report["estado"]=="sin_hallazgos" and guard.await_count==1
            c={"commit":sha,"seguridad":{**report,"sha256_fuente":digest}}
            prior=orquestacion.guarddog_de_fuente(c,sha,digest)
            assert prior["estado"]=="ok"
            assert orquestacion.guarddog_de_fuente(c,"b"*40,digest) is None
            assert orquestacion.guarddog_de_fuente(c,sha,"b"*64) is None
            pending={"commit":sha,"seguridad":{"sha256_fuente":digest,"pruebas":[{"nombre":"GuardDog","estado":"pendiente"}]}}
            assert orquestacion.guarddog_de_fuente(pending,sha,digest) is None
            report2,_=await ensamblaje.evidencia(archive,guarddog_previo=prior)
            assert report2["estado"]=="sin_hallazgos" and guard.await_count==1
            assert any(r.get("reutilizado") for r in report2["pruebas"] if r["nombre"]=="GuardDog")
            report3=await preflight.archivo(archive,incluir_guarddog=False)
            assert report3["estado"]=="sin_hallazgos" and not any(r["nombre"]=="GuardDog" for r in report3["pruebas"])
            assert guard.await_count==1 and osv.await_count==3
            # A different source requires a new protection audit.
            await ensamblaje.evidencia(archive)
            assert guard.await_count==2
            (repo/"node_modules").mkdir()
            async def shell(args,*a,**kw):
                if args[:2]==["npm","ci"]:return {"codigo":0,"salida":"","segundos":1}
                if args[:2]==["npm","audit"]:return {"codigo":1,"salida":json.dumps({"metadata":{"vulnerabilities":{"high":1,"critical":0,"total":1}}}),"segundos":1}
                raise AssertionError("Untrusted script must not run")
            with patch.object(sandbox,"modo",return_value="docker"),patch.object(sandbox,"ejecutar",AsyncMock(side_effect=shell)) as commands:
                try:await motor.validar(repo,"/",Path(tmp)/"dist","http://127.0.0.1:1")
                except ValueError as e:assert "npm audit" in str(e)
                else:raise AssertionError("High vulnerability was not blocked")
                assert commands.await_count==2 and guard.await_count==2
                assert av.await_args.args[0]==repo/"node_modules"
            print("Stage 4 source audit, exact commit/hash reuse, no GuardDog in build; antivirus and npm audit retained.")
            guard.return_value={"nombre":"GuardDog","estado":"aviso","detalle":"fixture finding"}
            report4=await preflight.archivo(archive)
            assert report4["estado"]=="con_avisos"
            candidate={"repo":"fixture/base","licencia":"MIT","commit":sha,"seguridad":{**report4,"sha256_fuente":digest}}
            assert orquestacion.seleccionar({"candidatos":[candidate]},["fixture/base"])==[candidate]
            prior=orquestacion.guarddog_de_fuente(candidate,sha,digest)
            assert prior["estado"]=="aviso"
            before=guard.await_count
            report5,_=await ensamblaje.evidencia(archive,guarddog_previo=prior)
            assert report5["estado"]=="con_avisos" and guard.await_count==before
            assert (await preflight.archivo(archive,incluir_guarddog=False))["estado"]=="sin_hallazgos"
            osv.return_value={"nombre":"OpenSSF Malicious Packages","estado":"bloqueado","detalle":"fixture MAL"}
            assert (await preflight.archivo(archive,incluir_guarddog=False))["estado"]=="bloqueado"
            assert (await preflight.archivo(archive))["estado"]=="bloqueado"
            print("GuardDog advisory selectable and reusable; independent malware gate remains fail-closed.")
    asyncio.run(run())
