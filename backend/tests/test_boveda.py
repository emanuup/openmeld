import os, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_LOCAL"]="1"
from app.ia import claves, boveda
if not boveda.disponible():
    print("SKIP: Windows DPAPI unavailable")
else:
    with tempfile.TemporaryDirectory() as d:
        os.environ["OPENFORGE_CREDENTIAL_DIR"]=d
        sid="test_session_123456789"
        secret="fake-test-key-never-real"
        claves.guardar(sid, claves.Credencial("openai","test-model",secret,persistente=True))
        files=list(Path(d).rglob("*.dpapi"))
        assert len(files)==1 and secret.encode() not in files[0].read_bytes()
        claves._CLAVES.clear()
        c=claves.obtener(sid,"openai")
        assert c and c.clave==secret and c.persistente
        assert not claves.obtener("other_session_123456789","openai")
        claves.borrar(sid,"openai")
        assert not claves.obtener(sid,"openai") and not list(Path(d).rglob("*.dpapi"))
        print("Windows DPAPI: encrypted persistence, reload, isolation and deletion OK")
