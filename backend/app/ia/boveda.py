"""Windows DPAPI, current-user scope. No plaintext secrets on disk."""
import ctypes
import json
import os
import sys
import tempfile
from ctypes import wintypes
from pathlib import Path

class Blob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]

def disponible():
    return sys.platform == "win32" and os.getenv("OPENFORGE_LOCAL") == "1"

def carpeta():
    return Path(os.getenv("OPENFORGE_CREDENTIAL_DIR") or (Path.home() / ".openmeld" / "credenciales"))

def _ruta(sid, proveedor):
    from .sesiones import validar_id
    from .catalogo import PROVEEDORES
    if proveedor not in PROVEEDORES:
        raise ValueError("Proveedor no válido")
    return carpeta() / validar_id(sid) / (proveedor + ".dpapi")

def _dpapi(data: bytes, cifrar: bool) -> bytes:
    if not disponible():
        raise RuntimeError("Guardado cifrado no disponible")
    buf = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    entrada = Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))
    salida = Blob()
    crypt = ctypes.windll.crypt32
    fn = crypt.CryptProtectData if cifrar else crypt.CryptUnprotectData
    fn.restype = wintypes.BOOL
    if not fn(ctypes.byref(entrada), None, None, None, None, 1, ctypes.byref(salida)):
        raise RuntimeError("Windows no pudo proteger o recuperar la credencial.")
    free = ctypes.windll.kernel32.LocalFree
    free.argtypes = [ctypes.c_void_p]
    free.restype = ctypes.c_void_p
    try:
        return ctypes.string_at(salida.pbData, salida.cbData)
    finally:
        free(ctypes.cast(salida.pbData, ctypes.c_void_p))

def guardar(sid, proveedor, modelo, clave, revision=None):
    ruta = _ruta(sid, proveedor)
    datos = {"modelo": modelo, "clave": clave}
    if revision is not None:
        datos["revision"] = revision
    data = _dpapi(json.dumps(datos).encode(), True)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd, nombre = tempfile.mkstemp(dir=ruta.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(nombre, ruta)
    finally:
        Path(nombre).unlink(missing_ok=True)

def leer(sid, proveedor):
    if not disponible():
        return None
    ruta = _ruta(sid, proveedor)
    if not ruta.is_file():
        return None
    return json.loads(_dpapi(ruta.read_bytes(), False))

def borrar(sid, proveedor):
    if disponible():
        _ruta(sid, proveedor).unlink(missing_ok=True)
