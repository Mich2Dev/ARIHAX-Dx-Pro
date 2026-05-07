"use client";

import { useState } from "react";
import { CheckCircle, Circle, Loader2, XCircle, ChevronDown, ChevronUp } from "lucide-react";

// ── Metadata de cada agente del ciclo de fusión ───────────────────────────────
const AGENT_META: Record<string, { label: string; phase: string; description: string }> = {
  fusion:       { label: "Ciclo de fusión diagnóstica",  phase: "Fusión",   description: "Orquesta el ciclo completo: preguntas adaptativas, scoring multi-rol, psicometría, IRR, síntesis bayesiana, RGC, contraste, TO-BE, BPMN lint y QA ejecutivo." },
  report:       { label: "Reporte ejecutivo",            phase: "Reporte",  description: "Transforma el ciclo de fusión en un reporte estructurado con secciones, exhibits y apéndices para revisión del consultor." },
  render:       { label: "Renderizado UTF-8",            phase: "Render",   description: "Genera el Markdown fuente con tabla de contenidos, verificaciones de calidad y manifesto de exportación DOCX/PDF con soporte Unicode." },
  export:       { label: "Exportación de entregables",   phase: "Export",   description: "Genera los archivos físicos: Markdown UTF-8, DOCX vía python-docx y PDF con renderizado Unicode-safe." },
  // Sub-agentes del ciclo de fusión
  adaptive_questions: { label: "Banco de preguntas adaptativas", phase: "Fusión", description: "Genera preguntas adaptativas por rol y dimensión basadas en el dominio y las hipótesis." },
  multi_role_scoring: { label: "Scoring multi-rol",              phase: "Fusión", description: "Calcula scores por pregunta, dimensión, rol, compuesto, percentil y delta_sigma." },
  psychometrics:      { label: "Psicometría",                    phase: "Fusión", description: "Calcula Alpha de Cronbach por dimensión y evalúa validez convergente/discriminante." },
  irr:                { label: "Confiabilidad inter-evaluador",  phase: "Fusión", description: "Calcula Krippendorff Alpha entre roles. Mínimo aceptable: α = 0.70." },
  bayesian:           { label: "Síntesis bayesiana",             phase: "Fusión", description: "Actualiza probabilidades de hipótesis con evidencia del scoring. Confirma/rechaza hipótesis." },
  rgc:                { label: "Construcción de hipótesis RGC",  phase: "Fusión", description: "Construye paquete de hipótesis desde papers y patentes relevantes." },
  deep_contrast:      { label: "Contraste literatura gris",      phase: "Fusión", description: "Contrasta hipótesis RGC con fuentes de literatura gris." },
  to_be:              { label: "Generación TO-BE",               phase: "Fusión", description: "Genera blueprint del proceso TO-BE gobernado." },
  bpmn_lint:          { label: "BPMN lint",                      phase: "Fusión", description: "Valida el modelo BPMN contra las 12 reglas de la política." },
  executive_qa:       { label: "QA ejecutivo",                   phase: "Fusión", description: "Evalúa calidad y preparación para publicación del diagnóstico." },
  intelligence:       { label: "Paquete de inteligencia",        phase: "Fusión", description: "Produce tesis ejecutiva, señales de riesgo, preguntas HIL y portafolio de iniciativas." },
};

const PHASE_COLORS: Record<string, { bg: string; text: string }> = {
  Fusión:  { bg: "rgba(86,98,75,0.1)",   text: "#56624b" },
  Reporte: { bg: "rgba(155,109,77,0.1)", text: "#9b6d4d" },
  Render:  { bg: "rgba(36,60,79,0.1)",   text: "#243c4f" },
  Export:  { bg: "rgba(23,23,23,0.08)",  text: "#706f69" },
};

// ── Snippet de output por agente ──────────────────────────────────────────────
function getSnippet(key: string, result: any): string | null {
  if (!result) return null;
  switch (key) {
    case "fusion": {
      const score = result.scoring?.overall_score;
      const hyps  = result.hypotheses?.filter((h: any) => h.supported).length ?? 0;
      return score != null ? `Score global: ${score}/100 · ${hyps} hipótesis confirmadas` : null;
    }
    case "report":
      return result.sections?.length ? `${result.sections.length} secciones generadas` : null;
    case "render":
      return result.size_bytes ? `Markdown: ${(result.size_bytes / 1024).toFixed(1)} KB` : null;
    case "export":
      return result.files?.length ? `${result.files.length} archivos exportados` : null;
    default:
      return null;
  }
}

