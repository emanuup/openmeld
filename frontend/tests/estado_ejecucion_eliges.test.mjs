import test from "node:test";
import assert from "node:assert/strict";
import { eligesTecnicoCompletado } from "../src/lib/estadoEjecucionEliges.mjs";

const informe = (cobertura = {}) => ({
  estado: "completada",
  fecha: "2026-12-16T19:35:00Z",
  cobertura,
});
const revision = (cobertura = {}, validacion_ia = undefined) => ({
  estado: "completada",
  vigente: true,
  completada_en: "2026-12-16T19:36:00Z",
  informe: { ...informe(cobertura), ...(validacion_ia ? { validacion_ia } : {}) },
});

test("cierra las tres etapas aunque queden fuentes pendientes", () => {
  const guardada = revision({ total: 42, calificados: 15, concluyentes: 9, pendientes: 28 });
  assert.equal(eligesTecnicoCompletado(guardada, "esperando_aprobacion"), true);
});

test("cierra las tres etapas aunque existan bloqueos", () => {
  const guardada = revision({ total: 42, calificados: 15, concluyentes: 9, bloqueados: 2 });
  assert.equal(eligesTecnicoCompletado(guardada, "esperando_aprobacion"), true);
});

test("el contraste IA histórico revisar no condiciona el cierre técnico", () => {
  const guardada = revision(
    { total: 42, calificados: 15, concluyentes: 9, pendientes: 28, bloqueados: 2 },
    { estado: "historica", decision: "revisar" },
  );
  assert.equal(eligesTecnicoCompletado(guardada, "esperando_aprobacion"), true);
  assert.equal(guardada.informe.validacion_ia.estado, "historica");
  assert.equal(guardada.informe.validacion_ia.decision, "revisar");
});

test("no cierra si falta persistencia del informe o la revalidación no terminó", () => {
  const base = revision();
  assert.equal(eligesTecnicoCompletado({ ...base, informe: undefined }, "esperando_aprobacion"), false);
  assert.equal(eligesTecnicoCompletado({ ...base, completada_en: null }, "esperando_aprobacion"), false);
  assert.equal(eligesTecnicoCompletado({ ...base, vigente: false }, "esperando_aprobacion"), false);
  assert.equal(eligesTecnicoCompletado({ ...base, estado: "en_curso" }, "esperando_aprobacion"), false);
  assert.equal(eligesTecnicoCompletado({ ...base, informe: { ...base.informe, estado: "pendiente" } }, "esperando_aprobacion"), false);
  assert.equal(eligesTecnicoCompletado(base, "trabajando"), false);
});
