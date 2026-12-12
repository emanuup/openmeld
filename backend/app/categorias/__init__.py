"""Categorías: lo que cambia de un tipo de aplicación a otro (búsquedas, riesgos, archivos a adaptar).

Los agentes son los mismos para todas; agregar una categoría = agregar un JSON aquí.
Trae «tiendas» y «sitios» (páginas de negocio); si nada coincide se usa «sitios».
"""
import json
import unicodedata
from pathlib import Path

CARPETA = Path(__file__).parent
CATEGORIAS = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(CARPETA.glob("*.json"))}


def _plano(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")


def elegir(descripcion: str) -> dict | None:
    texto = _plano(descripcion)
    mejor, puntos = None, 0
    for cat in CATEGORIAS.values():
        n = sum(1 for p in cat["palabras"] if _plano(p) in texto)
        if n > puntos:
            mejor, puntos = cat, n
    # Sin coincidencias: una página de negocio es la base más general (antes se rechazaba la idea).
    return mejor or CATEGORIAS.get("sitios")