// ── Stage row ─────────────────────────────────────────────────────────────────
function StageRow({ stageKey, outcome, result }: { stageKey: string; outcome?: string; result?: any }) {
  const [open, setOpen] = useState(false);
  const meta    = AGENT_META[stageKey] ?? { label: stageKey, phase: "—", description: "" };
  const snippet = getSnippet(stageKey, result);
  const status  = outcome === "PERMIT" ? "completed" : outcome ? "failed" : "pending";
  const phaseStyle = PHASE_COLORS[meta.phase] ?? PHASE_COLORS["Export"];

  return (
    <div style={{ borderRadius: "4px", background: status === "completed" ? "transparent" : "transparent" }}>
      <button
        onClick={() => (meta.description || snippet) && setOpen(o => !o)}
        style={{
          width: "100%", display: "flex", alignItems: "center", gap: "12px",
          padding: "10px 12px", textAlign: "left",
          cursor: (meta.description || snippet) ? "pointer" : "default",
          background: "transparent", border: "none",
        }}
      >
        {/* Icono */}
        {status === "completed"
          ? <CheckCircle size={15} style={{ color: "#56624b", flexShrink: 0 }} />
          : status === "failed"
          ? <XCircle size={15} style={{ color: "#8b3a3a", flexShrink: 0 }} />
          : <Circle size={15} style={{ color: "rgba(23,23,23,0.2)", flexShrink: 0 }} />
        }

        {/* Label */}
        <span style={{
          flex: 1, fontSize: "13px",
          color: status === "completed" ? "#171717" : status === "failed" ? "#8b3a3a" : "#c0bdb6",
          fontWeight: status === "completed" ? 500 : 400,
        }}>
          {meta.label}
        </span>

        {/* Phase badge */}
        {status !== "pending" && (
          <span style={{
            fontSize: "10px", fontFamily: "IBM Plex Mono, monospace", fontWeight: 500,
            padding: "2px 6px", flexShrink: 0,
            background: phaseStyle.bg, color: phaseStyle.text,
          }}>
            {meta.phase}
          </span>
        )}

        {/* Outcome badge */}
        {outcome && (
          <span style={{
            fontSize: "10px", fontFamily: "IBM Plex Mono, monospace",
            color: outcome === "PERMIT" ? "#56624b" : "#8b3a3a",
            flexShrink: 0,
          }}>
            {outcome}
          </span>
        )}

        {/* Expand */}
        {(meta.description || snippet) && status !== "pending" && (
          open
            ? <ChevronUp size={12} style={{ color: "rgba(23,23,23,0.3)", flexShrink: 0 }} />
            : <ChevronDown size={12} style={{ color: "rgba(23,23,23,0.3)", flexShrink: 0 }} />
        )}
      </button>

      {open && (
        <div style={{ padding: "0 12px 12px 40px", display: "grid", gap: "6px" }}>
          {meta.description && (
            <p style={{ margin: 0, fontSize: "12px", color: "#706f69", lineHeight: 1.5 }}>
              {meta.description}
            </p>
          )}
          {snippet && (
            <p style={{ margin: 0, fontSize: "12px", fontWeight: 500, color: "#56624b", fontFamily: "IBM Plex Mono, monospace" }}>
              {snippet}
            </p>
          )}
        </div>
      )}
    </div>
  );
}

// ── Componente principal ──────────────────────────────────────────────────────
export function ProFusionPipeline({ caseData }: { caseData: any }) {
  const stages = [
    { key: "fusion", result: caseData.fusion_result },
    { key: "report", result: caseData.report_result },
    { key: "render", result: caseData.render_result },
    { key: "export", result: caseData.export_result },
  ];

  const completed = stages.filter(s => s.result?.outcome === "PERMIT").length;
  const pct = Math.round((completed / stages.length) * 100);
  const isRunning = caseData.case_status === "running";

  return (
    <div style={{ background: "rgba(244,241,234,0.96)", border: "1px solid rgba(23,23,23,0.14)", padding: "24px" }}>
      {/* Header */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "16px" }}>
        <h3 style={{ margin: 0, fontSize: "12px", fontFamily: "IBM Plex Mono, monospace", fontWeight: 500, color: "#222522" }}>
          CICLO DE FUSIÓN DIAGNÓSTICA
        </h3>
        <span style={{ fontSize: "11px", fontFamily: "IBM Plex Mono, monospace", color: "#706f69" }}>
          {completed}/{stages.length} etapas
        </span>
      </div>

      {/* Barra de progreso */}
      <div style={{ width: "100%", height: "4px", background: "rgba(23,23,23,0.1)", marginBottom: "20px" }}>
        <div style={{
          height: "4px", background: "#56624b",
          width: `${pct}%`, transition: "width 0.7s ease",
        }} />
      </div>

      {/* Ejecutando */}
      {isRunning && (
        <div style={{
          display: "flex", alignItems: "center", gap: "10px",
          padding: "10px 14px", marginBottom: "16px",
          background: "rgba(36,60,79,0.08)", border: "1px solid rgba(36,60,79,0.2)",
        }}>
          <Loader2 size={14} style={{ color: "#243c4f", animation: "spin 1s linear infinite" }} />
          <p style={{ margin: 0, fontSize: "12px", fontFamily: "IBM Plex Mono, monospace", color: "#243c4f", fontWeight: 500 }}>
            Ejecutando ciclo gobernado…
          </p>
        </div>
      )}

      {/* Etapas */}
      <div style={{ display: "grid", gap: "2px" }}>
        {stages.map(s => (
          <StageRow
            key={s.key}
            stageKey={s.key}
            outcome={s.result?.outcome}
            result={s.result}
          />
        ))}
      </div>

      <p style={{ margin: "16px 0 0", fontSize: "10px", color: "rgba(23,23,23,0.3)", textAlign: "center", fontFamily: "IBM Plex Mono, monospace" }}>
        Haz clic en una etapa completada para ver qué produjo
      </p>
    </div>
  );
}
