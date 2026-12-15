"""Common account-identity contract. Never infer an account from installation."""
import asyncio
import re
from .catalogo_cli import CATALOGO_CLI
from . import identidad_codex, identidad_agy

LECTORES = {"codex": identidad_codex.consultar, "antigravity": identidad_agy.consultar}
EMAIL = re.compile(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+")

def texto(valor, limite=200):
    if not isinstance(valor,str):
        return None
    return "".join(c for c in valor.strip() if c.isprintable())[:limite] or None

def base(id):
    return {"correo":None,"workspace":None,"plan":None,"tipo":None,"modelo":None,
            "directorio":"Carpeta aislada de la sesión de OpenMeld","conectado":False,
            "estado_identidad":"sin_conexion","fuente":None,
            "origen":"Cuenta local compartida" if id=="antigravity" else "Sesión de OpenMeld",
            "guia":CATALOGO_CLI[id]["url_instalacion"]}

def normalizar(respuesta, datos, id):
    if not isinstance(datos,dict):
        respuesta["estado_identidad"]="no_disponible"
        return respuesta
    email=texto(datos.get("correo"),254)
    if email and EMAIL.fullmatch(email):
        respuesta["correo"]=email
    for k in ("workspace","plan","tipo","modelo"):
        respuesta[k]=texto(datos.get(k))
    if respuesta["correo"]:
        respuesta["estado_identidad"]="verificada"
    elif any(respuesta[k] for k in ("workspace","plan","tipo","modelo")):
        respuesta["estado_identidad"]="parcial"
    else:
        respuesta["estado_identidad"]="no_disponible"
    if respuesta["estado_identidad"] in ("verificada","parcial"):
        respuesta["fuente"]={"codex":"Codex app-server","antigravity":"Antigravity statusLine"}.get(id)
    return respuesta

async def consultar(id, proveedor, sid):
    respuesta=base(id)
    if proveedor is None or not proveedor.disponible():
        respuesta["estado_identidad"]="no_integrada" if proveedor is None else "sin_conexion"
        return respuesta
    try:
        respuesta["conectado"]=bool(await asyncio.wait_for(proveedor.conectado(sid),15 if id in ("codex","antigravity") else 3))
    except Exception:
        respuesta["estado_identidad"]="error"
        return respuesta
    if not respuesta["conectado"]:
        return respuesta
    if id == "codex" and proveedor.cuenta_compartida(sid):
        respuesta["origen"]="Cuenta local compartida"
    lector=LECTORES.get(id)
    if lector is None:
        respuesta["estado_identidad"]="no_expuesta"
        return respuesta
    try:
        datos=await asyncio.wait_for(lector(proveedor,sid),14)
    except Exception:
        respuesta["estado_identidad"]="error"
        return respuesta
    # Verify the authorization is still present, even if disconnect happened
    # while the identity query was running.
    try:
        if not await asyncio.wait_for(proveedor.conectado(sid),12 if id=="antigravity" else 3):
            return base(id)
    except Exception:
        respuesta["estado_identidad"]="error"
        return respuesta
    return normalizar(respuesta,datos,id)
