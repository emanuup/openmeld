"""Read-only status and bounded login-start diagnosis; never print credentials or URLs."""
import os,sys,tempfile,subprocess,socket
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_LOCAL"]="1"
from app.ia import sesiones
from app.ia.proveedores.codex_local import CodexLocal
p=CodexLocal()
exe=p.binario()
if not exe: raise SystemExit("Native executable missing")
def status(env):
    try:
        r=subprocess.run([exe,"login","status"],env=env,capture_output=True,timeout=8)
        return r.returncode
    except subprocess.TimeoutExpired: return "timeout"
print("Regular CLI status exit:",status(os.environ.copy()))
for port in (1455,1457):
    with socket.socket() as s:
        try: s.bind(("127.0.0.1",port)); print("Callback port",port,"available")
        except OSError as e: print("Callback port",port,"unavailable",e.winerror if hasattr(e,"winerror") else e.errno)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d,patch.object(sesiones,"RAIZ",Path(d)):
    sid="diagnostico_local_12345678"
    env=p.entorno(sid)
    print("Isolated CLI status exit:",status(env))
    # Device flow is probed only until its official instructions or an error.
    proc=subprocess.Popen([exe,"-c",'cli_auth_credentials_store="file"',"login","--device-auth"],env=env,cwd=sesiones.home(sid,p.ID),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        out,err=proc.communicate(timeout=7)
        msg=(out+err).decode("utf-8","replace").lower()
        print("Diagnostic categories:", [k for k in ("no such file","cannot find","failed to create","failed to read","failed to load","permission denied","access is denied","os error 2","os error 3","os error 5","unknown field","invalid type","home directory","codex_home","config.toml","not a directory","does not exist","failed to initialize","directory not found") if k in msg])
        print("Device login exit:",proc.returncode,"network error:",any(x in msg for x in ("error sending request","connection","certificate")),"disabled:",any(x in msg for x in ("disabled","enable device","not enabled")),"config error:",any(x in msg for x in ("config","directory","path")),"403:","403" in msg,"404:","404" in msg)
    except subprocess.TimeoutExpired:
        proc.kill(); proc.communicate()
        print("Device login remained active (stopped diagnostic only)")
