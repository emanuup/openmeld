"""Independent reconstruction of a real V4 pilot ZIP, never a checkpoint claim.

No inference, model/scanner mocks or edits to the delivered application.
Selectors are supplied by the QA auditor after observing the real UI.
"""
import argparse
import asyncio
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--run",required=True)
parser.add_argument("--inspect",action="store_true",help="Observe built UI only; never certify acceptance")
parser.add_argument("--retest-label",choices=("tester-v4","tester-v4-real-diagnosis"),default="",help="Keep earlier evidence in a separate report")
parser.add_argument("--checkpoint-audit",action="store_true",help="Audit reviewed candidate independently; never certify stage 8")
parser.add_argument("--title-selector",default="")
parser.add_argument("--add-button",default="")
parser.add_argument("--export-button",default="")
parser.add_argument("--csv-selector",default="")
args=parser.parse_args()
assert re.fullmatch(r"[a-f0-9]{16}",args.run)
if not args.inspect:assert all((args.title_selector,args.add_button,args.export_button,args.csv_selector))
private=ROOT/".openmeld/qa-v4-real"/args.run
pid="qa-v4-real-"+args.run
db=private/"db.json"
before_db=db.read_bytes()
p=json.loads(before_db)["projects"][pid]
plan=p["plan_integracion"]
os.environ.update(OPENFORGE_LOCAL="1",OPENFORGE_MOCK="0",OPENFORGE_DATA=str(db),OPENFORGE_SESIONES=str(private/"sessions"),SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
sys.path.insert(0,str(ROOT/"backend"))
from app import workspace,trasplante
from app.agentes import tester_e2e
from app.validacion import preflight,motor,sandbox,preview_reiniciable,interacciones
from playwright.async_api import async_playwright,expect
out=ROOT/"qa/reports"/("v4-independent-"+args.run+("-checkpoint" if args.checkpoint_audit else "")+("-inspect" if args.inspect else "")+("-"+args.retest_label if args.retest_label else "")+".json")
report={"scope":"reviewed_checkpoint_only" if args.checkpoint_audit else "independent_real_zip_rebuild","no_ai":True,"criteria":[],"status":"running"}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def save():
    tmp=out.with_suffix(".tmp");tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8");tmp.replace(out)
def log(step,**data):
    print(json.dumps({"step":step,**data},ensure_ascii=True),flush=True);save()

async def run():
    assert len(plan["componentes"])>=2 and plan.get("imagen_build")
    trasplante.verificar_plan(plan)
    if args.checkpoint_audit:
        assert all(h["estado"] in ("revisada","verificada") for h in plan["historias"])
        from app.orquestacion_v2 import ruta_checkpoint
        source_checkpoint=ruta_checkpoint(workspace.proyecto(pid),p["checkpoint"])
        preflight.arbol_seguro(source_checkpoint)
        original_inventory=trasplante.inventario(source_checkpoint)
        report["checkpoint"]=source_checkpoint.name
        report["checkpoint_inventory_sha256"]=sha(json.dumps(original_inventory,sort_keys=True,ensure_ascii=False).encode("utf-8"))
    else:
        assert p["status"]=="listo" and p["resultado_funcional"]=="verificado"
        assert len(p["aceptacion"])==len(plan["historias"])
        assert all(tester_e2e.resultado_completo(h,r) for h,r in zip(plan["historias"],p["aceptacion"]))
        raw=(private/"delivery.zip").read_bytes()
        assert sha(raw)==p["entrega_sha256"]
        report["zip_sha256"]=sha(raw)
    report["sources"]=[]
    report["attributions"]=[]
    with tempfile.TemporaryDirectory(prefix="om-v4-independent-") as tmp:
        root=Path(tmp);dest=root/"source"
        if args.checkpoint_audit:
            import shutil
            shutil.copytree(source_checkpoint,dest)
            assert trasplante.inventario(dest)==original_inventory
        else:preflight.extraer(raw,dest)
        originales={}
        for n,c in enumerate(plan["componentes"]):
            blob=(workspace.REPOSITORIOS/pid/(c["commit"]+".zip")).read_bytes()
            assert sha(blob)==c["sha256"]
            original=root/("original-"+str(n));preflight.extraer(blob,original)
            originales[c["repo"]]=(original,c)
            report["sources"].append({k:c[k] for k in ("repo","commit","sha256","licencia","estrategia")})
        base=plan["componentes"][0];base_root=originales[base["repo"]][0]
        for name in ("package.json","package-lock.json","LICENSE"):
            assert (dest/name).read_bytes()==(base_root/name).read_bytes()
        # Independent scope/provenance evidence, not merely citation presence.
        if args.checkpoint_audit:
            provenance={"historias":[{"atribuciones":(h.get("revision") or {}).get("fuentes",[])} for h in plan["historias"]]}
        else:
            provenance=json.loads((dest/"openmeld-docs/trasplante/PROVENANCE.json").read_text(encoding="utf-8"))
            ev=json.loads((dest/"openmeld-docs/trasplante/EVIDENCIA.json").read_text(encoding="utf-8"))
            assert provenance["contrato"]==ev["contrato"]==plan["trasplante_hash"] and ev["estado"]=="verificado"
            for rel,digest in ev["archivos_publicables_verificados"].items():
                assert sha((dest/rel).read_bytes())==digest
        donors={c["repo"] for c in plan["componentes"] if c["estrategia"]=="fuente"}
        assert donors
        seen=set()
        for h in provenance["historias"]:
            for a in h["atribuciones"]:
                source,c=originales[a["repo"]]
                assert a["commit"]==c["commit"]
                src=(source/a["ruta"]).read_text(encoding="utf-8")
                snippet=src[a["desde"]:a["hasta"]]
                assert snippet and 0<=a["desde"]<a["hasta"]<=len(src)
                if a.get("sha256_texto"):assert sha(snippet.encode("utf-8"))==a["sha256_texto"]
                target=dest/a["archivo_destino"]
                assert target.is_file()
                exact=snippet in target.read_text(encoding="utf-8")
                if a.get("modo")=="copia_exacta":assert exact
                report["attributions"].append({**a,"exact_text_in_destination":exact})
                seen.add(a["repo"])
        assert donors<=seen
        report["donor_proof"]="exact_text_verified" if all(any(a["repo"]==d and a["exact_text_in_destination"] for a in report["attributions"]) for d in donors) else "adaptation_requires_independent_semantic_review"
        # For the actual CSV donor, independently verify the transferred escape
        # routine. Normalize indentation and the two equivalent JS literal
        # spellings only; never erase whitespace inside arbitrary literals.
        function_pattern=r"(?m)^function escapeCsvValue\([^\n]*\)\s*\{[\s\S]*?^\}"
        def normalized_escape(t):
            match=re.search(function_pattern,t)
            if not match:return None
            return "\n".join(line.strip() for line in match.group().splitlines()).replace('"\\n"',"'\\n'").replace('"\\r"',"'\\r'")
        for a in report["attributions"]:
            if a["repo"]!="JomsCode21/JSON-to-CSV-lite" or a["ruta"]!="src/index.js":continue
            source,_=originales[a["repo"]]
            old=normalized_escape((source/a["ruta"]).read_text(encoding="utf-8"))
            new=normalized_escape((dest/a["archivo_destino"]).read_text(encoding="utf-8"))
            if old and old==new:
                a["escape_function_verified"]=True
                a["escape_function_normalized_sha256"]=sha(old.encode("utf-8"))
        if all(any(a["repo"]==d and (a["exact_text_in_destination"] or a.get("escape_function_verified")) for a in report["attributions"]) for d in donors):
            if report["donor_proof"]!="exact_text_verified":report["donor_proof"]="adapted_function_verified"
        # Static search is an absence indication, not full behavior proof.
        csv_mentions=[r for r,t in trasplante.indice(base_root)[0].items() if r.endswith((".js",".jsx",".ts",".tsx",".html")) and re.search(r"\b(csv|text/csv)\b",t,re.I)]
        report["base_csv_code_mentions"]=csv_mentions
        assert not csv_mentions,"Base already mentions CSV; requires independent baseline review"
        with sandbox.imagen_fijada(plan["imagen_build"]):
            checks=await motor.validar(dest,"/qa/",root/"dist","http://127.0.0.1:1/qa/",inventario_destino=root/"notices",runtime_datos=True,herramientas_vite=bool((plan.get("propuesta",{}).get("preparacion") or {}).get("perfil")=="vite-npm-verificado"))
        report["build_controls"]=[{k:r[k] for k in ("id","estado","herramienta")} for r in checks]
        log("build",controls=[(r["id"],r["estado"]) for r in checks])
        assert {"licencia","instalacion","npm_audit","licencias_dependencias","build","av_dist"}<={r["id"] for r in checks if r["estado"]=="ok"}
        assert not any(r["estado"]=="fallo" for r in checks)
        async with preview_reiniciable.servir(pid,root/"dist","http://127.0.0.1:1/qa/") as url:
            async with async_playwright() as pw:
                browser=await pw.chromium.launch()
                try:
                    ctx=await interacciones.contexto(browser,url)
                    try:
                        page,errors=await interacciones.abrir(ctx,url)
                        report["initial_observation"]=(await interacciones.observar(page))["vista"]
                        if args.inspect:
                            report["status"]="inspection_only";log("inspection");return 0
                        if args.retest_label in ("tester-v4","tester-v4-real-diagnosis"):
                            from app.agentes import tester_playwright as pw4, tester_e2e as e2e
                            from app import ia
                            native=await pw4.capturar(page)
                            refs=native["referencias"]
                            required={"Task title","Add task","Export CSV"}
                            assert required<={v["nombre"] for v in refs.values()}
                            report["tester_v4"]={"reference_count":len(refs),"controls":sorted(required),"reservations":[]}
                            for h in plan["historias"]:
                                base={"criterio":h["criterio"],"enfoque":h.get("enfoque",""),"prueba_del_plan":h.get("comprobacion"),"runtime_reiniciable":interacciones.puede_reiniciar(),"obligaciones":e2e.obligaciones(h["criterio"])}
                                prompt=pw4.compacto({**base,"vista_real":native["vista"],"exploracion":[],"revision_anterior":"","escenarios_previos":[]})
                                reserva=len((pw4.PLANNER+prompt+json.dumps(e2e.PlanPruebas.model_json_schema())).encode("utf8"))+1024+ia.tokens_respuesta(1800)
                                report["tester_v4"]["reservations"].append({"history":h["id"],"planner_reserve":reserva,"would_fit_nominal_remaining":not ia.supera_presupuesto(p["uso"],reserva)})
                            report["tester_v4"]["budget_guard_exhausted"]=p["uso"]["agotado"]
                        title=page.locator(args.title_selector)
                        add=page.get_by_role("button",name=args.add_button,exact=True)
                        export=page.get_by_role("button",name=args.export_button,exact=True)
                        # Synthetic, distinct values. No typed-value echo counts.
                        names=['QA, "comillas"','QA segunda tarea']
                        async def get_csv():
                            output=page.locator(args.csv_selector)
                            await expect(output).to_be_visible()
                            tag=await output.evaluate("(element)=>element.tagName.toLowerCase()")
                            return await output.input_value() if tag in ("textarea","input") else await output.inner_text()
                        for text in names:
                            await title.fill(text)
                            await add.click()
                            await expect(page.get_by_text(text,exact=True)).to_be_visible()
                        await title.fill("")
                        await add.click()
                        await export.click()
                        content=await get_csv()
                        rows=list(csv.reader(io.StringIO(content.lstrip("\ufeff"),newline=""),strict=True))
                        assert rows and rows[0]==["titulo"],rows[:1]
                        assert sorted(rows[1:])==sorted([[x] for x in names]),rows
                        assert '"QA, ""comillas"""' in content
                        assert not errors
                        if args.retest_label in ("tester-v4","tester-v4-real-diagnosis"):
                            # Preserve the independent CSV parser above. Additionally
                            # exercise the product's new deterministic CSV assertion.
                            current=await pw4.capturar(page)
                            output_refs=[v for v in current["referencias"].values() if v["rol"]=="textbox" and v["nombre"]!="Task title" and v["nombre"]!="Search tasks"]
                            output_loc=page.locator(args.csv_selector)
                            verified=[]
                            for spec in output_refs:
                                loc=interacciones.localizar(page,interacciones.Paso(accion="visible",**spec))
                                if await loc.and_(output_loc).count()==1:verified.append(spec)
                            assert len(verified)==1,verified
                            await interacciones.ejecutar(page,interacciones.Paso(accion="csv_filas",valor=json.dumps([["titulo"],*[[x] for x in names]]),**verified[0]))
                            report["tester_v4"]["deterministic_csv_passed"]=True
                            report["tester_v4"]["verified_csv_output_locator"]=verified[0]
                        report["criteria"]=[{"id":"H001","state":"ok","detail":"Dos tareas reales; intento vacio no produce fila CSV adicional."},{"id":"H002","state":"ok","detail":"Encabezado exacto, filas y escape CSV comprobados con parser independiente."}]
                        report["csv_rows"]=rows
                        log("browser",criteria=report["criteria"])
                    finally:await ctx.close()
                finally:await browser.close()
        # Full delivery certification additionally requires independent source
        # review (and baseline behavior evidence if absence is ambiguous).
        report["status"]="functional_zip_rebuild_passed_provenance_review_pending" if report["donor_proof"] not in ("exact_text_verified","adapted_function_verified") else "independent_zip_functional_and_provenance_passed"
        if args.checkpoint_audit:
            assert trasplante.inventario(source_checkpoint)==original_inventory
            report["status"]="checkpoint_functional_only_stage8_not_certified"
        return 0
async def main():
    try:return await run()
    except Exception as exc:
        report.update(status="blocked",reason=type(exc).__name__,detail=interacciones.limpio(str(exc))[:240])
        return 2
    finally:
        report["private_db_unchanged"]=db.read_bytes()==before_db
        if not args.checkpoint_audit:assert report["private_db_unchanged"]
        log("finished",status=report["status"])
if __name__=="__main__":sys.exit(asyncio.run(main()))
