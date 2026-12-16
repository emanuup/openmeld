"""Cuerpos de las peticiones a la API."""
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class NuevoProyecto(BaseModel):
    descripcion: str = Field(min_length=10, max_length=2000, description="Qué quiere el usuario, en sus palabras",
                             examples=["Quiero una tienda en línea para mi negocio de artículos deportivos llamado SportZone."])
    conexion: str | None = Field(None, min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9-]*$", description="Proveedor del catálogo ya conectado para esta sesión (X-Sesion)")

    @field_validator("conexion")
    @classmethod
    def proveedor_conocido(cls, valor):
        if valor is None or valor=="prueba": return valor
        from .ia.catalogo import PROVEEDORES
        from .ia.proveedores.catalogo_cli import CATALOGO_CLI
        from .ia.llm_locales import MOTORES
        if valor in MOTORES or valor in CATALOGO_CLI or (valor.startswith("api-") and valor[4:] in PROVEEDORES):
            return valor
        raise ValueError("Proveedor desconocido")
    modelo: str | None = Field(None, min_length=1, max_length=200, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]*$")
    presupuesto_tokens: int | None = Field(default=None,gt=0,le=9007199254740991,strict=True)
    spari: bool = False
    trasplante: bool = False


class PresupuestoProyecto(BaseModel):
    tokens: int | None = Field(...,gt=0,le=9007199254740991,strict=True)


class Respuestas(BaseModel):
    respuestas: dict[str, str] = Field(max_length=10, description="id de cada pregunta → respuesta",
                                       examples=[{"nombre": "SportZone", "productos": "tenis, balones", "estilo": "naranja y negro", "publico": "jóvenes"}])
    ajuste: str = Field(default="", max_length=2000)


class Eleccion(BaseModel):
    repo: str = Field(pattern=r"^[\w.-]+/[\w.-]+$", description="dueño/nombre de uno de los candidatos",
                      examples=["alim1496/simple-react-ecommerce"])


class Despliegue(BaseModel):
    proveedor: Literal["vercel", "render", "netlify"] = "vercel"

class SeleccionRepos(BaseModel):
    repos: list[str]  # Limited to actual eligible candidates by orquestacion.seleccionar.
    recomendacion_version: str | None = Field(default=None,pattern=r"^[a-f0-9]{64}$")

    @field_validator("repos")
    @classmethod
    def validar_repos(cls, valor):
        import re
        if len(set(valor)) != len(valor) or any(not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", r) for r in valor):
            raise ValueError("Identificadores de repositorios inválidos.")
        return valor


class MotorRol(BaseModel):
    proveedor: str = Field(pattern=r"^[a-z][a-z0-9-]*$", max_length=64)
    modelo: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]*$", max_length=200)


class SolicitudAlternativas(BaseModel):
    orientacion: str = Field(default="",max_length=500)


class SolicitudPlan(BaseModel):
    ciclos: int | None = Field(default=None, ge=0, le=9007199254740991,strict=True)
    roles: dict[Literal["orquestador","planificador","ejecutores","validador"], MotorRol] = Field(default_factory=dict)
    ajuste: str = Field(default="", max_length=2000)


class ConfirmacionPlan(BaseModel):
    version: str = Field(pattern=r"^[A-Za-z0-9_-]{16}$")
