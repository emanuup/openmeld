# ADR-0039 - Neutralidad tecnologica transversal

**Estado:** autorizado para implementar por el propietario, 15 dic 2026. La aceptacion queda condicionada a evidencia; no se sustituye la certificacion anterior.

## Decision
La entrevista conserva requisitos expresamente confirmados. Investigacion y evaluacion recomiendan; solo el propietario elige repositorios con los checks/API existentes. El constructor nunca cambia esa seleccion. El plan conserva commit, SHA, licencia, criterios y alcance. La IA elige tecnologia, arquitectura, herramientas, dependencias y estrategia. No OpenHands ni otro motor. Se conserva mini-SWE-agent V2, Docker, presupuesto voluntario, reanudacion y Playwright V4 donde corresponda.

El catalogo y el trasplante deben admitir texto seguro por contenido, no por una lista de lenguajes. Analisis especializados son indicios; formato desconocido no equivale a incompatibilidad ni cierre de dependencias demostrado. Mantener proteccion de secretos, rutas, avisos, tests y manifiestos/locks sujetos al broker. No ejecutar binarios ni scripts en el host.

Extender el contrato Docker general, no crear un segundo motor: entrada HTTP para aplicaciones web y modo de comando finito para CLI/batch. Sin maximo fijo de servicios; recursos reales y limites de ejecucion siguen vigentes. En CLI el plan fija el comando de entrada; los criterios contienen argumentos, salida exacta y codigo de retorno; ejecutar el comando real en un contenedor nuevo, no un comando libre de prueba elegido despues de ver el resultado. Revisor independiente comprueba cobertura antes de certificar. No se considera un resultado de consola una prueba de GUI, juego o entrenamiento. Recursos GPU, dispositivos y GUI requieren capacidades de aislamiento y evidencia propias.

Dependencias se adquieren solo por mecanismo reproducible, fuera de ejecucion de codigo no confiable y bajo controles de licencia/seguridad. No convertir una limitacion tecnica o un aviso ausente en aprobado. El ADR-0038 mantiene pendientes la licencia de postgres@3.4.7 y piloto publico con inferencia/escaneo real; no reutilizar el presupuesto anterior.

## Criterios
- Seleccion humana y sellos anteriores intactos; mismo proveedor y motor.
- Lectura, edicion y trasplante de codigo de otra tecnologia sin lista de extensiones; archivos binarios/privados/protegidos no se editan como texto.
- Ejecucion no HTTP con criterio verificable, resultado negativo detectado y entrega reconstruida independientemente.
- Regresiones V1/V2 web y API; documentar limites de adquisicion, activos, recursos y tipos de ejecucion que no se hayan validado.

## Linea base
Rama main, HEAD 33c94e8; 88 cambios locales previos. ZIP certificado 7d93a61f24bc508e: 2b3ed313b8ac2354b5ab124c147fc2faf079d91ed9fe3d47f4623daad44dbd6e. DB 0b5c2b8dec8f4e22eb7fe073b6d31b5de6e44362fdf554d1206c517eba148b47. DB Level1 c56d1b321966621f14c97d8b79b7ee5df8ca6c75f2cc43df7b49e29804f9bb43. ZIP V2 controlado 7d542a1580c0d26e: 5ed1d8c98faadd610df5bde92358046f2a4bd4c97a41a9f42727bd87ffeaaf13.
