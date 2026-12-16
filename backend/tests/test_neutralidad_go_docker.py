"""ADR-0039: native OpenMeld Go CLI assembly, real build/run/ZIP.
Controlled inference and scanners; no real-provider or public-repo claim.
"""
import asyncio
import copy
import hashlib
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
from contextlib import ExitStack
from unittest.mock import AsyncMock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_ensamblaje_v4 import archive

BASE = """package main

import (
    "fmt"
    "os"
    "strconv"
)

func main() {
    if len(os.Args) != 2 { os.Exit(2) }
    n, err := strconv.Atoi(os.Args[1])
    if err != nil { os.Exit(2) }
    fmt.Println(n * 0)
}
"""
DONOR = """package main

func quote(n int) int {
    return n * 125
}
"""
LICENSE = "MIT License\n\nCopyright (c) OpenMeld test fixture\n\nPermission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the \"Software\"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:\n\nThe above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.\n\nTHE SOFTWARE IS PROVIDED \"AS IS\", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.\n"


async def run(tmp):
    from app import store, workspace, orquestador as o, orquestacion, ensamblaje, ia, orquestacion_v2 as v2, runtime_docker as d, entrega_local, trasplante as tr
    from app.agentes import constructor_workspace_v2 as cv, constructor_universal as u, tester, tester_e2e as e2e, planificador
    from app.validacion import preflight, fuentes_docker

    workspace.inicializar()
    runid=secrets.token_hex(8)
    pid="qa-neutral-go-"+runid
    independent=pid+"-zip"
    version=secrets.token_hex(8)
    seg={"estado":"sin_hallazgos","pruebas":[]}
    sources=[
        ("fixture/quote-cli",{"main.go":BASE,"LICENSE":LICENSE,"config/custom.format":"rate=125\n","assets/sample.data":b"\x00\xff\x10"}),
        ("fixture/pricing-go",{"pricing.go":DONOR,"LICENSE":LICENSE}),
    ]
    cs=[];roots={}
    for i,(repo,files) in enumerate(sources):
        raw=archive(files);root=tmp/("source-"+str(i));preflight.extraer(raw,root)
        sha=str(i+1)*40;workspace.original(pid,sha,raw)
        roots[repo]=root
        cs.append({"repo":repo,"commit":sha,"sha256":hashlib.sha256(raw).hexdigest(),
            "licencia":"MIT","constructor":"Docker" if i==0 else None,"seguridad":seg,
            "estrategia":"base" if i==0 else "fuente","evidencia":ensamblaje.inspeccionar(root)})
    assert not ensamblaje.contrato(cs,permitir_fuentes=True)
    catalog=planificador._catalogo_archivos(roots[cs[0]["repo"]])
    assert catalog["main.go"]["editable"] and catalog["config/custom.format"]["editable"]
    assert "assets/sample.data" not in catalog and not catalog["LICENSE"]["editable"]
    assert v2.ruta_valida("src/game.zig") and v2.ruta_valida("src/main.gd") and v2.ruta_valida("src/Engine.cpp")
    assert not v2.ruta_valida("go.mod") and not v2.ruta_valida("tests/main.go") and not v2.ruta_valida("test_main.go")
    # More than 12 valid services no longer rejected by schema. Do not
    # allocate thirteen live containers just to test the former cap.
    large=d.ContratoGeneral(servicios=[{"nombre":"job"+str(i),"imagen":"alpine:latest","codigo":i==0,"comando":["true"]} for i in range(13)],entrada="job0",modo="comando")
    assert len(large.servicios)==13
    runtime=await asyncio.to_thread(d.planificar,{"modo":"comando","servicios":[
        {"nombre":"cli","imagen":"golang:1.25-alpine","comando":["./quote"]}],
        "entrada":"cli","build":[{"servicio":"cli","comando":["env","GO111MODULE=off","GOCACHE=/tmp/gocache","GOTOOLCHAIN=local","CGO_ENABLED=0","go","build","-p","1","-o","quote","main.go","pricing.go"]}]})
    assert runtime["proxy"] is None and not runtime["contrato"]["puerto"]
    assert set(d._compose(runtime,False,portable=True)["services"])=={"cli"}
    assert "ports" not in d._compose(runtime,False,portable=True)["services"]["cli"]
    roles={r:{"proveedor":"codex","modelo":"fixture"} for r in orquestacion.ROLES}
    criterios=["Con argumento 2, la calculadora CLI devuelve exactamente 250","Con argumento 3, la calculadora CLI devuelve exactamente 375"]
    refs=[{"repo":c["repo"],"commit":c["commit"],"ruta":r,"id":"P"+str(i)} for i,(c,r) in enumerate(zip(cs,("main.go","pricing.go")))]
    cobertura=[
        {"requisito":criterios[0],"repos":[c["repo"] for c in cs],"enfoque":"Reutilizar cotizador Go en CLI",
         "archivos":["main.go"],"nuevos":["pricing.go"],"evidencias_reuso":refs,
         "delta_propio":"Invocar la funcion donante para el argumento real","comprobacion":{"tipo":"comando","argumentos":["2"],"texto":"250"}},
        {"requisito":criterios[1],"repos":[cs[0]["repo"]],"enfoque":"Comprobar segundo argumento",
         "archivos":[],"nuevos":[],"evidencias_reuso":[refs[0]],
         "comprobacion":{"tipo":"comando","argumentos":["3"],"texto":"375"}}
    ]
    for c in cobertura:c["trasplante"]=tr.contrato_criterio(c,{x["repo"]:x for x in cs},roots,cs[0]["repo"])
    assert cobertura[0]["trasplante"]["estado"]=="parcial"
    hs=v2.construir_historias(criterios,cobertura,cs,roles)
    for h in hs:h.update(metodologia="skills-v1",spari=True,infraestructura=runtime["contrato"])
    plan={"esquema":2,"version":version,"aprobado":True,"bloqueos":[],"componentes":cs,
          "tareas":orquestacion.tareas(cs),"criterios":criterios,"ciclos":None,"historias":hs,"roles":roles,
          "runtime":runtime,"metodologia":"skills-v1","metodologia_pruebas":"tester-v3",
          "trasplante_version":tr.VERSION,"trasplante_revision":tr.REVISION,
          "propuesta":{"resumen":"Fixture CLI Go","cobertura":cobertura,"pendientes":[],"constructor_workspace":cv.VERSION}}
    plan["trasplante_hash"]=plan["trasplante_aprobado"]=tr.sello(plan)
    u.comprobar_plan(plan)
    tampered=copy.deepcopy(plan)
    tampered["historias"][0]["comprobacion"]["texto"]="0"
    try:tr.verificar_plan(tampered)
    except ValueError:pass
    else:raise AssertionError("Changed acceptance criteria accepted")
    req={"nombre_negocio":"Cotizador CLI","funcionalidades":criterios,"criterios_aceptacion":criterios,"fuera_de_alcance":[]}
    await store.put_project({"id":pid,"spari":True,"trasplante":True,"status":"trabajando","etapa_orquestacion":"construccion",
        "conexion":{"proveedor":"codex","modelo":"fixture","sesion":"sesion_fixture_neutral_00001"},"categoria":"general",
        "requisitos":req,"uso":ia.uso_nuevo(),"events":[],"correcciones":0,"plan_integracion":plan,
        "seleccion":[c["repo"] for c in cs],"candidatos":[{"repo":cs[0]["repo"],"url":"https://github.com/fixture/quote-cli",
            "estrellas":1,"ultimo_cambio":"2026-12-15","licencia":"MIT","constructor":"Docker"}]})
    ops=[];calls=[]
    async def model(tarea,system,prompt,schema,max_tokens=8000):
        calls.append(schema.__name__)
        if schema==tester.Informe:return schema(resumen="Fixture CLI comprobado",problemas=[])
        ctx=json.loads(prompt)
        if schema==cv.Accion:
            i=len(ops);last=ctx["ultimo_resultado"] or {};ops.append(i)
            if i==0:return schema(accion="leer_fuente",repo=cs[1]["repo"],archivo="pricing.go")
            if i==1:return schema(accion="copiar",archivo="pricing.go",referencia=last["referencia"],motivo="Reutilizar la funcion del donante")
            if i==2:return schema(accion="leer",archivo="main.go")
            if i==3:return schema(accion="editar",archivo="main.go",referencia=last["referencia"],buscar="fmt.Println(n * 0)",reemplazar="fmt.Println(quote(n))",motivo="Conectar cotizador al argumento")
            if i==4:return schema(accion="finalizar",motivo="Modulo Go integrado")
            raise AssertionError(("unexpected operation",i,last))
        if schema==v2.Revision:return schema(decision="aprobar",evidencia="Revision controlada de codigo")
        if schema==e2e.Cobertura:return schema(suficiente=True,escenarios_cubiertos=[ctx["id"]],motivo="Cobertura del argumento y salida exacta del fixture")
        raise AssertionError(schema)
    def scanners(stack):
        stack.enter_context(patch.object(preflight,"archivo",new=AsyncMock(return_value=seg)))
        stack.enter_context(patch.object(preflight,"revisar",new=AsyncMock(return_value=seg)))
        stack.enter_context(patch.object(preflight,"antivirus",new=AsyncMock(return_value={"estado":"ok","detalle":"scanner fixture"})))
        stack.enter_context(patch.object(d,"auditar_imagenes",new=AsyncMock()))
        stack.enter_context(patch.object(fuentes_docker,"inventario",new=AsyncMock(return_value=({"estado":"ok","detalle":"fixture"},[]))))
        stack.enter_context(patch.object(fuentes_docker,"osv_purls",new=AsyncMock(return_value=set())))
    try:
        with ExitStack() as stack:
            scanners(stack)
            stack.enter_context(patch.object(ia,"estructurado",side_effect=model))
            await o.construir(pid,cs[0]["repo"],"http://127.0.0.1:8000")
        p=store.get_project(pid)
        assert p["status"]=="listo",(p.get("error"),calls,p.get("validacion"),p.get("aceptacion"))
        assert p["resultado_funcional"]=="verificado" and len(ops)==5
        assert p["seleccion"]==[c["repo"] for c in cs]
        assert all(e2e.resultado_completo(h,r) for h,r in zip(p["plan_integracion"]["historias"],p["aceptacion"]))
        assert not p["vista_previa"] and not p["runtime_version"] and "GeneracionCompacta" not in calls
        raw=workspace.entrega(pid).read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert digest==p["entrega_sha256"]
        clean=tmp/"clean";preflight.extraer(raw,clean)
        assert (clean/"pricing.go").read_text(encoding="utf8")==DONOR
        assert (clean/"assets/sample.data").read_bytes()==sources[0][1]["assets/sample.data"]
        provenance=json.loads((clean/"openmeld-docs/trasplante/PROVENANCE.json").read_text(encoding="utf8"))
        assert provenance["historias"][0]["atribuciones"][0]["sha256_texto"]==hashlib.sha256(DONOR.encode()).hexdigest()
        print("PASS native V2 Go CLI: pinned donor, 5 agent actions, 2 exact outputs, no HTTP, binary asset preserved, ZIP",flush=True)
        contract=json.loads((clean/"openmeld-runtime/contrato.json").read_text(encoding="utf8"))
        portable=json.loads((clean/"openmeld-runtime/compose.yaml").read_text(encoding="utf8"))
        fresh=await asyncio.to_thread(d.planificar,contract)
        assert set(portable["services"])=={"cli"} and portable["services"]["cli"]["image"]==fresh["imagenes"]["cli"]["digest"]
        # Rebuild from extracted source with no access to original agent state or AI.
        import shutil
        src=tmp/"independent-source";src.mkdir()
        for name in ("main.go","pricing.go","LICENSE"):shutil.copyfile(clean/name,src/name)
        shutil.copytree(clean/"config",src/"config");shutil.copytree(clean/"assets",src/"assets")
        with ExitStack() as stack:
            scanners(stack)
            stack.enter_context(patch.object(ia,"estructurado",side_effect=AssertionError("No AI in independent rebuild")))
            checks,hf,url,ev=await d.validar(independent,version,fresh,src,"Cotizador CLI",tmp/"capture.png",historias=hs)
            assert url is None and all(r["estado"]=="ok" for r in checks),checks
            assert [ev["comandos"][h["id"]]["salida"] for h in hs]==["250","375"]
            wrong=copy.deepcopy(hs[0]);wrong["comprobacion"]["texto"]="251"
            bad=await d.verificar_comandos(independent,version,hf,[wrong])
            assert bad["comandos"][wrong["id"]]["ok"] is False
            assert bad["comandos"][wrong["id"]]["salida"]=="250"
        target=Path(".openmeld/qa-neutral-go")/runid;target.mkdir(parents=True,exist_ok=False)
        (target/"delivery.zip").write_bytes(raw)
        report={"scope":"controlled_fixture_real_go_docker_zip","run":runid,"model":"controlled","scanners":"controlled",
            "no_paid_ai":True,"public_pilot":False,"runtime":"Go CLI","agent_operations":len(ops),"criteria":p["aceptacion"],
            "image":fresh["imagenes"]["cli"],"independent_rebuild":True,"independent_controls":checks,
            "negative_mismatch_rejected":True,"zip":str(target/"delivery.zip"),"zip_sha256":digest,"bytes":len(raw)}
        out=Path("qa/reports")/("neutral-go-"+runid+".json")
        out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2),encoding="utf8")
        print("PASS independent Go ZIP build and exact CLI checks, mismatch rejected",flush=True)
        print(json.dumps(report),flush=True)
    finally:
        for name in (independent,pid):await asyncio.to_thread(d.detener,name,True)


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="openmeld-neutral-go-") as td:
        root=Path(td)
        os.environ.update(OPENFORGE_DATA=str(root/"db.json"),OPENFORGE_LOCAL="1",OPENFORGE_MOCK="1",
            OPENFORGE_SESIONES=str(root/"sessions"),SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
        asyncio.run(run(root))
