"""Read-only diagnostic of the existing Semgrep gate; never execute source."""
import asyncio,sys,tempfile,json,shutil,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
from app.validacion import preflight,sandbox
from app.herramientas import github
async def main():
    archive=await github.descargar("Nirmalkoswatta/Todo-app","2bb5644ef115c655ea27ed8183f2af6147cc462a")
    with tempfile.TemporaryDirectory(prefix="openmeld-semgrep-qa-") as d:
        root=Path(d);repo=root/"source"
        preflight.extraer(archive,repo)
        exe=shutil.which("semgrep")
        pr=await asyncio.create_subprocess_exec(exe,"scan","--config","p/security-audit","--metrics","off","--disable-nosem","--no-git-ignore","--json","--quiet",str(repo),cwd=root,env=sandbox._entorno(),stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
        out,err=await asyncio.wait_for(pr.communicate(),120)
        print("return",pr.returncode,"stdout bytes",len(out),"stderr bytes",len(err))
        try:
            doc=json.loads(out)
            print("scanned",len(doc.get("paths",{}).get("scanned",[])),"findings",len(doc.get("results",[])))
            # Do not print matched source or raw scanner output.
            for x in doc.get("errors",[])[:10]:
                print("error",json.dumps({k:x.get(k) for k in ("code","type","level")},ensure_ascii=True))
                msg=str(x.get("message","")).lower()
                print("category",[s for s in ("parse","syntax","timeout","permission","invalid","rule","encoding","registry","certificate","path","partial") if s in msg])
        except ValueError:print("not-json")
        t=err.decode("utf-8","replace").lower()
        print("stderr categories",[s for s in ("ssl","certificate","connection","timed out","registry","permission","unsupported","filenotfound","no such file","unicode","traceback","invalid","failed") if s in t])
asyncio.run(main())
