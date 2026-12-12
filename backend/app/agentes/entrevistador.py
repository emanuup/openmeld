"""Agente Entrevistador: entiende el negocio, hace preguntas y escribe los requisitos estructurados."""
import re

from pydantic import BaseModel, Field

from .. import ia


class Pregunta(BaseModel):
    id: str = Field(description="identificador corto en snake_case")
    pregunta: str
    ejemplo: str = Field(description="una respuesta de ejemplo breve")


class Entrevista(BaseModel):
    resumen: str = Field(description="una frase: qué entendiste del negocio")
    preguntas: list[Pregunta] = Field(description="de 4 a 8 preguntas, solo lo que falta saber")


class Textos(BaseModel):
    eslogan: str
    titular_portada: str
    subtitulo_portada: str
    boton_portada: str
    sobre_nosotros: str = Field(default="", description="2 o 3 frases sobre la historia o lo que hace especial al negocio")


class Item(BaseModel):
    nombre: str
    descripcion: str = ""
    precio: str = Field(default="", description="precio en quetzales, p. ej. Q25, o vacío si no aplica")
    categoria: str = Field(default="", description="categoría corta en español, p. ej. Bebidas calientes")
    foto_en: str = Field(default="", description="2 a 4 palabras en inglés que describan lo que se ve en la foto: "
                         "objeto + recipiente, p. ej. 'cup of black coffee', 'plate of scrambled eggs'; sin gentilicios")


class Requisitos(BaseModel):
    nombre_negocio: str
    tipo: str = Field(description="p. ej. tienda en línea de artículos deportivos")
    productos: list[str] = Field(description="categorías o productos principales")
    publico: str
    colores: list[str] = Field(description="colores de marca en hexadecimal, p. ej. #0a7cff")
    tono: str = Field(description="estilo de comunicación")
    idioma: str
    funcionalidades: list[str]
    textos: Textos
    fuera_de_alcance: list[str] = Field(description="lo que pidió pero no entra en este MVP")
    oferta: list[Item] = Field(default_factory=list, description="de 3 a 8 platos, productos o servicios concretos con precio")
    ubicacion: str = Field(default="", description="ciudad o dirección del negocio")
    horario: str = ""
    contacto: str = Field(default="", description="teléfono, WhatsApp o correo, tal como lo dio el usuario")
    fotos: list[str] = Field(default_factory=list,
                             description="de 3 a 6 temas de fotos en inglés para buscar imágenes, p. ej. 'latte art cup'")


SISTEMA = (
    "Hablas en OpenMeld con dueños de pequeños negocios. Usas español claro, corto y cercano. "
    "Preguntas solo lo que cualquiera puede responder sin saber de tecnología: cómo se llama el negocio, "
    "qué vende u ofrece y a qué precio, dónde está, cómo contactarlo, cómo quiere que se vea o se sienta, "
    "y qué fotos quiere mostrar. "
    "No pidas herramientas, integraciones, pagos ni decisiones de software."
)

PREGUNTAS_BASE = [
    Pregunta(id="nombre", pregunta="¿Cómo se llama tu negocio?", ejemplo="Panadería Luna"),
    Pregunta(id="productos", pregunta="¿Qué vendes, en pocas palabras?", ejemplo="Pan, café y pasteles"),
    Pregunta(id="estilo", pregunta="¿Cómo quieres que se sienta tu página?",
             ejemplo="Cálida y simple, como una cafetería de barrio"),
    Pregunta(id="oferta", pregunta="¿Qué productos o servicios quieres mostrar y a qué precio?",
             ejemplo="Café americano Q15, capuchino Q22, pastel de zanahoria Q20"),
    Pregunta(id="ubicacion", pregunta="¿Dónde está tu negocio y en qué horario atiendes?",
             ejemplo="4a calle, Chimaltenango; lunes a sábado de 7 a 19 h"),
    Pregunta(id="contacto", pregunta="¿Cómo te contactan tus clientes?", ejemplo="WhatsApp 5555-1234"),
    Pregunta(id="publico", pregunta="¿Quién suele comprarte?", ejemplo="Vecinos que pasan por la mañana"),
    Pregunta(id="fotos", pregunta="¿Qué fotos te gustaría que se vean?", ejemplo="Tazas de café, pan dulce y el local"),
]

