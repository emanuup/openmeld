# ADR-0008: Licencias sin clasificar la finalidad del usuario

**Estado:** Implementado por petición del usuario, para revisión.

## Contexto

El selector Comercial/Personal en /inicio condicionaba la evaluación de repositorios; además de introducir fricción, confundía las obligaciones de copyleft con una prohibición de uso comercial. La intención privada del usuario no es necesaria para encontrar una base funcional.

## Decisión

- No solicitar, inferir, enviar ni guardar una clasificación Comercial/Personal en proyectos nuevos. El contrato de creación usa descripción, conexión y modelo. Peticiones antiguas con `modo` se toleran como campo extra ignorado.
- Grill Me aclara requisitos funcionales. El Investigador busca por pertinencia. El Evaluador aplica las mismas reglas a todas las personas, con independencia de su finalidad.
- Mantener una lista explícita de licencias conocidas: permisivas elegibles y copyleft con advertencias específicas; excluir ausentes, desconocidas o aún no revisadas. No afirmar que GPL/AGPL impiden vender software. No equiparar uso comercial con distribución propietaria.
- Mostrar obligaciones antes de seleccionar la base y en el informe de entrega. Conservar textos de licencia y atribuciones originales. La revisión de metadatos SPDX no sustituye una auditoría de dependencias, recursos, compatibilidad ni cumplimiento.
- Conservar límites técnicos, aprobación del usuario y validación existentes. No migrar registros previos ni una base Supabase activa; el esquema para nuevas instalaciones ya no contiene la columna `modo`.

## Referencias

- Open Source Initiative: https://opensource.org/osd/ (redistribución y campos de actividad).
- Open Source Initiative: https://opensource.org/faq (uso comercial y copyleft).
- GNU GPL: https://www.gnu.org/licenses/gpl-3.0.html
- GNU AGPL: https://www.gnu.org/licenses/agpl-3.0.html

## Consecuencias

Una base GPL/AGPL pertinente puede aparecer como elegible con aviso. Es una decisión de política explícita, no una certificación de cumplimiento legal ni permiso para convertir cualquier base en software propietario.
