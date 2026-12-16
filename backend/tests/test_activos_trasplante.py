"""Real security, immutable donor bytes, Docker and ZIP QA. Synthetic selected
repositories; no provider calls, no autonomous GUI or public repository claim.
"""
import asyncio
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import struct
import sys
import tempfile
import wave
import zlib
from zipfile import ZipFile, ZIP_DEFLATED

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_neutralidad_go_docker import LICENSE
from test_ensamblaje_v4 import archive

def chunk(kind,data):
    return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)

PNG=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",2,2,8,2,0,0,0))+chunk(b"IDAT",zlib.compress((b"\x00"+b"\xff\x00\x00"*2)*2))+chunk(b"IEND",b"")
buf=io.BytesIO()
with wave.open(buf,"wb") as f:
    f.setnchannels(1);f.setsampwidth(2);f.setframerate(8000);f.writeframes(b"\x00\x00"*800)
WAV=buf.getvalue()
GLB_JSON=b'{"asset":{"version":"2.0"},"scene":0,"scenes":[{}]}'
GLB_JSON+=b" "*(-len(GLB_JSON)%4)
GLB=struct.pack("<4sIII4s",b"glTF",2,20+len(GLB_JSON),len(GLB_JSON),b"JSON")+GLB_JSON
SOURCE='''from pathlib import Path
import json, struct, wave, zlib
p=Path("assets/tile.png").read_bytes()
w,h=struct.unpack_from(">II",p,16)
pos=8
chunks=[]
while pos<len(p):
    n,kind=struct.unpack_from(">I4s",p,pos)
    if kind==b"IDAT":chunks.append(p[pos+8:pos+8+n])
    pos+=12+n
pixels=zlib.decompress(b"".join(chunks))
assert pixels==(bytes([0])+bytes([255,0,0])*2)*2
with wave.open("assets/tone.wav","rb") as f:
    frames=f.getnframes()
    rate=f.getframerate()
    assert len(f.readframes(frames))==frames*2
g=Path("assets/scene.glb").read_bytes()
length=struct.unpack_from("<I",g,12)[0]
scene=json.loads(g[20:20+length])
assert scene["asset"]["version"]=="2.0"
print(f"{w}x{h};{rate};{frames};{scene['asset']['version']}")
'''
EXPECTED="2x2;8000;800;2.0"

def reject(fn):
    try:fn()
    except (ValueError,OSError):return
    raise AssertionError("invalid asset accepted")

async def reject_async(fn):
    try:await fn()
    except (ValueError,OSError):return
    raise AssertionError("invalid asset materialized")

