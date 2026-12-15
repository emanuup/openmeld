"""OpenMeld backend."""
from . import procesos

# Subprocess support must not depend on how uvicorn was launched (e.g. --reload on Windows).
procesos.instalar()
