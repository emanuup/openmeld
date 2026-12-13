"""Versioned delivery and runtime artifact tamper gate, without model inference."""
import os,sys,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as d:
    os.environ.update(OPENFORGE_DATA=str(Path(d)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import workspace,entrega_local,runtime_local
    workspace.inicializar()
    p=Path(d)/"source";p.mkdir();(p/"src").mkdir()
    (p/"src"/"main.js").write_text("const example=1")
    (p/".env").write_text("FIXTURE_ONLY=yes")
    (p/".env.example").write_text("EXAMPLE=")
    (p/"private.pem").write_text("fixture")
    (p/"openmeld-docs").mkdir()
    (p/"openmeld-docs"/"AGENTS.md").write_text("# Context")
    contrato={"perfil":"registro-local-v1","colecciones":{"precio":{"campos":{"valor":"numero"},"inicial":{"valor":10}}}}
    (p/"openmeld-data.json").write_text(json.dumps(contrato))
    pid="portable-fixture";version="a"*16
    runtime={"imagen":"sha256:"+"a"*64,"contrato":contrato}
    snapshot=entrega_local.crear(pid,version,p,"Fixture",runtime)
    assert (snapshot/"AGENTS.md").is_file()
    assert (snapshot/"openmeld-docs"/"runtime"/"gateway.cjs").read_bytes()==runtime_local._GATEWAY.read_bytes()
    assert json.loads((snapshot/"openmeld-docs"/"openmeld-project.json").read_text())["perfil"]=="registro-local-v1"
    assert not (snapshot/".env").exists() and not (snapshot/"private.pem").exists() and (snapshot/".env.example").is_file()
    (snapshot/"my-edit.txt").write_text("Keep this")
    try:entrega_local.crear(pid,version,p,"Again",runtime)
    except ValueError:pass
    else:raise AssertionError("overwrote delivery")
    assert (snapshot/"my-edit.txt").is_file()
    for bad in ("../escape","a"*17):
        try:entrega_local.ruta(pid,bad)
        except ValueError:pass
        else:raise AssertionError("unsafe path")
    dist=Path(d)/"dist";dist.mkdir();(dist/"index.html").write_text("<html>Fixture</html>")
    root=runtime_local.preparar(pid,version,dist,contrato)
    digest=runtime_local.huella(pid,version)
    (root/"public"/"index.html").write_text("altered")
    try:runtime_local._arrancar(pid,version,runtime["imagen"],huella_esperada=digest)
    except ValueError as exc:assert "cambiaron" in str(exc)
    else:raise AssertionError("altered artifact admitted")
    print("Portable source, gateway/manifest, no known secret files, preserve user edits and reject modified runtime artifacts OK")
