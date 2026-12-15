"""Real Docker bind-mount regression; no downloaded packages or third-party execution."""
import asyncio
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import dependencias_integracion as dep
from app.validacion import sandbox

async def main():
    assert sandbox.modo() == "docker"
    with tempfile.TemporaryDirectory(prefix="openmeld-vite-links-") as tmp:
        root = Path(tmp)
        (root / "package.json").write_text('{"scripts":{"build":"vite build"}}')
        (root / "package-lock.json").write_text('{"lockfileVersion":3,"packages":{"":{}}}')
        result = await sandbox.ejecutar(
            ["sh", "-c", "mkdir -p node_modules/.bin node_modules/probe; printf benign > node_modules/probe/cli; ln -s ../probe/cli node_modules/.bin/nanoid"],
            root)
        assert result["codigo"] == 0, result
        assert dep.validar_herramientas_vite(root)
        (root / "app.js").write_text("import 'lightningcss';")
        try:
            dep.validar_herramientas_vite(root)
        except ValueError as exc:
            assert "MPL" in str(exc)
        else:
            raise AssertionError("Application MPL import was not rejected")
        (root / "app.js").unlink()
        result = await sandbox.ejecutar(["sh", "-c", "ln -s node_modules/probe/cli application-link.js"], root)
        assert result["codigo"] == 0, result
        try:
            dep.validar_herramientas_vite(root)
        except ValueError as exc:
            assert "Enlace" in str(exc)
        else:
            raise AssertionError("Application source symlink was not rejected")
    print("PASS Docker-generated npm links pruned; source links and MPL imports rejected")

if __name__ == "__main__":
    asyncio.run(main())
