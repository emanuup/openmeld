"""Only bounded rule/identity evidence from the existing benign Docker fixture."""
import sys,runpy,json,hashlib,re
from pathlib import Path
sys.path.insert(0,str(Path("backend").resolve()))
from app.validacion import cadena_suministro as c
original=c.guarddog
async def analizar(repo,cwd):
    parser=c.interpretar_guarddog
    def evidencia(code,out):
        try:
            v=json.loads(out)
            lock=json.loads((repo.parent/"package-lock.json").read_text(encoding="utf-8"))
            packages=lock.get("packages",{})
            encontrados=set()
            def visitar(obj,rule):
                if isinstance(obj,dict):
                    for k,x in obj.items():
                        if k in ("path","filename","file","location") and isinstance(x,str):
                            s=x.replace("\\","/")
                            # Match only locked package paths; never log matched code.
                            s=s.removeprefix("/scan/").removeprefix("./")
                            if not s.startswith("node_modules/"):s="node_modules/"+s
                            options=[p for p in packages if p and (s==p or s.startswith(p+"/"))]
                            if options:
                                p=max(options,key=len);entry=packages[p]
                                n=entry.get("name") or p.rsplit("node_modules/",1)[-1]
                                version=entry.get("version","")
                                if re.fullmatch(r"(?:@[a-z0-9._-]+/)?[a-z0-9._-]+",n) and re.fullmatch(r"[0-9A-Za-z.+-]+",version):
                                    encontrados.add((n,version,str(entry.get("integrity","")),rule))
                        elif isinstance(x,(dict,list)):visitar(x,rule)
                elif isinstance(obj,list):
                    for x in obj:visitar(x,rule)
            for rule,rows in v.get("results",{}).items():
                if rows and re.fullmatch(r"[a-z0-9_-]{1,100}",rule):visitar(rows,rule)
            print("GUARDDOG_EVIDENCE", "issues",v.get("issues"),"errors",len(v.get("errors",{})),"classification",v.get("risk_score",{}).get("label"),"attributed",len(encontrados),flush=True)
            for n,ver,integrity,rule in sorted(encontrados)[:50]:
                print("LOCKED_PACKAGE",n,ver,"integrity-sha256",hashlib.sha256(integrity.encode()).hexdigest(),rule,flush=True)
        except Exception as e:print("DIAGNOSTIC_SCHEMA",type(e).__name__,flush=True)
        return parser(code,out)
    c.interpretar_guarddog=evidencia
    try:return await original(repo,cwd)
    finally:c.interpretar_guarddog=parser
c.guarddog=analizar
runpy.run_path("backend/tests/test_construccion_entrega_docker.py",run_name="__main__")
