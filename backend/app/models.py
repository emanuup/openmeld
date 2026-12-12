"""Cuerpos de las peticiones a la API."""
from typing import Literal

from pydantic import BaseModel, Field


class NuevoProyecto(BaseModel):
    descripcion: str = Field(min_length=10, max_length=2000, description="Qué quiere el usuario, en sus palabras",
                             examples=["Quiero una tienda en línea para mi negocio de artículos deportivos llamado SportZone."])
    modo: Literal["personal", "comercial"] = Field("comercial", description="comercial = solo licencias que permiten vender")
    conexion: Literal["cursor", "gemini"] | None = Field(
        None, description="Proveedor CLI ya conectado para esta sesión (X-Sesion): cursor o gemini")


class Respuestas(BaseModel):
    respuestas: dict[str, str] = Field(max_length=10, description="id de cada pregunta → respuesta",
                                       examples=[{"nombre": "SportZone", "productos": "tenis, balones", "estilo": "naranja y negro", "publico": "jóvenes"}])


class Eleccion(BaseModel):
    repo: str = Field(pattern=r"^[\w.-]+/[\w.-]+$", description="dueño/nombre de uno de los candidatos",
                      examples=["alim1496/simple-react-ecommerce"])


class Despliegue(BaseModel):
    proveedor: Literal["vercel", "render", "netlify"] = "vercel"
