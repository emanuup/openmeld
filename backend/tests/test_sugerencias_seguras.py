"""Candidate recommendations and pre-execution gates: no downloaded/executed code."""
import asyncio, io, json, os, sys, tempfile, zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import categorias, ia
from app.agentes import evaluador
from app.validacion import preflight, motor, sandbox

def archive(entries):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w") as z:
        for name,data in entries.items(): z.writestr(name,data)
    return b.getvalue()

def check(name,status):
    return {"nombre":name,"estado":status,"detalle":"fixture"}

async def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)/"repo"
        good={"root/package.json":json.dumps({"scripts":{"build":"vite build"},"dependencies":{"next-auth":"*"}}),
              "root/package-lock.json":json.dumps({"lockfileVersion":3,"packages":{"":{},"node_modules/example":{"resolved":"https://registry.npmjs.org/example/-/example-1.tgz","integrity":"sha512-fixture"}}}),
              "root/src/index.js":"// OIDC integration and x-api-key header"}
        preflight.extraer(archive(good),root)
        assert preflight.manifiesto(root)["estado"]=="ok"
        auth=preflight.autenticacion(root)
        assert auth["sso"]==auth["api"]=="indicios"
        for bad in ("root/../escape.txt","root/a/../../escape.txt","root/a:stream","root/CON.txt","root/.git/config"):
            try: preflight.extraer(archive({bad:"x"}),Path(tmp)/("bad"+str(len(bad))))
            except ValueError: pass
            else: raise AssertionError(bad)
        with patch.object(preflight,"antivirus",new=AsyncMock(return_value=check("AV","ok"))),patch.object(preflight,"semgrep",new=AsyncMock(return_value=check("Semgrep","ok"))),patch.object(preflight,"trivy",new=AsyncMock(return_value=check("Trivy","pendiente"))):
            assert (await preflight.revisar(root))["estado"]=="pendiente"
        with patch.object(preflight,"antivirus",new=AsyncMock(return_value=check("AV","bloqueado"))),patch.object(preflight,"semgrep",new=AsyncMock(return_value=check("Semgrep","ok"))),patch.object(preflight,"trivy",new=AsyncMock(return_value=check("Trivy","ok"))):
            assert (await preflight.revisar(root))["estado"]=="bloqueado"
        def cand(name,pertinente=True,lic="MIT"):
            return {"repo":"fixture/"+name,"rama":"main","descripcion":"fixture","pertinente":pertinente,
                    "estrellas":20,"licencia":lic,"ultimo_cambio":"2026-12-01","tamano_kb":100,"archivado":False}
        rows=[cand("safe"),cand("unsafe"),cand("pending"),cand("other",False),cand("unknown",True,"NOASSERTION")]
        reports=[{"estado":s,"pruebas":[check("AV",s)],"autenticacion":auth} for s in ("sin_hallazgos","bloqueado","pendiente","sin_hallazgos")]
        with patch.object(evaluador.github,"archivo_json",new=AsyncMock(return_value={"dependencies":{"vite":"*"},"scripts":{"build":"vite build"}})),patch.object(evaluador.github,"commit",new=AsyncMock(return_value="a"*40)),patch.object(evaluador.github,"descargar",new=AsyncMock(return_value=b"fixture")) as download,patch.object(preflight,"archivo",new=AsyncMock(side_effect=reports)),patch.object(ia,"estructurado",new=AsyncMock(side_effect=AssertionError("No model in scanner-only test"))):
            result=await evaluador.evaluar(rows,{},categorias.CATEGORIAS["general"],usar_modelo=False)
            by={r["repo"]:r for r in result["candidatos"]}
            assert len(by)==5
            assert [r["repo"] for r in by.values() if r["sugerida"]]==["fixture/safe"]
            assert by["fixture/unsafe"]["excluido"] and by["fixture/unknown"]["excluido"]
            assert not by["fixture/pending"]["sugerida"] and not by["fixture/other"]["sugerida"]
            assert result["recomendado"]=="fixture/safe"
            assert all(c.args[1]=="a"*40 for c in download.call_args_list)
        # No repository command can run when isolation or static checks are missing.
        (root/"LICENSE").write_text("fixture")
        with patch.object(sandbox,"modo",return_value="local"),patch.object(sandbox,"ejecutar",new=AsyncMock()) as run:
            try: await motor.validar(root,"/",Path(tmp)/"dist","http://127.0.0.1")
            except ValueError: pass
            else: raise AssertionError("local execution allowed")
            run.assert_not_called()
        with patch.object(sandbox,"modo",return_value="docker"),patch.object(preflight,"revisar",new=AsyncMock(return_value={"estado":"pendiente"})),patch.object(sandbox,"ejecutar",new=AsyncMock()) as run:
            try: await motor.validar(root,"/",Path(tmp)/"dist","http://127.0.0.1")
            except ValueError: pass
            else: raise AssertionError("unchecked execution allowed")
            run.assert_not_called()
        print("All vs suggestions, untrusted model cannot override, pinned commits, auth evidence, archive and execution gates OK")
asyncio.run(main())
