"""V4 controlled model: real archive/trace/scope/draft checks, no provider calls."""
import asyncio
import copy
import hashlib
import io
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def archive(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for r, t in files.items():
            z.writestr("root/" + r, t)
    return buf.getvalue()


# Distinct functionality absent from the base; dependency closure includes round.
FILES = [
    {"src/main.js": "document.querySelector('#value').textContent = 'Sin calcular';\n", "LICENSE": "MIT fixture"},
    {"src/total.js": "import { round } from './round.js';\nexport const total = (n) => round(n * 1.25);\n",
     "src/round.js": "export const round = (n) => Math.round(n * 100) / 100;\n", "LICENSE": "MIT fixture A"},
    {"src/format.js": "export const format = (n) => 'Total: ' + n.toFixed(2);\n", "LICENSE": "MIT fixture B"}
]


def setup(tmp):
    from app import trasplante as tr
    from app.validacion import preflight

    cs, data, roots = [], [], {}
    for i, (repo, files) in enumerate(zip(("fixture/base", "fixture/math", "fixture/format"), FILES)):
        raw = archive(files)
        root = tmp / str(i)
        preflight.extraer(raw, root)
        roots[repo] = root
        c = {"repo": repo, "commit": str(i+1)*40, "sha256": hashlib.sha256(raw).hexdigest(),
             "licencia": "MIT", "estrategia": "base" if i == 0 else "fuente",
             "seguridad": {"estado": "sin_hallazgos"}}
        cs.append(c)
        data.append((c, raw))
    refs = [{"repo": c["repo"], "commit": c["commit"], "ruta": r, "id": "P" + str(i)}
            for i, (c, r) in enumerate(zip(cs, ("src/main.js", "src/total.js", "src/format.js")))]
    nuevos = ["src/total.js", "src/round.js", "src/format.js"]
    criterio = "Mostrar el total redondeado y formateado al calcular"
    cobertura = {"requisito": criterio, "enfoque": "Combinar calculo y formato", "repos": [c["repo"] for c in cs],
                 "evidencias_reuso": refs, "archivos": ["src/main.js"], "nuevos": nuevos, "delta_propio": "Conectar ambos exports"}
    contrato = tr.contrato_criterio(cobertura, {c["repo"]: c for c in cs}, roots, cs[0]["repo"])
    h = {"id": "H001", "criterio": criterio, "enfoque": cobertura["enfoque"], "repos": cobertura["repos"],
         "archivos": cobertura["archivos"], "nuevos": nuevos, "trasplante": contrato, "spari": True,
         "delta_propio": cobertura["delta_propio"], "revision": None, "firmas": []}
    antes = {"src/main.js": FILES[0]["src/main.js"], **dict.fromkeys(nuevos)}
    return h, antes, data, roots


def proposal(ctx, schema):
    refs = {v["ruta"]: k for k, v in ctx["donantes"].items()}
    return schema(decision="cambiar", motivo="Integrar funciones existentes y conectar imports", cambios=[
        {"archivo": r, "accion": "crear", "copiar_referencia": refs[r], "referencias_fuente": [refs[r]], "motivo": "Copiar modulo rastreado"}
        for r in ("src/total.js", "src/round.js", "src/format.js")] + [
        {"archivo": "src/main.js", "accion": "editar", "desde": 1, "hasta": 1,
         "reemplazar": "import { total } from './total.js';\nimport { format } from './format.js';\ndocument.querySelector('#value').textContent = format(total(10));",
         "motivo": "Conectar los dos donantes"}])


async def run(tmp):
    from app import ia, orquestacion_v2 as v2
    from app.agentes import construccion_autonoma as ex, ensamblaje_v4 as v4, planificador

    h, antes, data, roots = setup(tmp)
    catalog = {c["repo"]: (c, roots[c["repo"]], planificador._catalogo_archivos(roots[c["repo"]]))
               for c, _ in data[1:]}
    refs = v4.contexto(h, antes, catalog)
    assert len(refs) == 3
    assert {x["ruta"] for x in refs.values()} == set(h["nuevos"])
    calls, drafts, v4_bytes = [], [], []
    async def save(d):
        drafts.append(copy.deepcopy(d))
    async def model(tarea, system, prompt, schema, max_tokens):
        calls.append(tarea)
        v4_bytes.append(len((system + prompt + json.dumps(schema.model_json_schema())).encode("utf-8")))
        ctx = json.loads(prompt)
        if schema == v4.Propuesta:
            assert set(ctx["archivos_nuevos"]) == set(h["nuevos"])
            return proposal(ctx, schema)
        assert schema == v2.Revision and tarea == "pruebas"
        assert len(ctx["atribuciones"]) == 3 and all(x["modo"] == "copia_exacta" for x in ctx["atribuciones"])
        assert ctx["despues"]["src/total.js"] == FILES[1]["src/total.js"]
        assert ctx["despues"]["src/format.js"] == FILES[2]["src/format.js"]
        return schema(decision="aprobar", evidencia="Fixture: imports y funciones revisados")
    with patch.object(ia, "estructurado", side_effect=model):
        after, rev, signature = await ex.ejecutar(h, antes, fuentes=data, lote=True, guardar=save)
    assert calls == ["adaptacion", "pruebas"] and rev["decision"] == "aprobar"
    assert len(rev["fuentes"]) == 3 and len({x["repo"] for x in rev["fuentes"]}) == 2
    assert antes["src/total.js"] is None and not (roots["fixture/base"] / "src/total.js").exists()
    for f in (FILES[1], FILES[2]):
        for r, t in f.items():
            if r.startswith("src/"):
                assert after[r] == t
    v4_count=len(calls); v4_transport=sum(v4_bytes)
    # Same fixture and exact output, legacy one-fragment loop vs atomic V4.
    # Count usable simulated calls and UTF-8 input bytes, NOT provider tokens.
    legacy_calls=[]; legacy_bytes=[]; actions=[]
    for r, repo in (("src/total.js","fixture/math"),("src/round.js","fixture/math"),("src/format.js","fixture/format")):
        actions.extend([("leer_fuente",r,repo),("crear",r,repo)])
    actions.extend([("editar","src/main.js",""),("finalizar","","")])
    queue=iter(actions)
    async def legacy_model(tarea,system,prompt,schema,max_tokens):
        legacy_calls.append(tarea)
        legacy_bytes.append(len((system+prompt+json.dumps(schema.model_json_schema())).encode("utf-8")))
        ctx=json.loads(prompt)
        if schema==v2.Revision:return schema(decision="aprobar",evidencia="Fixture review")
        assert schema==ex.Accion
        action,r,repo=next(queue)
        if action=="leer_fuente":return schema(accion=action,archivo=r,repo=repo)
        if action=="crear":return schema(accion=action,archivo=r,reemplazar=ctx["ultimo_resultado"]["texto"],referencias_fuente=[ctx["ultimo_resultado"]["referencia"]],motivo="Copiar modulo")
        if action=="editar":
            ref=next(x["referencia"] for x in ctx["contexto_fragmentos"] if x["archivo"]==r)
            return schema(accion=action,archivo=r,referencia=ref,buscar=antes[r].rstrip("\n"),reemplazar=after[r].rstrip("\n"),motivo="Conectar exports")
        return schema(accion=action,motivo="Cambios listos")
    with patch.object(ia,"estructurado",side_effect=legacy_model):
        legacy, legacy_review, _=await ex.ejecutar(h,antes,fuentes=data,lote=False)
    assert legacy==after and legacy_review["decision"]=="aprobar"
    assert len(legacy_calls)>v4_count
    print("COMPARE",json.dumps({"mode":"controlled_equal_output","legacy_calls":len(legacy_calls),"v4_calls":v4_count,"legacy_input_bytes":sum(legacy_bytes),"v4_input_bytes":v4_transport}),flush=True)
    calls.clear()
    with patch.object(ia, "estructurado", side_effect=model):
        resumed = await ex.ejecutar(h, antes, fuentes=data, lote=True, borrador=drafts[-1])
    assert calls == ["pruebas"] and resumed == (after, rev, signature)
    # Reviewer rejection and changed state must invalidate an old draft.
    changed = {**h, "firmas": [signature], "revision": {"decision": "solicitar_cambios", "evidencia": "fixture"}}
    calls.clear()
    with patch.object(ia, "estructurado", side_effect=model):
        result = await ex.ejecutar(changed, antes, fuentes=data, lote=True, borrador=drafts[-1])
    assert calls == ["adaptacion"] and result[0] is None
    print("PASS V4 ordinary 2-donor dependency closure, exact copies, atomic review, resume, rejection")

    d = proposal({"donantes": refs}, v4.Propuesta)
    adapted=d.model_copy(deep=True)
    adapted.cambios[2]=adapted.cambios[2].model_copy(update={"copiar_referencia":"","reemplazar":FILES[2]["src/format.js"].replace("Total:","Importe:")})
    adapted_out, adapted_refs=v4.preparar(h,antes,refs,adapted)
    assert "Importe:" in adapted_out["src/format.js"]
    assert [r["modo"] for r in adapted_refs if r["archivo_destino"]=="src/format.js"]==["adaptacion_revisada"]
    variants = []
    for name, updates in [
        ("forged_ref", {"referencias_fuente": ["fake"], "copiar_referencia": "fake"}),
        ("unapproved_target", {"archivo": "package.json"}),
        ("missing_attribution", {"referencias_fuente": [], "copiar_referencia": "", "reemplazar": FILES[2]["src/format.js"]}),
        ("copy_and_replacement", {"reemplazar": "other"}),
        ("invalid_create_range", {"desde": 1})]:
        q = d.model_copy(deep=True)
        q.cambios[2] = q.cambios[2].model_copy(update=updates)
        variants.append((name, q))
    q = d.model_copy(deep=True)
    q.cambios.pop(1)
    variants.append(("missing_new_file", q))
    for name, q in variants:
        try:
            v4.preparar(h, antes, refs, q)
        except ValueError:
            pass
        else:
            raise AssertionError(name)
    partial = copy.deepcopy(h)
    partial["trasplante"]["fuentes"][1]["mapa"]["truncado"] = True
    assert v4.contexto(partial, antes, catalog) is None
    incompatible = copy.deepcopy(h)
    incompatible["trasplante"]["fuentes"][1]["compatibilidad"] = [{"estado": "revisar_version"}]
    assert v4.contexto(incompatible, antes, catalog) is None
    changed_map = copy.deepcopy(h)
    changed_map["trasplante"]["fuentes"][1]["mapa"]["archivos"][0]["sha256"] = "f"*64
    try:
        v4.contexto(changed_map, antes, catalog)
    except ValueError:
        pass
    else:
        raise AssertionError("modified map accepted")
    corrupt = [*data[:1], (data[1][0], data[1][1] + b"x"), *data[2:]]
    try:
        await ex.ejecutar(h, antes, fuentes=corrupt, lote=True)
    except ValueError:
        pass
    else:
        raise AssertionError("modified archive accepted")
    blocked=[*data[:1],({**data[1][0],"seguridad":{"estado":"bloqueado"}},data[1][1]),*data[2:]]
    try:
        await ex.ejecutar(h,antes,fuentes=blocked,lote=True)
    except ValueError:pass
    else:raise AssertionError("blocked donor accepted")
    print("PASS forged reference, missing attribution, unauthorized file, invalid creation, incomplete map, dependency conflict and hash mismatch rejected")

    # A model may explicitly request the old reference-driven loop; no edit is
    # performed by V4 in this case.
    async def fragments(tarea, system, prompt, schema, max_tokens):
        assert schema == v4.Propuesta
        return schema(decision="fragmentos", motivo="Necesita mas contexto")
    with patch.object(ia, "estructurado", side_effect=fragments), patch.object(ex, "_ejecutar", return_value=(None, {"decision": "bloquear"}, "fixture")) as old:
        await ex.ejecutar(h, antes, fuentes=data, lote=True)
        assert old.await_count == 1
    print("PASS explicit fragment fallback")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="openmeld-v4-fixture-") as tmp:
        os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"), OPENFORGE_LOCAL="1", OPENFORGE_MOCK="1",
                          SUPABASE_URL="", SUPABASE_SERVICE_ROLE_KEY="")
        asyncio.run(run(Path(tmp)))
