"""Inspect only public CLI output shape; never print account identifiers or raw output."""
import os, sys, tempfile, subprocess, json, re
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_LOCAL"]="1"
from app.ia import sesiones
from app.ia.proveedores.antigravity_local import AntigravityLocal
EMAIL=re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
def shape(x, depth=0):
    if depth>4: return type(x).__name__
    if isinstance(x,dict): return {k:shape(v,depth+1) for k,v in x.items() if re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]{0,60}",k)}
    if isinstance(x,list): return [shape(v,depth+1) for v in x[:2]]
    if isinstance(x,str): return "str(email present)" if EMAIL.search(x) else "str"
    return type(x).__name__
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, patch.object(sesiones,"RAIZ",Path(d)):
    p=AntigravityLocal(); sid="diagnostico_local_12345678"
    r=subprocess.run([p.binario(),"usage","--json"],env=p.entorno(sid),cwd=p._workspace(sid),stdin=subprocess.DEVNULL,capture_output=True,timeout=15)
    print("exit:",r.returncode)
    try:
        data=json.loads(r.stdout)
        print("shape:",json.dumps(shape(data)))
        resp=data.get("response")
        if isinstance(resp,str):
            print("response email present:",bool(EMAIL.search(resp)))
            print("response heading labels:", [line.split(":",1)[0].strip() for line in resp.splitlines() if re.fullmatch(r"[A-Za-z ]{2,32}",line.split(":",1)[0].strip()) and ":" in line][:15])
    except ValueError:
        print("No JSON")
