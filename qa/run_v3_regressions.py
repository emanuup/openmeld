"""Execute offline regression scripts individually and record actual return codes."""
import json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
cases=[
"test_canal_cli.py","test_investigador_v3.py","test_investigador_lotes.py",
"test_investigador_autonomo.py","test_investigacion_credenciales.py",
"test_modelos_disponibles.py","test_antigravity_local.py","test_acp_catalogo.py",
"test_catalogo_cache.py","test_catalogo_exactitud.py","test_diagnostico_error_cli.py",
"test_entrevista_natural.py","test_store_atomic_windows.py","test_informe_ejecucion.py",
"test_spari.py",
]
rows=[]
out=ROOT/"qa/reports/v3-regressions.json"
for name in cases:
    t=time.monotonic()
    cmd=[sys.executable,str(ROOT/"backend/tests"/name)]
    if name=="test_spari.py":cmd+=["--trasplante"]
    if not Path(cmd[1]).exists():
        rows.append({"script":name,"status":"missing"})
        continue
    try:
        p=subprocess.run(cmd,cwd=ROOT/"backend",capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=100)
        row={"script":name,"status":"pass" if p.returncode==0 else "fail","code":p.returncode,
             "seconds":round(time.monotonic()-t,2)}
        # No fixture tokens or native data written; just results.
        print(name,row["status"],row["seconds"],flush=True)
        if p.returncode:print((p.stderr or p.stdout)[-1800:],flush=True)
    except subprocess.TimeoutExpired:
        row={"script":name,"status":"timeout","seconds":round(time.monotonic()-t,2)}
        print(name,"timeout",flush=True)
    rows.append(row)
    out.write_text(json.dumps(rows,indent=2),encoding="utf-8")
print("SUMMARY",json.dumps(rows),flush=True)
sys.exit(0 if all(r["status"]=="pass" for r in rows) else 1)
