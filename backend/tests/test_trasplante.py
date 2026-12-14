"""Transplant safety, deterministic dependency hints and approval binding (fixtures only)."""
import asyncio, copy, hashlib, io, json, os, sys, tempfile, zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

def archive(files):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w") as z:
        for name,content in files.items():z.writestr("root/"+name,content)
    return b.getvalue()

def rejects(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("Expected rejection")

with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import trasplante as tr, store, orquestador
    from app.main import app
    from app.validacion import preflight
    base=Path(tmp)/"base"
    donor=Path(tmp)/"donor"
    base_zip=archive({"src/main.ts":"export const initial=0;","package.json":'{"dependencies":{"lodash":"4.17.21"}}'})
    donor_zip=archive({
        "src/feature.ts":"import {value} from './helper'; import ld from 'lodash'; import x from '@/unresolved'; import( './lazy' ); export function feature(){return value;}",
        "src/helper.ts":"import './more'; export const value=42;",
        "src/more.ts":"export const other=1;",
        "src/lazy.ts":"export const lazy=2;",
        "src/entry.ts":"import './feature';",
        "tests/feature.test.ts":"import '../src/feature';",
        "package.json":'{"dependencies":{"lodash":"3.10.1"}}',
        "backend/api.py":"from .model import Product\nfrom fastapi import FastAPI\napp=FastAPI()\n@app.get('/api/products')\ndef list_products():return []\n",
        "backend/model.py":"from sqlalchemy import Column\nclass Product(Base):pass",
        "backend/migrations/001.sql":"CREATE TABLE product(id INTEGER);",
        "pyproject.toml":'[project]\nname="demo"\ndependencies=["fastapi==0.115.0","sqlalchemy>=2.0"]\n',
        "backend/never.py":"raise RuntimeError('do not run donor code')",
    })
    preflight.extraer(base_zip,base);preflight.extraer(donor_zip,donor)
    trace=tr.analizar(donor,["src/feature.ts"],"feature")
    assert {a["ruta"] for a in trace["archivos"]}=={"src/feature.ts","src/helper.ts","src/more.ts","src/lazy.ts"}
    assert "src/entry.ts" in trace["puntos_integracion"]
    assert "tests/feature.test.ts" in trace["pruebas"]
    assert "npm:lodash" in trace["paquetes"]
    assert any(x["referencia"]=="alias_o_remoto" for x in trace["sin_resolver"])
    assert not any(x["referencia"]=="import_dinamico" for x in trace["sin_resolver"])
    assert "src/feature.ts" in trace["coincidencias"]
    cmp=tr.comparar(trace,tr.analizar(base,[]))
    assert next(x for x in cmp if x["paquete"]=="npm:lodash")["estado"]=="revisar_version"
    py=tr.analizar(donor,["backend/api.py"])
    assert {a["ruta"] for a in py["archivos"]}=={"backend/api.py","backend/model.py"}
    assert py["backend"]["rutas"][0]["ruta"]=="/api/products"
    assert py["backend"]["modelos"][0]["nombre"]=="Product"
    assert "backend/migrations/001.sql" in py["backend"]["migraciones"]
    assert py["manifiestos"]["python:fastapi"]==["==0.115.0"]
    assert "python:sqlalchemy" in py["paquetes"]
    for invalid in ("../outside.py","src/not-found.ts","/src/feature.ts",".env"):
        rejects(lambda:tr.analizar(donor,[invalid]))
    print("PASS static TS + Python: dependency closure hints, routes, models, migrations, tests, conflicts, unresolved alias; invalid seeds blocked")

    a,b="fixture/base","fixture/donor"
    comps={a:{"repo":a,"commit":"a"*40,"sha256":hashlib.sha256(base_zip).hexdigest(),"licencia":"MIT","estrategia":"base"},
           b:{"repo":b,"commit":"b"*40,"sha256":hashlib.sha256(donor_zip).hexdigest(),"licencia":"MIT","estrategia":"fuente"}}
    coverage={"requisito":"Feature","enfoque":"Adapt behavior","repos":[a,b],"archivos":["src/main.ts"],"nuevos":[],
              "delta_propio":"Adapt return","comprobacion":{"tipo":"texto_visible","texto":"42"},
              "evidencias_reuso":[{"id":"P1","repo":a,"commit":"a"*40,"ruta":"src/main.ts"},{"id":"P2","repo":b,"commit":"b"*40,"ruta":"src/feature.ts"}]}
    roots={a:base,b:donor}
    contract=tr.contrato_criterio(coverage,comps,roots,a)
    wrong=copy.deepcopy(coverage);wrong["evidencias_reuso"][1]["commit"]="f"*40
    rejects(lambda:tr.contrato_criterio(wrong,comps,roots,a))
    h={"id":"H001","criterio":"Feature","repos":[a,b],"archivos":["src/main.ts"],"nuevos":[],"trasplante":contract}
    before={"src/main.ts":"0"};after={"src/main.ts":"42"}
    ref={"repo":b,"commit":"b"*40,"ruta":"src/helper.ts","archivo_destino":"src/main.ts"}
    tr.verificar_atribucion(h,before,after,[ref])
    rejects(lambda:tr.verificar_atribucion(h,before,after,[]))
    rejects(lambda:tr.verificar_atribucion(h,before,after,[{**ref,"ruta":"backend/never.py"}]))
    rejects(lambda:tr.verificar_atribucion(h,before,after,[{**ref,"commit":"f"*40}]))
    assert tr.auditar({"a":"old"},{"a":"new"},["a"])==[{"archivo":"a","antes":"old","despues":"new"}]
    rejects(lambda:tr.auditar({"a":"old"},{"a":"old","b":"new"},["a"]))
    rejects(lambda:tr.auditar({"a":"old"},{},["a"]))
    plan={"version":"z"*16,"componentes":list(comps.values()),"criterios":["Feature"],"bloqueos":[],"historias":[h],
          "trasplante_version":tr.VERSION,"trasplante_revision":tr.REVISION,"aprobado":False}
    plan["trasplante_hash"]=tr.sello(plan)
    rejects(lambda:tr.verificar_plan(plan))
    approved=copy.deepcopy(plan);approved["aprobado"]=True;approved["trasplante_aprobado"]=approved["trasplante_hash"]
    tr.verificar_plan(approved)
    approved["historias"][0]["estado"]="revisada"
    tr.verificar_plan(approved)
    approved["historias"][0]["archivos"].append("src/invented.ts")
    rejects(lambda:tr.verificar_plan(approved))
    print("PASS contract: pinned commit, allowed donor closure, attribution, immutable approval and diff rejection")

    sid="sesion_fixture_transplant_01"
    pid="fixture-transplant-approval"
    async def set_plan():
        await store.put_project({"id":pid,"status":"orquestacion","trasplante":True,"conexion":{"sesion":sid},"plan_integracion":plan})
    asyncio.run(set_plan())
    with patch.object(orquestador,"construir",AsyncMock()) as build:
        with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as client:
            headers={"X-Sesion":sid}
            route=f"/api/projects/{pid}/confirm-plan"
            assert client.post(route,headers={"X-Sesion":"sesion_fixture_other_001"},json={"version":plan["version"]}).status_code==404
            assert client.post(route,headers=headers,json={"version":"y"*16}).status_code==409
            current=store.get_project(pid)["plan_integracion"]
            current["historias"][0]["archivos"].append("src/altered.ts")
            assert client.post(route,headers=headers,json={"version":plan["version"]}).status_code==409
            current["historias"][0]["archivos"].pop()
            r=client.post(route,headers=headers,json={"version":plan["version"]})
            assert r.status_code==200,r.text
            tr.verificar_plan(store.get_project(pid)["plan_integracion"])
            build.assert_awaited_once()
    print("PASS actual API: unauthorized, stale and modified plans rejected; exact plan approved")
