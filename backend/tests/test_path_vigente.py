"""Regression: all CLI discovery follows current PATH, never cached paths or cwd."""
import os,sys,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.ia.proveedores import catalogo_cli as cat

with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    a=root/"first";b=root/"second";a.mkdir();b.mkdir()
    extension=".exe" if os.name=="nt" else ""
    for id,aliases in cat.BINARIOS.items():
        name=aliases[0]+extension
        for folder in (a,b):
            p=folder/name
            p.write_bytes(b"fixture")
            p.chmod(0o755)
    with patch.object(cat,"_rutas",side_effect=lambda id: ((p,"path") for p in cat.path_vigente().split(os.pathsep))),patch.object(cat,"path_vigente",return_value=str(a)) as path:
        for id in cat.CATALOGO_CLI:
            assert Path(cat.localizar(id)).parent==a, id
        before=cat.huella_binario("codex")
        path.return_value=str(b)+os.pathsep+str(a)
        for id in cat.CATALOGO_CLI:
            assert Path(cat.localizar(id)).parent==b,id
        assert before!=cat.huella_binario("codex")
        path.return_value=str(root)
        assert all(cat.localizar(id) is None for id in cat.CATALOGO_CLI)
        path.return_value=str(b)
        assert all(cat.localizar(id) is not None for id in cat.CATALOGO_CLI)
    if os.name=="nt":
        with patch.object(cat,"_path_registro",return_value=str(a)):
            assert cat.path_vigente()==str(a)
        with patch.object(cat,"_path_registro",side_effect=OSError("fixture")):
            assert cat.path_vigente()==""
        shim=root/"shim";shim.mkdir()
        (shim/"claude").write_text("unix shim")
        (shim/"claude.cmd").write_text("@echo off")
        with patch.object(cat,"_rutas",return_value=[(str(shim),"path")]):
            assert Path(cat.localizar("claude")).suffix==".cmd"
        with patch.object(cat,"_rutas",return_value=[(str(b),"ubicacion_oficial")]):
            assert cat.resolver("antigravity")[1]=="ubicacion_oficial"
print("All 13 CLI identities: live PATH order, replacement, removal, reinstallation, Windows shim and provenance OK")