# Sin modelo: un juego de preguntas por tipo de sitio (en vez de una lista fija para todos).
_P = Pregunta
PREGUNTAS_POR_TIPO = {
    "cafeteria": [
        _P(id="nombre", pregunta="¿Cómo se llama tu cafetería o restaurante?", ejemplo="Café El Portal"),
        _P(id="oferta", pregunta="¿Qué hay en tu menú y a qué precio?", ejemplo="Americano Q12, capuchino Q20, pan dulce Q6"),
        _P(id="especialidad", pregunta="¿Cuál es tu bebida o plato estrella?", ejemplo="Latte de canela con café de la zona"),
        _P(id="ubicacion", pregunta="¿Dónde estás?", ejemplo="Frente al parque central de Chimaltenango"),
        _P(id="horario", pregunta="¿Qué días y en qué horario abres?", ejemplo="Lunes a sábado de 7 a 19 h"),
        _P(id="ambiente", pregunta="¿Cómo es el ambiente del lugar?", ejemplo="Tranquilo, para estudiar o platicar"),
        _P(id="contacto", pregunta="¿Por dónde te escriben o hacen pedidos?", ejemplo="WhatsApp 5555-1234"),
        _P(id="fotos", pregunta="¿Qué fotos quieres que se vean?", ejemplo="Tazas de café, pan dulce y el local"),
    ],
    "portafolio": [
        _P(id="nombre", pregunta="¿Cuál es tu nombre o el de tu marca?", ejemplo="Ana López Diseño"),
        _P(id="profesion", pregunta="¿A qué te dedicas?", ejemplo="Diseñadora gráfica y fotógrafa"),
        _P(id="oferta", pregunta="¿Qué proyectos o trabajos quieres mostrar?", ejemplo="Logos para cafés, fotos de bodas"),
        _P(id="habilidades", pregunta="¿Qué sabes hacer mejor?", ejemplo="Branding, Photoshop, ilustración"),
        _P(id="contacto", pregunta="¿Cómo te contactan?", ejemplo="Correo ana@correo.com, WhatsApp 5555-1234"),
        _P(id="estilo", pregunta="¿Cómo quieres que se vea tu página?", ejemplo="Minimalista, blanco y negro"),
    ],
    "servicios": [
        _P(id="nombre", pregunta="¿Cómo se llama tu negocio?", ejemplo="Taller Hermanos Pérez"),
        _P(id="oferta", pregunta="¿Qué servicios das y cuánto cuestan más o menos?", ejemplo="Cambio de aceite Q250, alineación Q150"),
        _P(id="cobertura", pregunta="¿En qué zona atiendes?", ejemplo="Chimaltenango y alrededores"),
        _P(id="citas", pregunta="¿Cómo agenda un cliente?", ejemplo="Por WhatsApp, con un día de anticipación"),
        _P(id="horario", pregunta="¿Qué horario tienes?", ejemplo="Lunes a viernes de 8 a 17 h"),
        _P(id="contacto", pregunta="¿Cuál es tu teléfono o WhatsApp?", ejemplo="5555-1234"),
        _P(id="estilo", pregunta="¿Cómo quieres que se sienta la página?", ejemplo="Confiable y profesional, azul"),
    ],
    "eventos": [
        _P(id="nombre", pregunta="¿Cómo se llama el evento o tu negocio de eventos?", ejemplo="Feria del Café 2027"),
        _P(id="fecha", pregunta="¿Cuándo y dónde es?", ejemplo="15 de marzo, parque central de Chimaltenango"),
        _P(id="oferta", pregunta="¿Qué habrá o qué paquetes ofreces, con precio?", ejemplo="Entrada Q25, catas de café, música"),
        _P(id="publico", pregunta="¿Para quién es?", ejemplo="Familias y amantes del café"),
        _P(id="contacto", pregunta="¿Cómo se inscriben o te contactan?", ejemplo="WhatsApp 5555-1234"),
        _P(id="estilo", pregunta="¿Cómo quieres que se vea?", ejemplo="Alegre y colorido"),
    ],
    "tienda": [
        _P(id="nombre", pregunta="¿Cómo se llama tu tienda?", ejemplo="Café La Cumbre"),
        _P(id="oferta", pregunta="¿Qué productos vendes y a qué precio?", ejemplo="Café molido 1 lb Q60, en grano Q65"),
        _P(id="envios", pregunta="¿A dónde envías y cuánto cuesta el envío?", ejemplo="Todo Guatemala, Q30"),
        _P(id="pagos", pregunta="¿Cómo te pagan tus clientes?", ejemplo="Transferencia o contra entrega"),
        _P(id="publico", pregunta="¿Quién suele comprarte?", ejemplo="Familias que toman café en casa"),
        _P(id="contacto", pregunta="¿Cuál es tu WhatsApp para pedidos?", ejemplo="5555-1234"),
        _P(id="estilo", pregunta="¿Cómo quieres que se vea tu tienda?", ejemplo="Cálida, tonos café"),
    ],
}
TIPOS = [("cafeteria", r"cafeter|caf[eé]|restaur|comedor|panader|pizzer|comida|men[uú]|bar"),
         ("portafolio", r"portaf|portfolio|curr[ií]cul|dise[nñ]ador|fot[oó]graf|freelance"),
         ("eventos", r"evento|boda|feria|conferen|concierto|fiesta|quincea"),
         ("servicios", r"servicio|taller|cl[ií]nica|consultor|barber|sal[oó]n|academia|abogad|mec[aá]nic|hotel")]


