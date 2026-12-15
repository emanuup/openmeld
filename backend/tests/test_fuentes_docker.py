"""Read-only generic source audit with real Trivy; no code or package installation."""
import asyncio,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.validacion import fuentes_docker as f,preflight
async def run():
    with tempfile.TemporaryDirectory(prefix="openmeld-source-test-") as tmp:
        cwd=Path(tmp);repo=cwd/"source";repo.mkdir()
        (repo/"app.py").write_text("print('benign fixture')",encoding="utf-8")
        (repo/"LICENSE").write_text("MIT fixture",encoding="utf-8")
        assert f.manifiesto(repo)["estado"]=="ok"
        assert "Python" in preflight.stack(repo)
        report,pkgs=await f.inventario(repo,cwd)
        assert report["estado"]=="ok" and pkgs==[],(report,pkgs)
        print("Real Trivy: source without declared external dependencies",flush=True)
        (repo/"requirements.txt").write_text("requests==2.32.5\n",encoding="utf-8")
        report,pkgs=await f.inventario(repo,cwd)
        assert any(p.startswith("pkg:pypi/requests@2.32.5") for p in pkgs),(report,pkgs)
        ids=await f.osv_purls(pkgs)
        print("Real Trivy Python inventory + OSV query completed:",report["estado"],len(pkgs),"MAL:",len(ids),flush=True)
        (repo/".semgrepignore").write_text("*",encoding="utf-8")
        assert f.manifiesto(repo)["estado"]=="pendiente"
asyncio.run(run())
