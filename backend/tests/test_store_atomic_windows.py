"""Atomic JSON store must tolerate a short Windows file-sharing conflict.

Real Windows file handles reproduce a concurrent reader/antivirus style
sharing restriction. Only an isolated synthetic DB is used.
"""
import asyncio
import ctypes
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="openmeld-qa-atomic-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import store
    store._db={"projects":{},"slugs":{}}
    store._save()
    if os.name=="nt":
        kernel=ctypes.WinDLL("kernel32",use_last_error=True)
        kernel.CreateFileW.argtypes=[ctypes.c_wchar_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p,
                                     ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p]
        kernel.CreateFileW.restype=ctypes.c_void_p
        kernel.CloseHandle.argtypes=[ctypes.c_void_p]
        kernel.CloseHandle.restype=ctypes.c_int
        # GENERIC_READ + FILE_SHARE_READ, deliberately no FILE_SHARE_DELETE.
        handle=kernel.CreateFileW(str(store.DATA_FILE),0x80000000,1,None,3,0x80,None)
        assert handle!=ctypes.c_void_p(-1).value
        def release():
            time.sleep(.18)
            kernel.CloseHandle(handle)
        worker=threading.Thread(target=release)
        worker.start()
        try:
            asyncio.run(store.put_project({"id":"qa-fixture","status":"trabajando","events":[]}))
        finally:
            worker.join()
        assert json.loads(store.DATA_FILE.read_text(encoding="utf-8"))["projects"]["qa-fixture"]["status"]=="trabajando"
        print("PASS real Windows sharing lock: previous valid DB preserved, new checkpoint committed after release")
    # Persistent permissions must not be silently treated as success.
    original=store.DATA_FILE.read_bytes()
    store._db["projects"]["never"]={"id":"never"}
    failure=PermissionError("synthetic denied")
    failure.winerror=5
    with patch.object(Path,"replace",side_effect=failure),patch("time.sleep",return_value=None):
        try:store._save()
        except PermissionError:pass
        else:raise AssertionError("Persistent replacement failure must remain a real error")
    assert store.DATA_FILE.read_bytes()==original
    print("PASS persistent denial: fail explicitly; previous checkpoint remains valid")
