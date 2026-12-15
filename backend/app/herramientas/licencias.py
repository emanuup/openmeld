"""Neutral, deterministic license screening. No classification of the user's purpose.

Known licenses are eligible with their obligations. Unknown or unsupported licenses
remain excluded; SPDX metadata is not a complete compliance audit.
"""
PERMISIVAS = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "0BSD", "Unlicense", "CC0-1.0"}
COPYLEFT_DEBIL = {"MPL-2.0", "LGPL-2.1", "LGPL-3.0", "EPL-2.0",
                 "LGPL-2.1-only", "LGPL-2.1-or-later", "LGPL-3.0-only", "LGPL-3.0-or-later"}
GPL = {f"GPL-{version}{sufijo}" for version in ("1.0", "2.0", "3.0")
       for sufijo in ("", "-only", "-or-later")}
AGPL = {"AGPL-3.0", "AGPL-3.0-only", "AGPL-3.0-or-later"}


def revisar(modulo: dict) -> dict:
    lic = modulo.get("licencia") or "NOASSERTION"
    if lic in PERMISIVAS:
        veredicto, razon = "aprobada", (
            f"{lic}: licencia permisiva. Conserva los avisos y el texto de licencia cuando corresponda; "
            "revisa también las licencias de las dependencias y otros recursos."
        )
    elif lic in COPYLEFT_DEBIL:
        veredicto, razon = "con_aviso", (
            f"{lic}: copyleft limitado. Si distribuyes partes cubiertas o sus modificaciones, "
            "respeta las obligaciones de código fuente, licencia y avisos según sus términos."
        )
    elif lic in GPL:
        veredicto, razon = "con_aviso", (
            f"{lic}: permite uso comercial y no comercial. Al distribuir una obra cubierta, "
            "debes cumplir las condiciones GPL, incluida la disponibilidad del código fuente correspondiente."
        )
    elif lic in AGPL:
        veredicto, razon = "con_aviso", (
            f"{lic}: permite uso comercial y no comercial. Además de las condiciones de distribución, "
            "una versión modificada que se use por red debe ofrecer el código fuente correspondiente a sus usuarios."
        )
    else:
        veredicto, razon = "excluida", (
            "Licencia ausente, desconocida o no revisada por OpenMeld: no se adapta automáticamente."
        )
    return {**modulo, "veredicto": veredicto, "razon": razon}