def tipo_de_sitio(descripcion: str, categoria: dict) -> str:
    if categoria.get("id") == "tiendas":
        return "tienda"
    texto = descripcion.lower()
    return next((t for t, patron in TIPOS if re.search(patron, texto)), "servicios")


class Seguimiento(BaseModel):
    suficiente: bool = Field(description="true si ya hay datos para armar una página real")
    resumen: str = Field(description="una frase amable: qué entendiste y qué falta")
    preguntas: list[Pregunta] = Field(default_factory=list, description="de 0 a 4 preguntas de seguimiento")


COLORES = {"azul": "#1463ff", "rojo": "#e53935", "verde": "#18a558", "negro": "#111111", "blanco": "#ffffff",
           "naranja": "#ff7a00", "amarillo": "#ffc400", "morado": "#7b3fe4", "rosa": "#ff4f8b",
           "gris": "#6b7280", "dorado": "#c9a227", "cafe": "#7a4b2a", "café": "#7a4b2a"}


async def entrevistar(descripcion: str, categoria: dict) -> tuple[Entrevista, bool]:
    tipo = tipo_de_sitio(descripcion, categoria)
    guia = "; ".join(q.pregunta for q in PREGUNTAS_POR_TIPO[tipo])
    prompt = (
        f"El usuario quiere {categoria['que_arma']}. Describió:\n<descripcion>{descripcion}</descripcion>\n\n"
        "Primero identifica el tipo exacto de negocio o sitio (p. ej. cafetería, tienda de ropa, portafolio de "
        "fotógrafo, taller mecánico, boda) y haz preguntas PROPIAS de ese tipo: una cafetería necesita menú con "
        "precios, bebida estrella, horario y ambiente; una tienda, productos, precios, envíos y pagos; un "
        "portafolio, proyectos y habilidades; un servicio, lista de servicios, zona que cubre y cómo agendar. "
        f"Guía para este caso (adáptala, no la copies): {guia}.\n"
        "Escribe un resumen de una frase, en lenguaje llano, y de 4 a 8 preguntas solo por lo que aún "
        f"no dijo. Datos que necesita la página: {'; '.join(categoria.get('datos_entrevista', []))}. "
        "Si la descripción es corta, pregunta más; si ya trae casi todo, pregunta menos. "
        "Cada pregunta debe poder responderse con una frase cotidiana, e incluye un ejemplo amable. "
        "No preguntes por tecnología, pagos ni funciones de software. No preguntes lo que ya dijo."
    )
    try:
        return await ia.estructurado("entrevista", SISTEMA, prompt, Entrevista, max_tokens=1500), True
    except ia.IANoDisponible:
        return Entrevista(resumen=f"Quieres {categoria['que_arma']}.", preguntas=PREGUNTAS_POR_TIPO[tipo]), False