async def run(root):
    from app import workspace,trasplante as tr,trasplante_activos as a,runtime_docker as d,ensamblaje
    from app.orquestacion_v2 import construir_historias
    from app.validacion import preflight
    from app.runtime_multiservicio import _docker
    workspace.inicializar()
    blobs=[archive({"main.py":SOURCE,"LICENSE":LICENSE}),archive({"assets/tile.png":PNG,"assets/tone.wav":WAV,"assets/scene.glb":GLB,"LICENSE":LICENSE})]
    repos={};raices={};fuentes=[]
    for i,repo in enumerate(("fixture/base","fixture/donor")):
        path=root/str(i);preflight.extraer(blobs[i],path);raices[repo]=path
        c={"repo":repo,"commit":str(i+1)*40,"sha256":hashlib.sha256(blobs[i]).hexdigest(),"licencia":"MIT",
           "estrategia":"base" if i==0 else "fuente","seguridad":{"estado":"sin_hallazgos"},
           "evidencia":{"editables":["main.py"] if i==0 else []}}
        repos[repo]=c;fuentes.append((c,blobs[i]))
    src,donor=raices.values()
    criterio="Leer imagen, audio y escena reutilizados"
    infra={"modo":"comando","servicios":[{"nombre":"cli","imagen":"python:3.12-alpine","comando":["python","main.py"]}],"entrada":"cli"}
    c={"requisito":criterio,"repos":list(repos),"enfoque":"Copiar tres activos exactos y leerlos","archivos":[],"nuevos":[],
       "delta_propio":"Integrar activos en rutas nuevas","evidencias_reuso":[{"repo":"fixture/base","commit":repos["fixture/base"]["commit"],"ruta":"main.py","id":"P1"}],
       "comprobacion":{"tipo":"comando","texto":EXPECTED,"argumentos":[]},"activos":[{"repo":"fixture/donor","ruta":"assets/"+n,"destino":"assets/"+n} for n in ("tile.png","tone.wav","scene.glb")]}
    assert {x["formato"] for x in a.catalogo(donor)}=={"png","wav","glb"}
    c["trasplante"]=tr.contrato_criterio(c,repos,raices,"fixture/base")
    h=construir_historias([criterio],[c],list(repos.values()),{"ejecutores":"fixture"},infraestructura=infra)[0]
    plan={"version":secrets.token_hex(8),"componentes":list(repos.values()),"historias":[h],"criterios":[criterio],"bloqueos":[],"aprobado":True,
          "trasplante_version":tr.VERSION,"trasplante_revision":tr.REVISION}
    plan["trasplante_hash"]=tr.sello(plan);plan["trasplante_aprobado"]=plan["trasplante_hash"]
    for r in ("../evil.png","openmeld-docs/a.png",".env.png","tests/a.png","C:/a.png"):
        reject(lambda r=r:a._ruta(r))
    (donor/"bad.png").write_bytes(b"MZ"+PNG)
    reject(lambda:a.inspeccionar(donor,"bad.png"));(donor/"bad.png").unlink()
    (donor/"assets"/"LICENSE").write_text("different",encoding="utf8")
    reject(lambda:a.contratos(c,repos,raices,"fixture/base"));(donor/"assets"/"LICENSE").unlink()
    (src/"Assets").mkdir()
    reject(lambda:a.contratos(c,repos,raices,"fixture/base"));(src/"Assets").rmdir()
    bad=copy.deepcopy(plan);bad["historias"][0]["trasplante"]["activos"][0]["sha256"]="0"*64
    await reject_async(lambda:a.materializar(src,bad,fuentes))
    assert not (src/"assets").exists()
    await reject_async(lambda:a.materializar(src,plan,fuentes[:1]))
    bad=copy.deepcopy(plan);bad["trasplante_version"]=None
    await reject_async(lambda:a.materializar(src,bad,fuentes))
    assert not (src/"assets").exists()
    # Exact license classification is independent of the selected SPDX label.
    notices=a._avisos(donor,"assets/tile.png")
    await reject_async(lambda:a._confirmar_licencia(donor,notices,"Apache-2.0",root/"wrong-license"))
    cambios=await a.materializar(src,plan,fuentes)
    assert len(cambios)==3 and a.verificar(src,plan)=={"fixture/donor"}
    assert (src/"assets/tile.png").read_bytes()==PNG and (src/"assets/tone.wav").read_bytes()==WAV and (src/"assets/scene.glb").read_bytes()==GLB
    (src/"assets/tile.png").write_bytes(PNG+b"bad")
    reject(lambda:a.verificar(src,plan));(src/"assets/tile.png").write_bytes(PNG)
    await reject_async(lambda:a.materializar(src,plan,fuentes))
    # Preserve the original notice in the existing attribution mechanism.
    ensamblaje.atribuir_fuentes(src/"openmeld-docs",fuentes[1:])
    notice=src/"openmeld-docs/fuentes-consultadas/1/LICENSE"
    assert hashlib.sha256(notice.read_bytes()).hexdigest()==notices["LICENSE"]
    print("PASS sealed assets, real scanners and license, donor SHA, unchanged bytes, rejected tampering and collisions",flush=True)
    rt=await asyncio.to_thread(d.planificar,infra)
    pid="qa-donor-assets-"+secrets.token_hex(8);version=secrets.token_hex(8);portable=pid+"-zip";folder=None
    try:
        checks,stamp,url,ev=await d.validar(pid,version,rt,src,"Donor asset QA",root/"preview.png",historias=[h])
        assert stamp and url is None and all(x["estado"]=="ok" for x in checks),(checks,ev)
        assert ev["comandos"][h["id"]]["ok"],ev
        print("PASS real offline Docker decodes fixture PNG pixels, reads PCM WAV and parses GLB scene",flush=True)
        export=root/"export";export.mkdir();d.exportar(export,rt,pid,version)
        target=Path(".openmeld/qa-donor-assets")/pid;target.mkdir(parents=True,exist_ok=False);zp=target/"delivery.zip"
        with ZipFile(zp,"w",ZIP_DEFLATED) as z:
            for p in export.rglob("*"):
                if p.is_file():z.write(p,p.relative_to(export).as_posix())
        clean=root/"clean"
        with ZipFile(zp) as z:z.extractall(clean)
        folder=clean/"openmeld-runtime"
        response=_docker("compose","-p",portable,"--project-directory",str(folder),"-f",str(folder/"compose.yaml"),
                         "run","--rm","-T","--pull","never","cli","python","main.py",timeout=100,capturar=True)
        assert response=={"codigo":0,"salida":EXPECTED,"truncado":False},response
        report={"scope":"real_local_selected_fixture_assets","no_paid_ai":True,"security_scanners":"real","source_archives":"synthetic fixtures",
                "assets":h["trasplante"]["activos"],"checks":checks,"command":ev["comandos"][h["id"]],
                "negative_cases":True,"independent_zip_rebuild":True,"zip":zp.as_posix(),"zip_sha256":hashlib.sha256(zp.read_bytes()).hexdigest()}
        path=Path("qa/reports")/(pid+".json");path.write_text(json.dumps(report,indent=2),encoding="utf8")
        print("PASS independent ZIP asset execution",path,flush=True)
    finally:
        if folder:
            try:_docker("compose","-p",portable,"--project-directory",str(folder),"-f",str(folder/"compose.yaml"),"down","--volumes",timeout=65)
            except RuntimeError as exc:print("portable cleanup:",exc,flush=True)
        await asyncio.to_thread(d.detener,pid,True)

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="openmeld-assets-qa-") as td:
        root=Path(td)
        os.environ.update(OPENFORGE_DATA=str(root/"db.json"),OPENFORGE_LOCAL="1",OPENFORGE_MOCK="1",
                          OPENFORGE_SESIONES=str(root/"sessions"),SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
        asyncio.run(run(root))
