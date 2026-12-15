"""Independent acceptance of the *actual* Level 1 source/ZIP, without AI.

Does not approve any OpenMeld history or deliver an unfinished project. A
checkpoint probe is explicitly NOT a delivered ZIP validation. Rebuilds the
selected artifact in a new temp directory, with the original pinned image
and all normal package/security/license controls.
"""
import argparse, asyncio, hashlib, json, os, re, shutil, sys, tempfile, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument("--run-id",default="eddbd0808270beb4")
parser.add_argument("--checkpoint",action="store_true",help="Probe immutable reviewed source; never certify ZIP")
parser.add_argument("--delivery-report",default="level1-v3-borrador-real")
parser.add_argument("--report",default="level1-independent")
args=parser.parse_args()
assert re.fullmatch("[a-f0-9]{16}",args.run_id)
assert re.fullmatch("[A-Za-z0-9_-]{1,80}",args.report)
assert re.fullmatch("[A-Za-z0-9_-]{1,80}",args.delivery_report)
private=ROOT/".openmeld"/"qa-level1"/args.run_id
os.environ.update(OPENFORGE_LOCAL="1",OPENFORGE_DATA=str(private/"db.json"),
                  OPENFORGE_SESIONES=str(private/"sessions"),SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
sys.path.insert(0,str(ROOT/"backend"))
from app import workspace,trasplante
from app.validacion import preflight,motor,sandbox,preview_reiniciable,interacciones
from app import entrega_local
from playwright.async_api import async_playwright,expect

pid="qa-level1-"+args.run_id
p=json.loads((private/"db.json").read_text(encoding="utf-8"))["projects"][pid]
plan=p["plan_integracion"]
trasplante.verificar_plan(plan)
assert len(plan["componentes"])==1
base=plan["componentes"][0]
assert base["repo"]=="ahmed62001/react-todo-app" and base["licencia"]=="MIT"
image=plan["imagen_build"]
assert re.fullmatch(r"sha256:[a-f0-9]{64}",image)
archive=(workspace.REPOSITORIOS/pid/(base["commit"]+".zip")).read_bytes()
assert hashlib.sha256(archive).hexdigest()==base["sha256"]
report={"scope":"reviewed_checkpoint_probe" if args.checkpoint else "independent_delivery_rebuild",
        "source":base["repo"],"commit":base["commit"],"image":image,"criteria":[],
        "no_ai":True,"status":"running"}
out=ROOT/"qa/reports"/(args.report+".json")
def save():
    tmp=out.with_suffix(".tmp");tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8");tmp.replace(out)
def log(**row):
    print(json.dumps(row,ensure_ascii=True),flush=True);save()
def sha(b):return hashlib.sha256(b).hexdigest()

TITLE=re.compile(r"^T[i\u00ed]tulo$",re.I)
DESC=re.compile(r"^Descripci[o\u00f3]n$",re.I)
ADD=re.compile(r"^(Agregar|A[n\u00f1]adir|Crear)( tarea)?$",re.I)
EDIT=re.compile(r"^Editar( .+)?$",re.I)
SAVE=re.compile(r"^Guardar( .+)?$",re.I)
DELETE=re.compile(r"^(Eliminar|Borrar)( .+)?$",re.I)
ALL=re.compile(r"^Todas( las tareas)?$",re.I)
PENDING=re.compile(r"^(Pendientes|Activas)$",re.I)
DONE=re.compile(r"^Completadas$",re.I)
def row(page,title):
    return page.get_by_role("listitem").filter(has=page.get_by_text(title,exact=True))
async def add(page,title,desc=""):
    await page.get_by_role("textbox",name=TITLE).fill(title)
    await page.get_by_role("textbox",name=DESC).fill(desc)
    await page.get_by_role("button",name=ADD).click()
    await expect(row(page,title)).to_have_count(1)
async def completed(page,title,yes=True):
    cb=row(page,title).get_by_role("checkbox")
    if yes:await expect(cb).to_be_checked()
    else:await expect(cb).not_to_be_checked()
async def absence(page,title):
    await expect(row(page,title)).to_have_count(0)

async def create(page):
    for value in ("","   "):
        await page.get_by_role("textbox",name=TITLE).fill(value)
        await page.get_by_role("textbox",name=DESC).fill("No debe guardarse")
        await page.get_by_role("button",name=ADD).click()
        await expect(page.get_by_role("checkbox")).to_have_count(0)
        await expect(page.get_by_role("listitem").filter(has_text="No debe guardarse")).to_have_count(0)
    await add(page,"Comprar leche","Dos litros")
    await expect(row(page,"Comprar leche").get_by_text("Dos litros",exact=True)).to_be_visible()
    await add(page,"Leer")
    await expect(page.get_by_role("checkbox")).to_have_count(2)
async def edit(page):
    await add(page,"Antes");await add(page,"Control")
    await row(page,"Antes").get_by_role("button",name=EDIT).click()
    # During editing the title is an input value, so locate the editing field.
    inp=page.get_by_role("textbox",name=re.compile(r"^Editar( .+)?$",re.I))
    await inp.fill("Despues")
    await page.get_by_role("button",name=SAVE).click()
    await expect(row(page,"Despues")).to_be_visible();await absence(page,"Antes")
    await expect(row(page,"Control")).to_be_visible()
async def toggle(page):
    await add(page,"Estado");await add(page,"Control")
    await completed(page,"Estado",False)
    await row(page,"Estado").get_by_role("checkbox").check()
    await completed(page,"Estado");await completed(page,"Control",False)
    await row(page,"Estado").get_by_role("checkbox").uncheck()
    await completed(page,"Estado",False)
async def delete(page):
    await add(page,"Borrar QA");await add(page,"Conservar QA")
    await row(page,"Borrar QA").get_by_role("button",name=DELETE).click()
    await absence(page,"Borrar QA");await expect(row(page,"Conservar QA")).to_be_visible()
async def filters(page):
    await add(page,"Pendiente QA");await add(page,"Completada QA")
    await row(page,"Completada QA").get_by_role("checkbox").check()
    await page.get_by_role("button",name=PENDING).click()
    await expect(row(page,"Pendiente QA")).to_be_visible();await absence(page,"Completada QA")
    await page.get_by_role("button",name=DONE).click()
    await expect(row(page,"Completada QA")).to_be_visible();await absence(page,"Pendiente QA")
    await page.get_by_role("button",name=ALL).click()
    await expect(row(page,"Pendiente QA")).to_be_visible();await expect(row(page,"Completada QA")).to_be_visible()
async def persistence(page):
    await add(page,"Pendiente QA","Descripcion persistente")
    await add(page,"Completada QA")
    await row(page,"Completada QA").get_by_role("checkbox").check()
    async def estado():
        await expect(row(page,"Pendiente QA").get_by_text("Descripcion persistente",exact=True)).to_be_visible()
        await completed(page,"Pendiente QA",False);await completed(page,"Completada QA")
    await estado()
    await interacciones.ejecutar(page,interacciones.Paso(accion="recargar"));await estado()
    await interacciones.ejecutar(page,interacciones.Paso(accion="reiniciar"));await estado()
async def mobile(page):
    await page.set_viewport_size({"width":390,"height":844})
    await add(page,"Tarea movil","Descripcion movil")
    await expect(row(page,"Tarea movil").get_by_text("Descripcion movil",exact=True)).to_be_visible()
    await row(page,"Tarea movil").get_by_role("checkbox").check();await completed(page,"Tarea movil")
    await interacciones.ejecutar(page,interacciones.Paso(accion="sin_desbordamiento"))
async def spanish(page):
    # Independently inspect the application's principal visible strings,
    # dynamic row actions, filter controls and accessible names. Not a generic
    # language classifier or a guarantee about arbitrary browser locales.
    await expect(page.get_by_role("textbox",name=TITLE)).to_be_visible()
    await expect(page.get_by_role("textbox",name=DESC)).to_be_visible()
    for pat in (ADD,ALL,PENDING,DONE):await expect(page.get_by_role("button",name=pat)).to_be_visible()
    await add(page,"Idioma QA")
    await expect(row(page,"Idioma QA").get_by_role("button",name=EDIT)).to_be_visible()
    await expect(row(page,"Idioma QA").get_by_role("button",name=DELETE)).to_be_visible()
    # Explicit legacy English from the original repository, including labels,
    # status/priority/date, empty state, and search. The attribution name and
    # React/localStorage names are not treated as English UI prose.
    legacy=re.compile(r"(?i)\b(what needs to be done|high priority|medium priority|low priority|priority|due date|mark .+ complete|edit .+|save .+|cancel editing|delete .+|personal productivity|small steps|clear focus|better days|switch to .+ theme|search tasks|task filters|clear completed|no tasks match|no tasks here|add your first task|built with|active|completed|medium|high|low)\b")
    view=(await interacciones.observar(page))["vista"]
    report["spanish_observation"]=view[:10000]
    assert not legacy.search(view),"Remaining original English interface"
    await row(page,"Idioma QA").get_by_role("button",name=EDIT).click()
    await expect(page.get_by_role("button",name=SAVE)).to_be_visible()
    assert not legacy.search((await interacciones.observar(page))["vista"]),"Remaining English editing controls"

async def run():
    assert sandbox.modo()=="docker"
    with tempfile.TemporaryDirectory(prefix="openmeld-qa-independent-") as tmp:
        tmp=Path(tmp);repo=tmp/"source"
        if args.checkpoint:
            from app.orquestacion_v2 import ruta_checkpoint
            source=ruta_checkpoint(workspace.proyecto(pid),p["checkpoint"])
            inventory=trasplante.inventario(source)
            report["checkpoint"]=p["checkpoint"]["directorio"]
            report["source_sha256"]=trasplante.huella(inventory)
            shutil.copytree(source,repo)
            assert trasplante.inventario(repo)==inventory
            assert trasplante.inventario(source)==inventory
        else:
            assert p["status"]=="listo" and p["resultado_funcional"]=="verificado"
            meta=json.loads((ROOT/"qa/reports"/(args.delivery_report+".json")).read_text(encoding="utf-8"))
            data=(private/"level1-delivery.zip").read_bytes()
            assert meta["status"]=="delivery_pending_independent_QA" and sha(data)==meta["zip_sha256"]
            report["zip_sha256"]=sha(data)
            preflight.extraer(data,repo)
        with tempfile.TemporaryDirectory(prefix="qa-original-") as original:
            original=Path(original)/"source";preflight.extraer(archive,original)
            for filename in ("package.json","package-lock.json","LICENSE"):
                assert (repo/filename).read_bytes()==(original/filename).read_bytes()
        with sandbox.imagen_fijada(image):
            checks=await motor.validar(repo,"/qa/",tmp/"dist","http://127.0.0.1:1/qa/",
                inventario_destino=tmp/"notices",runtime_datos=True,herramientas_vite=True)
        report["build_controls"]=[{k:v for k,v in c.items() if k!="detalle"} for c in checks]
        log(step="build",controls=[(c["id"],c["estado"]) for c in checks])
        assert {"licencia","instalacion","npm_audit","licencias_dependencias","build","av_dist"}<={c["id"] for c in checks if c["estado"]=="ok"}
        assert not any(c["estado"]=="fallo" for c in checks)
        async with preview_reiniciable.servir(pid,tmp/"dist","http://127.0.0.1:1/qa/") as url:
            async with async_playwright() as pw:
                b=await pw.chromium.launch()
                try:
                    for name,test in (("H001",create),("H002",edit),("H003",toggle),("H004",delete),("H005",filters),("H006",persistence),("H007",mobile),("H008",spanish)):
                        ctx=await interacciones.contexto(b,url)
                        try:
                            page,errors=await interacciones.abrir(ctx,url)
                            await test(page)
                            assert not errors,"JavaScript error"
                            status="ok";detail=""
                        except Exception as e:
                            status="failed";detail=type(e).__name__
                            if isinstance(e,AssertionError):detail+=": "+interacciones.limpio(str(e))[:200]
                        finally:await ctx.close()
                        report["criteria"].append({"id":name,"state":status,"detail":detail})
                        log(step=name,state=status,detail=detail)
                finally:await b.close()
    report["status"]=("checkpoint_eight_criteria_passed_not_delivery" if args.checkpoint else "independent_zip_verified") if len(report["criteria"])==8 and all(x["state"]=="ok" for x in report["criteria"]) else "functional_failures"
    save()
    return 0 if report["status"] in ("checkpoint_eight_criteria_passed_not_delivery","independent_zip_verified") else 2
if __name__=="__main__":
    try:sys.exit(asyncio.run(run()))
    except Exception as e:
        report.update(status="blocked",reason=type(e).__name__,detail=interacciones.limpio(str(e))[:240])
        log(step="blocked",reason=report["reason"],detail=report["detail"])
        sys.exit(2)