async def seguimiento(descripcion: str, respuestas: dict[str, str], preguntas: list[dict],
                      categoria: dict) -> tuple[Seguimiento, bool]:
    """Segunda ronda: mira lo que respondió y pregunta solo lo que falta o quedó vago."""
    textos = {q["id"]: q["pregunta"] for q in preguntas}
    lineas = "\n".join(f"- {textos.get(k, k)} → {v}" for k, v in respuestas.items())
    prompt = (
        f"El usuario quiere {categoria['que_arma']}:\n<descripcion>{descripcion}</descripcion>\n"
        f"Ya respondió:\n<respuestas>\n{lineas}\n</respuestas>\n\n"
        f"Datos que necesita una buena página: {'; '.join(categoria.get('datos_entrevista', []))}. "
        "Si las respuestas ya alcanzan para armar una página real (nombre, qué ofrece, cómo contactarlo), "
        "devuelve suficiente=true y ninguna pregunta. Si algo importante falta o quedó vago (p. ej. «sí», "
        "«no sé», un menú sin precios), haz de 1 a 4 preguntas de seguimiento que partan de lo que dijo "
        "(p. ej. «Mencionaste capuchino, ¿a qué precio?»). Cada id debe ser nuevo, distinto de: "
        f"{', '.join(respuestas)}. Lenguaje llano, con un ejemplo amable."
    )
    try:
        return await ia.estructurado("entrevista", SISTEMA, prompt, Seguimiento, max_tokens=1200), True
    except ia.IANoDisponible:
        # Sin modelo: repregunta solo lo que quedó vacío o demasiado corto.
        tipo = "tienda" if categoria.get("id") == "tiendas" else tipo_de_sitio(descripcion, categoria)
        vagas = {"si", "sí", "no", "no se", "no sé", "nada", "ninguno", "x", "-"}
        faltan = [q for q in PREGUNTAS_POR_TIPO[tipo] if q.id in respuestas and
                  (len(respuestas[q.id].strip()) < 3 or respuestas[q.id].strip().lower() in vagas)
                  and q.id in {"nombre", "oferta", "contacto"}]
        repreguntas = [Pregunta(id=f"{q.id}_2", pregunta=f"Nos falta un dato: {q.pregunta[0].lower()}{q.pregunta[1:]}",
                                ejemplo=q.ejemplo) for q in faltan]
        return Seguimiento(suficiente=not repreguntas, resumen="Nos faltan unos detalles." if repreguntas else
                           "Con eso basta.", preguntas=repreguntas), False


def _respaldo(descripcion: str, respuestas: dict[str, str], categoria: dict) -> Requisitos:
    texto = " ".join([descripcion, *respuestas.values()])
    nombre = respuestas.get("nombre") or ""
    if not nombre:
        m = re.search(r"(?:llamad[ao]|se llama|nombre(?: es)?)\s+[«\"']?([A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ&\- ]{1,30})",
                      descripcion)
        nombre = m.group(1).strip() if m else "Mi Tienda"
    productos = [p.strip() for p in re.split(r",| y ", respuestas.get("productos", "")) if p.strip()] or ["Productos"]
    oferta = []
    for parte in re.split(r",|;|\n", respuestas.get("oferta", "")):
        m = re.match(r"\s*(.+?)\s*(Q\s?\d+(?:[.,]\d+)?)?\s*$", parte)
        if m and m.group(1):
            oferta.append(Item(nombre=m.group(1)[:40], precio=(m.group(2) or "").replace(" ", "")))
    colores = [hexa for palabra, hexa in COLORES.items() if palabra in texto.lower()][:3] or ["#1463ff", "#111111"]
    return Requisitos(
        nombre_negocio=nombre[:40],
        tipo=categoria["que_arma"],
        productos=productos[:8],
        publico=respuestas.get("publico") or "Clientes en línea",
        colores=colores,
        tono="cercano y claro",
        idioma="español",
        funcionalidades=["catálogo de productos", "búsqueda", "carrito de compras", "página de cada producto"],
        textos=Textos(
            eslogan=f"{nombre}: lo mejor en {productos[0].lower()}",
            titular_portada=f"Bienvenido a {nombre}",
            subtitulo_portada=f"{', '.join(productos[:3])} y más, con envío a todo el país",
            boton_portada="Ver productos",
        ),
        fuera_de_alcance=list(categoria.get("fuera_de_alcance", [])),
        oferta=oferta[:8],
        ubicacion=respuestas.get("ubicacion", ""),
        contacto=respuestas.get("contacto", ""),
    )


async def requisitos(descripcion: str, respuestas: dict[str, str], categoria: dict) -> tuple[Requisitos, bool]:
    lineas = "\n".join(f"- {k}: {v}" for k, v in respuestas.items())
    prompt = (
        f"Descripción del usuario:\n<descripcion>{descripcion}</descripcion>\n\nRespuestas a la entrevista:\n"
        f"<respuestas>\n{lineas}\n</respuestas>\n\n"
        f"Escribe los requisitos estructurados de {categoria['que_arma']}. Los textos van en el idioma del "
        "usuario y deben sonar reales para el negocio. En oferta pon los platos, productos o servicios "
        "concretos con su precio en quetzales (usa los que dio el usuario; si no dio precios, propone "
        "precios razonables para Guatemala). En fotos pon temas concretos en inglés para buscar imágenes "
        "que encajen con el negocio. Pon en fuera_de_alcance lo pedido que no entra en el "
        f"MVP: {', '.join(categoria.get('fuera_de_alcance', []))}."
    )
    try:
        return await ia.estructurado("entrevista", SISTEMA, prompt, Requisitos, max_tokens=2000), True
    except ia.IANoDisponible:
        return _respaldo(descripcion, respuestas, categoria), False
