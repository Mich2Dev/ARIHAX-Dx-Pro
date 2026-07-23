"use client";

/**
 * CaseWorkspace — estudio del caso (vistas, no cola hacia un PDF).
 *
 * Núcleo Dx: Encargo · Fenómeno · Resolución
 * Soporte: Campo · Síntesis · Sello
 * Explorar: Mapa · Documentos
 */

import { Fragment, useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import Link from "next/link";
import {
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronUp,
  Copy,
  Cpu,
  Loader2,
  Send,
  ShieldCheck,
  CheckCircle,
  X,
  Map,
  AlertTriangle,
  FileText,
} from "lucide-react";
import { formatDate } from "@/lib/utils";
import { PRO_STATUS_COLOR, PRO_STATUS_LABEL } from "@/config/theme";
import { ProPhenomenonPanel } from "@/components/features/pro/ProPhenomenonPanel";
import { CaseDecisionBrainLazy } from "@/components/features/pro/CaseDecisionBrainLazy";
import { ProFusionPipeline } from "@/components/features/pro/ProFusionPipeline";
import {
  ProGovernancePanel,
  ProExecutionMetrics,
} from "@/components/features/pro/ProResultsPanel";
import { SurveyAuditPanel } from "@/components/features/diagnostics/SurveyAuditPanel";
import { explainDesignStage } from "@/lib/case-decision-graph";
import { apiPro } from "@/lib/api-pro";
import { useDownloadProCase, humanizeApiDetail } from "@/hooks/useDownload";
import axios from "axios";

export type WorkspaceSection =
  | "encargo"
  | "metodo"
  | "resolucion"
  | "campo"
  | "sintesis"
  | "sello"
  | "docs"
  | "mapa";

const STATUS_COLOR = PRO_STATUS_COLOR;
const STATUS_LABEL = PRO_STATUS_LABEL;

type SectionDef = {
  id: WorkspaceSection;
  n: string;
  label: string;
  hint: string;
  /** Núcleo Dx (Fenómeno / Resolución) vs soporte operativo */
  role?: "core" | "support";
};

/**
 * Barra Dx: el centro es nombrar + resolver.
 * Campo / Síntesis / Sello son soporte de evidencia y firma — no el show.
 */
const WORK_VIEWS: SectionDef[] = [
  { id: "encargo", n: "01", label: "Encargo", hint: "Dolor" },
  { id: "metodo", n: "02", label: "Fenómeno", hint: "Nombrar", role: "core" },
  { id: "resolucion", n: "03", label: "Resolución", hint: "TRIZ · motor", role: "core" },
  { id: "campo", n: "04", label: "Campo", hint: "Prueba", role: "support" },
  { id: "sintesis", n: "05", label: "Síntesis", hint: "Hallazgos", role: "support" },
  { id: "sello", n: "06", label: "Sello", hint: "Firma", role: "support" },
];

/** Vistas de exploración — demuestran el sistema, no “cierran” el caso. */
const EXPLORE_VIEWS: SectionDef[] = [
  { id: "mapa", n: "◉", label: "Mapa", hint: "Arquitectura" },
  { id: "docs", n: "◇", label: "Documentos", hint: "Paquete" },
];

type Props = {
  caseId: string;
  caseData: any;
  isFetching?: boolean;
  reviewComment: string;
  onReviewComment: (v: string) => void;
  onAnalyze: () => void;
  analyzing: boolean;
  onRun: () => void;
  runningDiag: boolean;
  onRecover: () => void;
  recovering: boolean;
  onApprove: (action: "approve" | "reject") => void;
  approving: boolean;
  approveError?: boolean;
  onRefresh: () => void;
};

function inferSection(c: any): WorkspaceSection {
  const st = c.case_status;
  // Máquina de estados → vista activa (siempre hacia adelante).
  if (st === "approved" || st === "published") return "docs";
  if (st === "review_pending" || st === "rejected") return "sello";
  if (st === "running" || st === "synthesis_failed" || c.failure?.phase === "synthesis") return "sintesis";
  if (st === "survey_open" || c.survey?.status === "open") return "campo";
  if (
    st === "designing"
    || st === "design_recovering"
    || st === "design_failed"
    || st === "naming"
    || st === "naming_failed"
    || c.survey?.status === "designing"
    || c.phenomenon?.status === "running"
    || c.failure?.phase === "design"
  ) {
    return "metodo";
  }
  if (st === "error") return (c.survey?.question_count ?? 0) > 0 ? "sintesis" : "metodo";
  return "encargo";
}

function isDesigning(c: any): boolean {
  if (c.case_status === "naming" || c.case_status === "naming_failed") return false;
  return (
    c.case_status === "designing"
    || c.case_status === "design_recovering"
    || c.survey?.status === "designing"
  );
}

function isNaming(c: any): boolean {
  return (
    c.case_status === "naming"
    || c.phenomenon?.status === "running"
  );
}

function phenomenonReady(c: any): boolean {
  return Boolean(
    c.phenomenon?.summary?.phenomenon_named
    || c.phenomenon?.named_phenomenon
    || c.phenomenon?.convergence?.phenomenon_named
  );
}

function resolutionReady(c: any): boolean {
  const s = c.phenomenon?.summary || {};
  const ctr = c.phenomenon?.contradiction || {};
  return Boolean(
    s.resolution_motor
    || ctr.motor_name
    || ctr.technical
    || ctr.physical
  );
}

function instrumentReady(c: any): boolean {
  const st = c.case_status;
  // Campo solo tras naming: survey_open implica fenómeno nombrado en el flujo nuevo.
  if (["naming", "naming_failed", "designing", "design_recovering", "design_failed"].includes(st)) {
    return false;
  }
  return (
    ["survey_open", "running", "review_pending", "approved", "published", "rejected", "synthesis_failed"].includes(st)
    || c.survey?.status === "open"
  );
}

function sectionDone(id: WorkspaceSection, c: any): boolean {
  const st = c.case_status;
  switch (id) {
    case "encargo":
      return Boolean(c.client_name);
    case "metodo":
      return phenomenonReady(c);
    case "resolucion":
      return resolutionReady(c);
    case "campo":
      return ["running", "review_pending", "approved", "published", "rejected", "synthesis_failed"].includes(st)
        || (c.survey?.responses_count ?? 0) > 0;
    case "sintesis":
      return ["review_pending", "approved", "published"].includes(st);
    case "sello":
      return ["approved", "published"].includes(st);
    case "docs":
      // Solo post-sello — no “Listo” en review_pending
      return ["approved", "published"].includes(st);
    case "mapa":
      return phenomenonReady(c) || instrumentReady(c) || (c.survey?.responses_count ?? 0) > 0;
    default:
      return false;
  }
}

function isSealed(c: any): boolean {
  return ["approved", "published"].includes(c.case_status);
}

function sectionUnlocked(id: WorkspaceSection, c: any): boolean {
  const st = c.case_status;
  // Caso sellado = auditoría: nada queda “Cerrado” por gates de flujo.
  if (isSealed(c)) return true;
  if (id === "encargo" || id === "mapa" || id === "docs") return true;
  if (id === "metodo") return Boolean(c.client_name);
  if (id === "resolucion") return phenomenonReady(c) || isNaming(c) || st === "naming_failed";
  if (id === "campo") return instrumentReady(c) && phenomenonReady(c);
  if (id === "sintesis") {
    return (c.survey?.responses_count ?? 0) > 0
      || ["running", "review_pending", "approved", "published", "rejected", "synthesis_failed"].includes(st);
  }
  if (id === "sello") {
    return ["review_pending", "approved", "published", "rejected"].includes(st);
  }
  return true;
}

/** Sellado sin Φ/motor: el paso no está cerrado — falta el núcleo en el registro. */
function sectionGap(id: WorkspaceSection, c: any): boolean {
  if (!isSealed(c) || sectionDone(id, c)) return false;
  return id === "metodo" || id === "resolucion";
}

function flowGuide(c: any): { step: string; title: string; action: string; target: WorkspaceSection } {
  const st = c.case_status;
  const responses = c.survey?.responses_count ?? 0;
  const min = c.survey?.min_responses ?? 1;

  if (st === "design_recovering") {
    return {
      step: "02",
      title: "Fenómeno — recuperando instrumento",
      action: "Se redesplega G01–G09 y luego se nombra el fenómeno. Espere; no cree otro caso.",
      target: "metodo",
    };
  }
  if (isDesigning(c) && !isNaming(c) && st !== "naming" && st !== "naming_failed") {
    return {
      step: "02",
      title: "Fenómeno — preparando naming",
      action: "Instrumento G01–G09 en curso. Después el sistema nombra el fenómeno solo.",
      target: "metodo",
    };
  }
  if (st === "naming" || isNaming(c)) {
    return {
      step: "02",
      title: "Fenómeno — nombrando",
      action: "Epojé → 7 puntas → nombre. Luego Resolución (TRIZ · motor). Campo no abre antes.",
      target: "metodo",
    };
  }
  if (st === "naming_failed") {
    return {
      step: "02",
      title: "Fenómeno detenido",
      action: "Reintentá el análisis. Sin nombre no hay Resolución ni Campo.",
      target: "metodo",
    };
  }
  if (st === "design_failed" || (st === "error" && (c.survey?.question_count ?? 0) === 0)) {
    return {
      step: "02",
      title: "Fenómeno — arquitectura detenida",
      action: "Pulse «Recuperar arquitectura». Mismo caso y token; reinicia G01–G09 + naming.",
      target: "metodo",
    };
  }
  if (st === "survey_open" && responses < min) {
    if (phenomenonReady(c) && !resolutionReady(c)) {
      return {
        step: "03",
        title: "Resolución — TRIZ y motor",
        action: "Revisá contradicción y motor antes de pedir evidencia en Campo.",
        target: "resolucion",
      };
    }
    return {
      step: "04",
      title: "Campo — probar el motor",
      action: `La encuesta prueba o mata la resolución (${responses}/${min}). Al mínimo, síntesis sola.`,
      target: "campo",
    };
  }
  if (st === "survey_open" && responses >= min) {
    return {
      step: "05",
      title: "Campo listo → Síntesis",
      action: "Mínimo alcanzado. La síntesis arranca automáticamente.",
      target: "sintesis",
    };
  }
  if (st === "running") {
    return {
      step: "04",
      title: "Síntesis en curso",
      action: "Espere. G10–G14 consolidan hallazgos solos.",
      target: "sintesis",
    };
  }
  if (st === "synthesis_failed") {
    return {
      step: "04",
      title: "Síntesis detenida",
      action: "Pulse «Reanudar síntesis». Se conservan las respuestas de Campo.",
      target: "sintesis",
    };
  }
  if (st === "review_pending") {
    return {
      step: "05",
      title: "Sello — decisión humana",
      action: "Revise y apruebe o rechace. Es la única decisión obligatoria del consultor.",
      target: "sello",
    };
  }
  if (st === "rejected") {
    return {
      step: "05",
      title: "Sello — diagnóstico rechazado",
      action: "Revise las observaciones. El caso queda en Sello; no vuelva a Encargo a reinventar el flujo.",
      target: "sello",
    };
  }
  if (["approved", "published"].includes(st)) {
    return {
      step: "06",
      title: "Ciclo sellado — paquete listo",
      action: "Bajá 1·DX, 2·Ejecutivo, 3·Técnico y MEP en Documentos. El Mapa queda para auditar el recorrido.",
      target: "docs",
    };
  }
  return {
    step: "01",
    title: "Encargo",
    action: c.next_step || "Revise el material del caso y continúe.",
    target: "encargo",
  };
}

function hasSynthesisStages(c: any): boolean {
  const stages = (c.stages ?? c.pipeline_stages ?? []) as Array<{ tool_name?: string; status?: string }>;
  const analysis = new Set([
    "g10a_scoring", "g10b_psicometria", "g11a_bayesiano", "g11b_nlp",
    "irr_calculator", "scoring_engine", "g12_hallazgos", "g13_redactor", "g14_qa_control",
  ]);
  return stages.some((s) => s.tool_name && analysis.has(s.tool_name) && s.status && s.status !== "pending");
}

function hypList(c: any): any[] {
  const p = c.input_payload || {};
  return (
    p.paquete_hipotesis ||
    p.hypothesis_pack ||
    p.scope?.hypothesis_pack ||
    []
  ).slice(0, 8);
}

function PrimaryCta({
  c,
  analyzing,
  runningDiag,
  approving,
  onRun,
  onRecover,
  recovering,
  onShareSurvey,
  onGo,
}: {
  c: any;
  analyzing: boolean;
  runningDiag: boolean;
  approving: boolean;
  onAnalyze: () => void;
  onRun: () => void;
  onRecover: () => void;
  recovering: boolean;
  onShareSurvey: () => void;
  onGo: (s: WorkspaceSection) => void;
}) {
  const st = c.case_status;
  const phenRunning = c.phenomenon?.status === "running" || analyzing;
  const surveyOpen = c.survey?.status === "open";
  const responses = c.survey?.responses_count ?? 0;
  const min = c.survey?.min_responses ?? 1;
  const busy = analyzing || runningDiag || recovering || approving || st === "running"
    || st === "design_recovering" || phenRunning;

  if (st === "review_pending") {
    return (
      <button type="button" onClick={() => onGo("sello")} style={ctaPrimary}>
        <ShieldCheck size={14} /> Abrir sello
      </button>
    );
  }
  if (st === "rejected") {
    return (
      <button type="button" onClick={() => onGo("sello")} style={ctaPrimary}>
        <ShieldCheck size={14} /> Ver rechazo
      </button>
    );
  }
  if (st === "running") {
    return (
      <button type="button" onClick={() => onGo("sintesis")} style={ctaGhost} disabled>
        <Loader2 size={14} style={{ animation: "spin 1s linear infinite" }} /> Sintetizando…
      </button>
    );
  }
  if (st === "design_recovering" || isDesigning(c)) {
    return (
      <button type="button" onClick={() => onGo("metodo")} style={ctaGhost} disabled>
        <Loader2 size={14} style={{ animation: "spin 1s linear infinite" }} />
        {st === "design_recovering" ? "Recuperando arquitectura…" : "Diseñando instrumento…"}
      </button>
    );
  }
  if (st === "design_failed" || (st === "error" && (c.survey?.question_count ?? 0) === 0)) {
    return (
      <button type="button" onClick={onRecover} disabled={busy} style={ctaPrimary}>
        {recovering ? <Loader2 size={14} style={{ animation: "spin 1s linear infinite" }} /> : <Cpu size={14} />}
        Recuperar arquitectura
      </button>
    );
  }
  if (st === "synthesis_failed") {
    return (
      <button type="button" onClick={onRun} disabled={busy} style={ctaPrimary}>
        {runningDiag ? <Loader2 size={14} style={{ animation: "spin 1s linear infinite" }} /> : <Cpu size={14} />}
        Reanudar síntesis
      </button>
    );
  }
  if (st === "survey_open" && surveyOpen) {
    if (responses <= 0) {
      return (
        <button type="button" onClick={onShareSurvey} style={ctaPrimary}>
          <Copy size={14} /> Abrir / compartir encuesta
        </button>
      );
    }
    if (responses < min) {
      return (
        <button type="button" onClick={() => onGo("campo")} style={ctaGhost}>
          <Send size={14} /> Campo {responses}/{min}
        </button>
      );
    }
    return (
      <button type="button" onClick={() => onGo("sintesis")} style={ctaGhost} disabled>
        <Loader2 size={14} style={{ animation: "spin 1s linear infinite" }} /> Síntesis automática…
      </button>
    );
  }
  if (["approved", "published"].includes(st)) {
    return (
      <button type="button" onClick={() => onGo("docs")} style={ctaPrimary}>
        <FileText size={14} /> Ver documentos
      </button>
    );
  }
  if (st === "error") {
    return (
      <button
        type="button"
        onClick={() => ((c.survey?.responses_count ?? 0) > 0 ? onRun() : onRecover())}
        disabled={busy}
        style={ctaPrimary}
      >
        {runningDiag || recovering ? <Loader2 size={14} style={{ animation: "spin 1s linear infinite" }} /> : <Cpu size={14} />}
        {(c.survey?.responses_count ?? 0) > 0 ? "Reanudar síntesis" : "Recuperar arquitectura"}
      </button>
    );
  }
  return (
    <button type="button" onClick={() => onGo("metodo")} style={ctaPrimary}>
      Continuar
    </button>
  );
}

const ctaPrimary: CSSProperties = {
  display: "inline-flex",
  alignItems: "center",
  gap: 8,
  minHeight: 42,
  padding: "0 18px",
  background: "#171717",
  color: "#f4f1ea",
  border: "none",
  fontSize: 12,
  fontFamily: "IBM Plex Mono, monospace",
  fontWeight: 600,
  letterSpacing: "0.06em",
  cursor: "pointer",
};

const ctaGhost: CSSProperties = {
  ...ctaPrimary,
  background: "transparent",
  color: "#706f69",
  border: "1px solid rgba(23,23,23,0.14)",
  cursor: "default",
};

export function CaseWorkspace(props: Props) {
  const {
    caseId,
    caseData: c,
    isFetching,
    reviewComment,
    onReviewComment,
    onAnalyze,
    analyzing,
    onRun,
    runningDiag,
    onRecover,
    recovering,
    onApprove,
    approving,
    approveError,
    onRefresh,
  } = props;

  const [section, setSection] = useState<WorkspaceSection>(() => inferSection(c));
  const [copied, setCopied] = useState(false);
  const lastStatusRef = useRef<string>(c.case_status);
  const guide = useMemo(() => flowGuide(c), [c]);

  // Solo saltar de vista cuando cambia la fase del caso — no en cada poll.
  useEffect(() => {
    if (lastStatusRef.current === c.case_status) return;
    lastStatusRef.current = c.case_status;
    setSection(inferSection(c));
  }, [c.case_status, c]);

  const goSection = (id: WorkspaceSection) => {
    if (!sectionUnlocked(id, c)) {
      setSection(guide.target);
      return;
    }
    setSection(id);
  };

  const statusColor = STATUS_COLOR[c.case_status] ?? "#706f69";
  const hyps = useMemo(() => hypList(c), [c]);
  const payload = c.input_payload || {};
  // Al crear el caso, `extra` se aplana en el root de input_payload (no queda anidado).
  const extra = { ...(payload.extra || {}), ...payload };
  const symptom = payload.symptom || extra.symptom || "";
  const isDone = ["review_pending", "approved", "published"].includes(c.case_status);
  const canApprove = c.case_status === "review_pending";
  const surveyUrl =
    typeof window !== "undefined" && c.survey?.token
      ? `${window.location.origin}/survey/pro/${c.survey.token}`
      : c.survey?.token
        ? `/survey/pro/${c.survey.token}`
        : "";

  async function copySurvey() {
    if (!surveyUrl) return;
    try {
      await navigator.clipboard.writeText(surveyUrl);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      window.alert(surveyUrl);
    }
  }

  return (
    <div style={{ fontFamily: "Manrope, sans-serif", paddingBottom: 48 }}>
      <style>{`
        .cw-journey {
          position: sticky; top: 0; z-index: 20;
          margin: 14px -4px 0;
          padding: 0 4px 12px;
          background: linear-gradient(180deg, rgba(244,241,234,0.98) 70%, rgba(244,241,234,0.88));
          backdrop-filter: blur(10px);
          border-bottom: 1px solid rgba(23,23,23,0.1);
        }
        .cw-guide {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 10px 16px;
          padding: 12px 14px;
          background: #fff;
          border: 1px solid rgba(23,23,23,0.1);
          border-left: 3px solid #56624b;
        }
        .cw-guide-kicker {
          margin: 0;
          font-size: 10px;
          font-family: "IBM Plex Mono", monospace;
          letter-spacing: 0.1em;
          color: #56624b;
          text-transform: uppercase;
        }
        .cw-guide-title {
          margin: 4px 0 0;
          font-size: 16px;
          font-weight: 600;
          color: #171717;
          line-height: 1.25;
        }
        .cw-guide-action {
          margin: 4px 0 0;
          font-size: 13px;
          color: #54534d;
          line-height: 1.4;
          max-width: 54ch;
        }
        .cw-steps {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          gap: 6px;
          margin-top: 10px;
        }
        .cw-step {
          appearance: none;
          -webkit-appearance: none;
          display: inline-flex;
          align-items: center;
          gap: 7px;
          padding: 7px 11px;
          border: 1px solid rgba(23,23,23,0.12);
          border-radius: 0;
          background: rgba(255,255,255,0.75);
          color: #171717;
          font-family: "IBM Plex Mono", monospace;
          font-size: 12px;
          font-weight: 500;
          letter-spacing: 0.01em;
          cursor: pointer;
          box-shadow: none;
          transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
        }
        .cw-step:hover:not(:disabled) {
          border-color: rgba(23,23,23,0.28);
          background: #fff;
        }
        .cw-step.is-done {
          background: rgba(86,98,75,0.08);
          border-color: rgba(86,98,75,0.28);
          color: #3f4a3a;
        }
        .cw-step.is-active {
          background: #171717;
          border-color: #171717;
          color: #f4f1ea;
        }
        .cw-step.is-focus:not(.is-active) {
          border-color: #56624b;
          box-shadow: inset 0 0 0 1px rgba(86,98,75,0.35);
        }
        .cw-step.is-gap {
          border-color: rgba(155,109,77,0.5);
          color: #9b6d4d;
        }
        .cw-step.is-locked {
          opacity: 0.4;
          cursor: not-allowed;
        }
        .cw-step-mark {
          width: 16px;
          height: 16px;
          display: grid;
          place-items: center;
          font-size: 9px;
          border: 1px solid currentColor;
          opacity: 0.85;
          flex-shrink: 0;
        }
        .cw-step.is-done .cw-step-mark,
        .cw-step.is-active .cw-step-mark {
          background: currentColor;
          color: inherit;
          border-color: transparent;
        }
        .cw-step.is-done .cw-step-mark { color: #56624b; background: #56624b; }
        .cw-step.is-done .cw-step-mark svg { color: #f4f1ea; }
        .cw-step.is-active .cw-step-mark { background: rgba(244,241,234,0.2); color: #f4f1ea; border-color: rgba(244,241,234,0.35); }
        .cw-step-sep {
          width: 1px;
          height: 18px;
          background: rgba(23,23,23,0.14);
          margin: 0 2px;
          flex-shrink: 0;
        }
        .cw-stage {
          margin-top: 28px;
          display: grid;
          grid-template-columns: minmax(0, 1.05fr) minmax(320px, 0.95fr);
          gap: 20px;
          align-items: start;
        }
        .cw-stage.is-mapa {
          grid-template-columns: 1fr;
        }
        .cw-panel {
          min-width: 0;
          animation: cwIn 0.28s ease;
        }
        .cw-brain-dock {
          position: sticky;
          top: 88px;
          min-width: 0;
          animation: cwBrainIn 0.55s ease;
        }
        .cw-stage.is-mapa .cw-brain-dock {
          position: relative;
          top: auto;
        }
        @keyframes cwIn {
          from { opacity: 0; transform: translateY(6px); }
          to { opacity: 1; transform: none; }
        }
        @keyframes cwBrainIn {
          from { opacity: 0; transform: translateX(10px) scale(0.985); }
          to { opacity: 1; transform: none; }
        }
        @media (max-width: 1100px) {
          .cw-stage {
            grid-template-columns: 1fr;
          }
          .cw-brain-dock {
            position: relative;
            top: auto;
            order: -1;
          }
          .cw-stage.is-mapa .cw-brain-dock { order: 0; }
        }
        @media (max-width: 860px) {
          .cw-head { flex-direction: column; align-items: stretch !important; }
          .cw-head-actions { justify-content: flex-start !important; }
          .cw-encargo-grid { grid-template-columns: 1fr !important; }
          .cw-campo-stats { grid-template-columns: 1fr 1fr 1fr !important; }
          .cw-sello-grid { grid-template-columns: 1fr !important; }
          .cw-evidence-row { grid-template-columns: 1fr 1fr !important; }
          .cw-step-sep { display: none; }
        }
        @media (max-width: 520px) {
          .cw-campo-stats { grid-template-columns: 1fr 1fr !important; }
          .cw-guide { padding: 11px 12px; }
          .cw-guide-title { font-size: 15px; }
        }
      `}</style>

      {/* ── Header del caso ─────────────────────────────────────────────── */}
      <div
        className="cw-head"
        style={{
          display: "flex",
          alignItems: "flex-start",
          justifyContent: "space-between",
          gap: 20,
          paddingBottom: 18,
          borderBottom: "1px solid rgba(23,23,23,0.1)",
        }}
      >
        <div style={{ minWidth: 0, flex: 1 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            <Link
              href="/dashboard-pro"
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 4,
                color: "#706f69",
                fontSize: 11,
                fontFamily: "IBM Plex Mono, monospace",
                textDecoration: "none",
              }}
            >
              <ChevronLeft size={12} /> Casos
            </Link>
            <span style={{ color: "rgba(23,23,23,0.2)" }}>·</span>
            <span style={{ fontSize: 11, fontFamily: "IBM Plex Mono, monospace", color: "#56624b" }}>
              {c.case_id ?? caseId}
            </span>
          </div>
          <h1
            style={{
              margin: "10px 0 0",
              fontFamily: "Cormorant Garamond, Georgia, serif",
              fontWeight: 500,
              fontSize: "clamp(32px, 5vw, 48px)",
              lineHeight: 0.95,
              color: "#171717",
            }}
          >
            {c.client_name}
          </h1>
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginTop: 12, flexWrap: "wrap" }}>
            <span
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 6,
                padding: "4px 10px",
                fontSize: 11,
                fontFamily: "IBM Plex Mono, monospace",
                background: `${statusColor}14`,
                color: statusColor,
                border: `1px solid ${statusColor}35`,
              }}
            >
              {(["running", "design_recovering"].includes(c.case_status) || c.phenomenon?.status === "running") && (
                <Loader2 size={10} style={{ animation: "spin 1s linear infinite" }} />
              )}
              {STATUS_LABEL[c.case_status] ?? c.case_status}
            </span>
            <span style={{ fontSize: 12, color: "#706f69" }}>{c.domain}</span>
            <span style={{ fontSize: 12, color: "#9ca3af" }}>{formatDate(c.created_at)}</span>
          </div>
        </div>

        <div className="cw-head-actions" style={{ display: "flex", gap: 8, flexShrink: 0, flexWrap: "wrap", justifyContent: "flex-end" }}>
          <PrimaryCta
            c={c}
            analyzing={analyzing}
            runningDiag={runningDiag}
            approving={approving}
            onAnalyze={onAnalyze}
            onRun={onRun}
            onRecover={onRecover}
            recovering={recovering}
            onShareSurvey={() => {
              goSection("campo");
              void copySurvey();
            }}
            onGo={goSection}
          />
        </div>
      </div>

      {["error", "design_failed", "synthesis_failed"].includes(c.case_status) && c.pipeline_error && (
        <div
          style={{
            marginTop: 16,
            padding: "14px 16px",
            borderLeft: "3px solid #8b3a3a",
            background: "rgba(139,58,58,0.06)",
            border: "1px solid rgba(139,58,58,0.25)",
          }}
        >
          <p style={{ margin: 0, fontSize: 12, fontWeight: 600, color: "#8b3a3a", display: "flex", gap: 8, alignItems: "center" }}>
            <AlertTriangle size={14} /> {c.failure?.phase === "design" ? "Arquitectura detenida" : "Pipeline detenido"}
          </p>
          <p
            style={{
              margin: "8px 0 0",
              fontSize: 12,
              color: "#706f69",
              fontFamily: "IBM Plex Mono, monospace",
              whiteSpace: "pre-wrap",
              wordBreak: "break-word",
            }}
          >
            {c.pipeline_error}
          </p>
        </div>
      )}

      {/* ── Guía + recorrido (una sola pieza, sin scroll horizontal) ── */}
      <div className="cw-journey">
        <div className="cw-guide">
          <div style={{ flex: "1 1 240px", minWidth: 0 }}>
            <p className="cw-guide-kicker">
              {section === guide.target ? "Estás aquí" : "Siguiente"} · Paso {guide.step}
            </p>
            <p className="cw-guide-title">{guide.title}</p>
            <p className="cw-guide-action">{guide.action}</p>
          </div>
          {section !== guide.target ? (
            <button
              type="button"
              onClick={() => goSection(guide.target)}
              style={{ ...ctaPrimary, marginTop: 0, minHeight: 36, padding: "0 14px", flex: "0 0 auto" }}
            >
              Ir a {[...WORK_VIEWS, ...EXPLORE_VIEWS].find((v) => v.id === guide.target)?.label ?? "continuar"} →
            </button>
          ) : null}
        </div>

        <nav className="cw-steps" aria-label="Recorrido del caso">
          {WORK_VIEWS.map((s, i) => (
            <Fragment key={s.id}>
              {i === 1 || i === 3 ? <span className="cw-step-sep" aria-hidden /> : null}
              <StepChip
                s={s}
                active={section === s.id}
                done={sectionDone(s.id, c)}
                locked={!sectionUnlocked(s.id, c)}
                gap={sectionGap(s.id, c)}
                isFocus={guide.target === s.id}
                onClick={() => goSection(s.id)}
              />
            </Fragment>
          ))}
          <span className="cw-step-sep" aria-hidden />
          {EXPLORE_VIEWS.map((s) => (
            <StepChip
              key={s.id}
              s={s}
              active={section === s.id}
              done={sectionDone(s.id, c)}
              locked={!sectionUnlocked(s.id, c)}
              isFocus={guide.target === s.id}
              onClick={() => goSection(s.id)}
            />
          ))}
        </nav>
      </div>

      {/* ── Contenido + mapa persistente ── */}
      <div className={`cw-stage${section === "mapa" ? " is-mapa" : ""}`}>
        <div className="cw-panel" key={section}>
          {section === "encargo" && (
            <EncargoSection
              c={c}
              symptom={symptom}
              hyps={hyps}
              extra={extra}
              continueLabel={
                guide.target === "docs"
                  ? "Ir a Documentos"
                  : guide.target === "campo"
                    ? "Ir a Campo"
                    : guide.target === "resolucion"
                      ? "Ir a Resolución"
                      : guide.target === "sello"
                        ? "Ir a Sello"
                        : guide.target === "sintesis"
                          ? "Ir a Síntesis"
                          : guide.target === "metodo"
                            ? "Ir a Fenómeno"
                            : "Continuar"
              }
              onContinue={() => goSection(guide.target)}
            />
          )}

          {section === "metodo" && (
            <div>
              {!instrumentReady(c) ? (
                <>
                  <SectionIntro
                    kicker={
                      c.case_status === "naming_failed" || c.case_status === "design_failed"
                        ? "Paso 02 · detenido"
                        : isNaming(c)
                          ? "Paso 02 · nombrando"
                          : "Paso 02 · en curso"
                    }
                    title="Fenómeno"
                    body={
                      c.case_status === "naming_failed"
                        ? "Sin fenómeno nombrado no hay Dx. Reintentá el análisis — Campo permanece cerrado."
                        : isNaming(c)
                          ? "El sistema nombra el fenómeno solo: epojé → 7 puntas → TRIZ → kill critic. Campo abre al terminar."
                          : c.case_status === "design_recovering"
                            ? "Recuperando instrumento; después corre el naming automático."
                            : "Primero el instrumento (G01–G09). Después naming automático del fenómeno (obligatorio)."
                    }
                  />
                  {(isDesigning(c) || c.case_status === "design_failed" || isNaming(c)) && (
                    <DesignProgressPanel c={c} />
                  )}
                  {(c.case_status === "design_failed" || (c.case_status === "error" && (c.survey?.question_count ?? 0) === 0)) && (
                    <button
                      type="button"
                      onClick={onRecover}
                      disabled={recovering}
                      style={{ ...ctaPrimary, marginTop: 16 }}
                    >
                      {recovering ? <Loader2 size={14} style={{ animation: "spin 1s linear infinite" }} /> : <Cpu size={14} />}
                      Recuperar arquitectura
                    </button>
                  )}
                  {(isNaming(c) || c.case_status === "naming_failed") && (
                    <>
                      <p style={{ margin: "20px 0 10px", fontSize: 11, fontFamily: "IBM Plex Mono, monospace", color: "#243c4f", letterSpacing: "0.06em" }}>
                        NÚCLEO DX · OBLIGATORIO ANTES DE CAMPO
                      </p>
                      <ProPhenomenonPanel
                        phenomenon={c.phenomenon}
                        caseId={caseId}
                        analyzing={analyzing || isNaming(c)}
                        onAnalyze={c.case_status === "naming_failed" ? onAnalyze : undefined}
                        required
                        focus="naming"
                      />
                    </>
                  )}
                </>
              ) : (
                <>
                  <SectionIntro
                    kicker={
                      isSealed(c) && !phenomenonReady(c)
                        ? "Paso 02 · hueco en el sello"
                        : isSealed(c)
                          ? "Paso 02 · cerrado"
                          : "Paso 02 · fenómeno nombrado"
                    }
                    title="Fenómeno"
                    body={
                      phenomenonReady(c)
                        ? `Fenómeno: «${c.phenomenon?.summary?.phenomenon_named || c.phenomenon?.named_phenomenon}». Seguí a Resolución para TRIZ y el motor.`
                        : isSealed(c)
                          ? "Este caso se selló sin fenómeno nombrado en el registro. El núcleo DX (epojé → 7 puntas → nombre) no quedó; no hay TRIZ/motor que auditar aquí."
                          : "Instrumento listo. Revisá el naming aquí; TRIZ vive en Resolución."
                    }
                  />
                  <p style={{ margin: "0 0 10px", fontSize: 11, fontFamily: "IBM Plex Mono, monospace", color: "#243c4f", letterSpacing: "0.06em" }}>
                    NÚCLEO DX · EPOJÉ → 7 PUNTAS → NOMBRE
                  </p>
                  <ProPhenomenonPanel
                    phenomenon={c.phenomenon}
                    caseId={caseId}
                    analyzing={analyzing}
                    onAnalyze={undefined}
                    required
                    focus="naming"
                    sealedGap={isSealed(c) && !phenomenonReady(c)}
                  />
                  {(c.stages?.length || c.pipeline_stages?.length) ? (
                    <div style={{ marginTop: 22 }}>
                      <p style={{ margin: "0 0 10px", fontSize: 11, fontFamily: "IBM Plex Mono, monospace", color: "#243c4f", letterSpacing: "0.06em" }}>
                        ARQUITECTURA G01–G09 · AUDITABLE
                      </p>
                      <DesignProgressPanel c={c} />
                    </div>
                  ) : null}
                  <div
                    style={{
                      background: "#fff",
                      border: "1px solid rgba(23,23,23,0.1)",
                      padding: "20px 22px",
                      marginTop: 18,
                      marginBottom: 18,
                    }}
                  >
                    <p style={{ margin: 0, fontSize: 10, fontFamily: "IBM Plex Mono, monospace", color: "#56624b", letterSpacing: "0.08em" }}>
                      {isSealed(c) && !phenomenonReady(c) ? "SELLO · SIN NÚCLEO Φ" : "INSTRUMENTO · SOPORTE DE CAMPO"}
                    </p>
                    <ul style={{ margin: "12px 0 0", paddingLeft: 18, color: "#171717", fontSize: 14, lineHeight: 1.6 }}>
                      {isSealed(c) && !phenomenonReady(c) ? (
                        <>
                          <li>Documentos puede tener el informe G; no sustituye el corpus de fenómeno.</li>
                          <li>Casos nuevos no sellan sin naming — este hueco es del flujo anterior.</li>
                        </>
                      ) : (
                        <>
                          <li>{c.survey?.question_count ?? "—"} preguntas para probar el fenómeno</li>
                          <li>El enlace vive en Campo — evidencia humana, no el centro del Dx</li>
                        </>
                      )}
                    </ul>
                    {isSealed(c) ? (
                      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 18 }}>
                        {phenomenonReady(c) ? (
                          <button type="button" onClick={() => goSection("resolucion")} style={ctaPrimary}>
                            Ver Resolución →
                          </button>
                        ) : (
                          <button type="button" onClick={() => goSection("docs")} style={ctaPrimary}>
                            Ir a Documentos →
                          </button>
                        )}
                        <button type="button" onClick={() => goSection("mapa")} style={ctaGhost}>
                          Auditar en Mapa →
                        </button>
                      </div>
                    ) : c.case_status === "review_pending" || c.case_status === "rejected" ? (
                      <button type="button" onClick={() => goSection("sello")} style={{ ...ctaPrimary, marginTop: 18 }}>
                        Ir a Sello →
                      </button>
                    ) : c.case_status === "running" || c.case_status === "synthesis_failed" ? (
                      <button type="button" onClick={() => goSection("sintesis")} style={{ ...ctaPrimary, marginTop: 18 }}>
                        Ir a Síntesis →
                      </button>
                    ) : (
                      <button type="button" onClick={() => goSection("resolucion")} style={{ ...ctaPrimary, marginTop: 18 }}>
                        Siguiente: Resolución (TRIZ · motor) →
                      </button>
                    )}
                  </div>
                </>
              )}
            </div>
          )}

          {section === "resolucion" && (
            <ResolucionSection
              c={c}
              onGoCampo={() => goSection("campo")}
              onGoMapa={() => goSection("mapa")}
              onGoFenomeno={() => goSection("metodo")}
              canCampo={sectionUnlocked("campo", c)}
            />
          )}

          {section === "campo" && (
            <CampoSection
              c={c}
              surveyUrl={surveyUrl}
              copied={copied}
              onCopy={copySurvey}
              onRun={onRun}
              runningDiag={runningDiag}
              onGoSintesis={() => goSection("sintesis")}
            />
          )}

          {section === "sintesis" && (
            <div>
              {(() => {
                const responses = c.survey?.responses_count ?? 0;
                const min = c.survey?.min_responses ?? 1;
                const waitingAuto = c.case_status === "survey_open" && responses >= min;
                const needCampo = c.case_status === "survey_open" && responses < min;
                return (
                  <>
                    <SectionIntro
                      kicker={
                        waitingAuto
                          ? "Paso 04 · arrancando"
                          : needCampo
                            ? "Paso 04 · todavía no"
                            : "Paso 04"
                      }
                      title="Síntesis"
                      body={
                        waitingAuto
                          ? "Mínimo de Campo alcanzado. La síntesis arranca sola; esta vista se actualiza cuando pase a running."
                          : needCampo
                            ? "Todavía faltan respuestas en Campo. Completá el mínimo antes de síntesis."
                            : "Consolidación de hallazgos. El informe completo se descarga en Documentos (#2 Ejecutivo)."
                      }
                    />
                    {needCampo && (
                      <div
                        style={{
                          marginBottom: 16,
                          padding: "18px 20px",
                          background: "#fff",
                          border: "1px solid rgba(23,23,23,0.1)",
                        }}
                      >
                        <p style={{ margin: 0, fontSize: 14, color: "#54534d", lineHeight: 1.45 }}>
                          Orden: Encargo → Método → <strong>Campo</strong> → Síntesis → Sello.
                        </p>
                        <button type="button" onClick={() => goSection("campo")} style={{ ...ctaPrimary, marginTop: 14 }}>
                          Ir a Campo →
                        </button>
                      </div>
                    )}
                    {waitingAuto && (
                      <div
                        style={{
                          marginBottom: 16,
                          padding: "18px 20px",
                          background: "#fff",
                          border: "1px solid rgba(23,23,23,0.1)",
                        }}
                      >
                        <p style={{ margin: 0, fontSize: 14, color: "#54534d", lineHeight: 1.45, display: "flex", gap: 10, alignItems: "center" }}>
                          <Loader2 size={16} style={{ animation: "spin 1s linear infinite", flexShrink: 0 }} />
                          Esperando auto-arranque ({responses}/{min})…
                        </p>
                        <button
                          type="button"
                          onClick={onRun}
                          disabled={runningDiag}
                          style={{ ...ctaGhost, marginTop: 14 }}
                        >
                          {runningDiag ? <Loader2 size={14} style={{ animation: "spin 1s linear infinite" }} /> : <Cpu size={14} />}
                          Forzar síntesis ahora
                        </button>
                      </div>
                    )}
                  </>
                );
              })()}
              {(c.case_status === "running" || c.case_status === "synthesis_failed" || hasSynthesisStages(c)) && (
                <ProFusionPipeline caseData={c} isFetching={isFetching} />
              )}
              {isDone && (c.fusion_result || c.report_result) && (
                <div
                  style={{
                    marginTop: 16,
                    padding: "20px 22px",
                    background: "#fff",
                    border: "1px solid rgba(23,23,23,0.12)",
                    borderLeft: "3px solid #56624b",
                  }}
                >
                  <p
                    style={{
                      margin: 0,
                      fontSize: 10,
                      fontFamily: "IBM Plex Mono, monospace",
                      letterSpacing: "0.08em",
                      color: "#56624b",
                    }}
                  >
                    SÍNTESIS LISTA
                  </p>
                  <p style={{ margin: "8px 0 0", fontSize: 16, fontWeight: 500, color: "#171717", lineHeight: 1.3 }}>
                    Hallazgos consolidados
                  </p>
                  <p style={{ margin: "8px 0 0", fontSize: 13, color: "#54534d", lineHeight: 1.5, maxWidth: 560 }}>
                    {String(c.fusion_result?.executive_thesis || "").trim()
                      || "La síntesis cerró. El informe completo (#2 Ejecutivo) se descarga en Documentos tras el sello."}
                  </p>
                  {String(c.fusion_result?.recommended_next_step || "").trim() ? (
                    <p style={{ margin: "12px 0 0", fontSize: 13, color: "#3f4a3a", lineHeight: 1.45 }}>
                      <span style={{ fontFamily: "IBM Plex Mono, monospace", fontSize: 10, letterSpacing: "0.06em", color: "#56624b" }}>
                        PRÓXIMO PASO ·{" "}
                      </span>
                      {String(c.fusion_result.recommended_next_step).trim()}
                    </p>
                  ) : null}
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 16 }}>
                    {canApprove ? (
                      <button type="button" onClick={() => goSection("sello")} style={ctaPrimary}>
                        <ShieldCheck size={14} /> Ir a Sello →
                      </button>
                    ) : null}
                    {["approved", "published"].includes(c.case_status) ? (
                      <button type="button" onClick={() => goSection("docs")} style={ctaPrimary}>
                        Ir a Documentos →
                      </button>
                    ) : (
                      <button type="button" onClick={() => goSection("docs")} style={ctaGhost}>
                        Ver paquete en Documentos
                      </button>
                    )}
                  </div>
                </div>
              )}
              {c.survey?.token && isDone && (
                <div style={{ marginTop: 16 }}>
                  <SurveyAuditPanel surveyToken={c.survey.token} isPro={true} />
                </div>
              )}
              {canApprove && !(isDone && (c.fusion_result || c.report_result)) && (
                <div style={{ marginTop: 24 }}>
                  <button type="button" onClick={() => goSection("sello")} style={ctaPrimary}>
                    <ShieldCheck size={14} /> Siguiente: Sello →
                  </button>
                </div>
              )}
            </div>
          )}

          {section === "sello" && (
            <SelloSection
              c={c}
              canApprove={canApprove}
              reviewComment={reviewComment}
              onReviewComment={onReviewComment}
              onApprove={onApprove}
              approving={approving}
              approveError={approveError}
              onGo={goSection}
            />
          )}

          {section === "docs" && (
            <DocsHub
              c={c}
              caseId={caseId}
              onRefresh={onRefresh}
              onGo={goSection}
            />
          )}

          {section === "mapa" && (
            <SectionIntro
              kicker="Traza viva del caso"
              title="Mapa"
              body="Grafo del ciclo: filtrá Método, TRIZ, Campo, Síntesis, Informe o Sello. Tocá un nodo y leés qué quedó registrado."
            />
          )}
        </div>

        <aside className="cw-brain-dock" aria-label="Mapa del caso">
          <CaseDecisionBrainLazy
            caseData={c}
            variant={section === "mapa" ? "full" : "companion"}
            section={section}
          />
        </aside>
      </div>
    </div>
  );
}

function SectionIntro({ kicker, title, body }: { kicker: string; title: string; body: string }) {
  return (
    <div style={{ marginBottom: 22, maxWidth: 640 }}>
      <p style={{ margin: 0, fontSize: 11, fontFamily: "IBM Plex Mono, monospace", color: "#56624b", letterSpacing: "0.08em" }}>
        {kicker}
      </p>
      <h2
        style={{
          margin: "6px 0 0",
          fontFamily: "Cormorant Garamond, Georgia, serif",
          fontWeight: 500,
          fontSize: 36,
          lineHeight: 1,
          color: "#171717",
        }}
      >
        {title}
      </h2>
      <p style={{ margin: "10px 0 0", fontSize: 14, color: "#706f69", lineHeight: 1.55 }}>{body}</p>
    </div>
  );
}

function StepChip({
  s,
  active,
  done,
  locked,
  gap,
  isFocus,
  onClick,
}: {
  s: SectionDef;
  active: boolean;
  done: boolean;
  locked?: boolean;
  gap?: boolean;
  isFocus?: boolean;
  onClick: () => void;
}) {
  const title = locked
    ? "Se habilita más adelante en el flujo"
    : gap
      ? "Sellado sin este núcleo DX en el registro"
      : isFocus
        ? "Paso sugerido ahora"
        : done
          ? "Completado"
          : s.hint;

  const cls = [
    "cw-step",
    active ? "is-active" : "",
    done && !active ? "is-done" : "",
    locked ? "is-locked" : "",
    gap ? "is-gap" : "",
    isFocus && !active ? "is-focus" : "",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <button
      type="button"
      className={cls}
      onClick={onClick}
      title={title}
      aria-current={active ? "page" : undefined}
    >
      <span className="cw-step-mark">
        {done && !active ? <Check size={10} strokeWidth={2.5} /> : s.n}
      </span>
      {s.label}
    </button>
  );
}

function DocsHub({
  c,
  caseId,
  onRefresh,
  onGo,
}: {
  c: any;
  caseId: string;
  onRefresh: () => void;
  onGo: (s: WorkspaceSection) => void;
}) {
  const phenOk = Boolean(
    c.phenomenon?.summary?.phenomenon_named
    || c.phenomenon?.named_phenomenon
    || c.phenomenon?.convergence?.phenomenon_named,
  );
  const motorOk = Boolean(
    c.phenomenon?.summary?.resolution_motor
    || c.phenomenon?.contradiction?.motor_name,
  );
  const sealed = ["approved", "published"].includes(c.case_status);
  const reviewOrSealed = sealed || c.case_status === "review_pending";
  const phenName = c.phenomenon?.summary?.phenomenon_named || c.phenomenon?.named_phenomenon || "—";
  const motorName = c.phenomenon?.summary?.resolution_motor || c.phenomenon?.contradiction?.motor_name || "—";
  const exportRes = c.export_result || {};
  const deliverablesFailed = exportRes.deliverables_status === "failed";
  const deliverablesError = exportRes.deliverables_error as string | undefined;

  const { download, loading: dlTarget, error: dlError, setError: setDlError } = useDownloadProCase();
  const [packBusy, setPackBusy] = useState<string | null>(null);
  const [packError, setPackError] = useState<string | null>(null);

  async function downloadBlob(path: string, fallbackName: string) {
    const res = await apiPro.get(path, { responseType: "blob" });
    const disp = res.headers["content-disposition"] as string | undefined;
    const match = disp?.match(/filename="?([^"]+)"?/);
    const name = match?.[1] || fallbackName;
    const url = URL.createObjectURL(res.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function downloadPack(
    kind: "dx" | "dx-docx" | "technical" | "technical-docx" | "mep" | "mep-docx" | "pdf" | "docx" | "markdown",
  ) {
    setPackError(null);
    setDlError(null);
    setPackBusy(kind);
    try {
      if (kind === "dx") {
        await downloadBlob(`/pro/cases/${caseId}/download/phenomenon-internal`, "fenomeno_dx.md");
        return;
      }
      if (kind === "dx-docx") {
        await downloadBlob(`/pro/cases/${caseId}/download/phenomenon-internal/docx`, "fenomeno_dx.docx");
        return;
      }
      if (kind === "technical") {
        await downloadBlob(`/pro/cases/${caseId}/download/technical`, "solucion_tecnica.md");
        return;
      }
      if (kind === "technical-docx") {
        await downloadBlob(`/pro/cases/${caseId}/download/technical/docx`, "solucion_tecnica.docx");
        return;
      }
      if (kind === "mep") {
        await downloadBlob(`/pro/cases/${caseId}/download/mep`, "plan_ejecucion_mep.md");
        return;
      }
      if (kind === "mep-docx") {
        await downloadBlob(`/pro/cases/${caseId}/download/mep/docx`, "plan_ejecucion_mep.docx");
        return;
      }
      if (sealed) {
        try {
          await apiPro.post(`/pro/cases/${caseId}/generate-deliverables`);
        } catch (e: unknown) {
          if (axios.isAxiosError(e)) {
            const human = humanizeApiDetail(e.response?.data?.detail);
            throw new Error(human || "No se pudo preparar el informe ejecutivo.");
          }
          throw e;
        }
      }
      await download(caseId, kind, c.client_name || "caso");
      onRefresh();
    } catch (e: unknown) {
      let msg = e instanceof Error ? e.message : "No se pudo descargar.";
      if (axios.isAxiosError(e) && e.response?.data instanceof Blob) {
        try {
          const j = JSON.parse(await e.response.data.text());
          msg = humanizeApiDetail(j.detail) || msg;
        } catch {
          /* ignore */
        }
      }
      setPackError(msg);
    } finally {
      setPackBusy(null);
    }
  }

  const pack = [
    {
      id: "dx",
      audience: "Para el equipo Sinergia",
      kicker: phenOk ? "LISTO" : "HUECO",
      title: "1 · DX",
      subtitle: "Fenómeno + motor",
      body: phenOk
        ? `Lectura del método: «${phenName}»${motorOk ? ` · motor «${motorName}»` : " · aún sin motor"}. DOCX para editar · MD para texto.`
        : "Sin fenómeno nombrado no hay DX. Completá Fenómeno primero.",
      ready: phenOk,
      primary: () => downloadPack("dx-docx"),
      primaryLabel: "Descargar DOCX",
      secondary: () => downloadPack("dx"),
      secondaryLabel: "También MD",
      busyKeys: ["dx", "dx-docx"] as const,
    },
    {
      id: "ejecutivo",
      audience: "Para sponsor / junta",
      kicker: sealed ? "LISTO" : "POST-SELLO",
      title: "2 · Ejecutivo",
      subtitle: "Decisión de negocio",
      body: sealed
        ? "Espejo para decidir: qué pasa, cuánto duele, qué se libera y el siguiente paso. Preferí PDF para enviar al sponsor."
        : "Se libera al sellar. Mientras: leé Síntesis.",
      ready: sealed,
      primary: sealed ? () => downloadPack("pdf") : () => onGo("sello"),
      primaryLabel: sealed ? "Descargar PDF" : "Ir a Sello",
      secondary: sealed ? () => downloadPack("docx") : () => onGo("sintesis"),
      secondaryLabel: sealed ? "También DOCX" : "Ver Síntesis",
      busyKeys: ["pdf", "docx", "markdown"] as const,
    },
    {
      id: "tecnico",
      audience: "Para quien implementa",
      kicker: phenOk && motorOk && reviewOrSealed ? "LISTO" : phenOk && motorOk ? "CASI" : "HUECO",
      title: "3 · Técnico",
      subtitle: "La solución se implementa así",
      body:
        phenOk && motorOk
          ? reviewOrSealed
            ? `Sistema anclado al motor «${motorName}»: qué se construye, cómo se acopla, umbrales y sprints. Stack = referencia, no marca fija.`
            : "Motor listo; disponible desde revisión o sello."
          : "Sin motor no hay solución técnica. Volvé a Resolución.",
      ready: Boolean(phenOk && motorOk && reviewOrSealed),
      primary: () => downloadPack("technical-docx"),
      primaryLabel: "Descargar DOCX",
      secondary: () => downloadPack("technical"),
      secondaryLabel: "También MD",
      busyKeys: ["technical", "technical-docx"] as const,
    },
    {
      id: "mep",
      audience: "Plan de obra (post-sí)",
      kicker: phenOk && motorOk && reviewOrSealed ? "LISTO" : "POST-SÍNTESIS",
      title: "MEP + Sprints",
      subtitle: "Hoja de ruta de ejecución",
      body:
        phenOk && motorOk && reviewOrSealed
          ? "Plan maestro + SP1…N (meta, alcance, hecho, secuencia). Lo genera el sistema desde el fenómeno."
          : "Disponible con fenómeno + motor en revisión o sello.",
      ready: Boolean(phenOk && motorOk && reviewOrSealed),
      primary: () => downloadPack("mep-docx"),
      primaryLabel: "Descargar DOCX",
      secondary: () => downloadPack("mep"),
      secondaryLabel: "También MD",
      busyKeys: ["mep", "mep-docx"] as const,
    },
  ] as const;

  return (
    <div>
      <SectionIntro
        kicker="Paquete del caso"
        title="Documentos"
        body="Cada pieza tiene un uso distinto. No son tres formatos del mismo informe."
      />

      <div
        style={{
          marginBottom: 20,
          padding: "16px 18px",
          border: "1px solid rgba(36,60,79,0.18)",
          background: "linear-gradient(180deg, rgba(36,60,79,0.04), transparent)",
        }}
      >
        <p
          style={{
            margin: "0 0 10px",
            fontSize: 11,
            fontFamily: "IBM Plex Mono, monospace",
            letterSpacing: "0.08em",
            color: "#243c4f",
          }}
        >
          CÓMO USAR ESTE PAQUETE
        </p>
        <ol
          style={{
            margin: 0,
            paddingLeft: 18,
            fontSize: 13,
            lineHeight: 1.55,
            color: "#3d3c38",
          }}
        >
          <li style={{ marginBottom: 6 }}>
            <strong>1 · DX</strong> — lectura interna del método (fenómeno + motor). Alinea al equipo antes de hablar con el sponsor.
          </li>
          <li style={{ marginBottom: 6 }}>
            <strong>2 · Ejecutivo</strong> — espejo para el sponsor: qué pasa, qué duele, qué decidir. Es la pieza que se presenta o se envía.
          </li>
          <li style={{ marginBottom: 6 }}>
            <strong>3 · Técnico</strong> — «tu solución se implementa así»: sistema anclado al motor, acoplamientos, umbrales y sprints. Para quien construye.
          </li>
          <li style={{ marginBottom: 0 }}>
            <strong>MEP + Sprints</strong> — hoja de ruta de obra tras el sí (detalle de ejecución por sprint).
          </li>
        </ol>
        <p style={{ margin: "12px 0 0", fontSize: 12, color: "#706f69", lineHeight: 1.45 }}>
          Dx cierra el diagnóstico y el paquete. La implementación es otra fase (mismo equipo u otro), con el técnico/MEP como base.
        </p>
      </div>
      {(packError || dlError || deliverablesFailed) && (
        <div
          style={{
            marginBottom: 16,
            padding: "12px 14px",
            border: "1px solid rgba(139,58,58,0.35)",
            background: "rgba(139,58,58,0.06)",
            color: "#8b3a3a",
            fontSize: 13,
            lineHeight: 1.45,
          }}
        >
          {packError || dlError || deliverablesError || "Falló la generación de entregables al sellar."}
        </div>
      )}

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fill, minmax(260px, 1fr))",
          gap: 14,
          marginBottom: 28,
        }}
      >
        {pack.map((card) => (
          <div
            key={card.id}
            style={{
              border: card.ready ? "1px solid rgba(36,60,79,0.35)" : "1px solid rgba(23,23,23,0.12)",
              background: card.ready ? "#fff" : "rgba(244,241,234,0.45)",
              padding: 20,
              display: "flex",
              flexDirection: "column",
              gap: 8,
              minHeight: 220,
            }}
          >
            <p
              style={{
                margin: 0,
                fontSize: 10,
                fontFamily: "IBM Plex Mono, monospace",
                letterSpacing: "0.06em",
                color: card.ready ? "#56624b" : card.kicker === "HUECO" ? "#8b3a3a" : "#9b6d4d",
              }}
            >
              {card.kicker}
            </p>
            <p
              style={{
                margin: 0,
                fontSize: 11,
                fontFamily: "IBM Plex Mono, monospace",
                color: "#243c4f",
                letterSpacing: "0.02em",
              }}
            >
              {card.audience}
            </p>
            <h3 style={{ margin: "4px 0 0", fontSize: 22, fontFamily: "Cormorant Garamond, Georgia, serif", fontWeight: 500, lineHeight: 1.15 }}>
              {card.title}
            </h3>
            <p style={{ margin: 0, fontSize: 13, color: "#706f69", fontFamily: "IBM Plex Mono, monospace" }}>
              {card.subtitle}
            </p>
            <p style={{ margin: "4px 0 0", fontSize: 13, color: "#54534d", lineHeight: 1.5, flex: 1 }}>{card.body}</p>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 4 }}>
              <button
                type="button"
                disabled={
                  Boolean(packBusy)
                  || (card.id === "dx" && !card.ready)
                  || (card.id === "tecnico" && !card.ready)
                }
                onClick={card.primary}
                style={{
                  ...ctaPrimary,
                  opacity: card.id === "ejecutivo" || card.ready ? 1 : 0.45,
                  cursor: card.id === "ejecutivo" || card.ready ? "pointer" : "not-allowed",
                }}
              >
                {(packBusy && (card.busyKeys as readonly string[]).includes(packBusy))
                  || (card.id === "ejecutivo" && packBusy === "pdf")
                  || (card.id === "ejecutivo" && dlTarget === "pdf")
                  ? "…"
                  : card.primaryLabel}
              </button>
              <button
                type="button"
                disabled={
                  Boolean(packBusy)
                  || (card.id === "dx" && !card.ready)
                  || (card.id === "tecnico" && !card.ready)
                }
                onClick={card.secondary}
                style={{
                  ...ctaGhost,
                  opacity: card.id === "ejecutivo" || card.ready ? 1 : 0.45,
                  cursor: card.id === "ejecutivo" || card.ready ? "pointer" : "not-allowed",
                }}
              >
                {card.secondaryLabel}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function EmptyHint({ text }: { text: string }) {
  return (
    <div
      style={{
        padding: "28px 24px",
        border: "1px dashed rgba(23,23,23,0.16)",
        background: "rgba(244,241,234,0.5)",
        textAlign: "center",
        color: "#706f69",
        fontSize: 13,
        fontFamily: "IBM Plex Mono, monospace",
      }}
    >
      {text}
    </div>
  );
}

function ResolucionSection({
  c,
  onGoCampo,
  onGoMapa,
  onGoFenomeno,
  canCampo,
}: {
  c: any;
  onGoCampo: () => void;
  onGoMapa: () => void;
  onGoFenomeno: () => void;
  canCampo: boolean;
}) {
  const phen = c.phenomenon || {};
  const summary = phen.summary || {};
  const ctr = phen.contradiction || {};
  const kill = phen.kill_critic || {};
  const loc = phen.localization || {};
  const named = summary.phenomenon_named || phen.convergence?.phenomenon_named;
  const tech = typeof ctr.technical === "string" ? ctr.technical : ctr.technical?.statement || ctr.technical?.description;
  const phys = typeof ctr.physical === "string" ? ctr.physical : ctr.physical?.statement || ctr.physical?.description;
  const motor = ctr.motor_name || summary.resolution_motor;
  const rule = ctr.motor_rule || summary.resolution_rule;
  const hinge = loc.hinge_question || summary.hinge_question;
  const gates = kill.gates_passed ?? summary.gates_passed;
  const blockers = kill.blocking_reasons || summary.blocking_reasons || [];
  const ready = Boolean(motor || tech || phys);
  const sealed = isSealed(c);

  return (
    <div>
      <SectionIntro
        kicker={
          sealed && !named
            ? "Paso 03 · hueco en el sello"
            : ready
              ? "Paso 03 · resolución"
              : "Paso 03 · esperando"
        }
        title="Resolución"
        body={
          named
            ? `Contradicción TRIZ y motor para «${named}». Campo solo sirve para probar o matar este motor.`
            : sealed
              ? "Sin fenómeno en el registro no hay TRIZ ni motor que defender. El sello no incluye la arquitectura de resolución."
              : "Sin fenómeno nombrado aún. Completá Fenómeno primero."
        }
      />

      {!named ? (
        <div style={{ padding: 20, border: "1px dashed rgba(23,23,23,0.2)", background: "#fff" }}>
          <p style={{ margin: 0, fontSize: 14, color: "#706f69", lineHeight: 1.5 }}>
            {sealed
              ? "Hueco del flujo anterior: se pudo sellar el informe G sin corpus Φ. En casos nuevos el naming es obligatorio antes de Campo."
              : "La resolución aparece cuando el naming termina. Volvé a Fenómeno."}
          </p>
          <button type="button" onClick={onGoFenomeno} style={{ ...ctaPrimary, marginTop: 16 }}>
            {sealed ? "Ver hueco en Fenómeno →" : "Ir a Fenómeno →"}
          </button>
        </div>
      ) : (
        <div style={{ display: "grid", gap: 14 }}>
          <div style={{ background: "#243c4f", color: "#f4f1ea", padding: "22px 24px" }}>
            <p style={{ margin: 0, fontSize: 10, fontFamily: "IBM Plex Mono, monospace", letterSpacing: "0.1em", opacity: 0.65 }}>
              MOTOR DE RESOLUCIÓN
            </p>
            <h3 style={{ margin: "10px 0 0", fontFamily: "Cormorant Garamond, Georgia, serif", fontWeight: 500, fontSize: 26, lineHeight: 1.15 }}>
              {motor || "Motor aún no declarado"}
            </h3>
            {rule ? (
              <p style={{ margin: "12px 0 0", fontSize: 14, lineHeight: 1.5, opacity: 0.88 }}>{rule}</p>
            ) : null}
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: 12 }}>
            <div style={{ padding: 18, border: "1px solid rgba(23,23,23,0.1)", background: "#fff" }}>
              <p style={{ margin: 0, fontSize: 10, fontFamily: "IBM Plex Mono, monospace", color: "#9b6d4d", letterSpacing: "0.08em" }}>
                TRIZ · CONTRADICCIÓN TÉCNICA
              </p>
              <p style={{ margin: "10px 0 0", fontSize: 14, color: "#171717", lineHeight: 1.5 }}>
                {tech || "Sin contradicción técnica en el registro."}
              </p>
            </div>
            <div style={{ padding: 18, border: "1px solid rgba(23,23,23,0.1)", background: "#fff" }}>
              <p style={{ margin: 0, fontSize: 10, fontFamily: "IBM Plex Mono, monospace", color: "#9b6d4d", letterSpacing: "0.08em" }}>
                TRIZ · CONTRADICCIÓN FÍSICA
              </p>
              <p style={{ margin: "10px 0 0", fontSize: 14, color: "#171717", lineHeight: 1.5 }}>
                {phys || "Sin contradicción física en el registro."}
              </p>
            </div>
          </div>

          {hinge ? (
            <div style={{ padding: 16, background: "#f4f1ea", borderLeft: "3px solid #56624b" }}>
              <p style={{ margin: 0, fontSize: 10, fontFamily: "IBM Plex Mono, monospace", color: "#9b6d4d" }}>
                PREGUNTA BISAGRA
              </p>
              <p style={{ margin: "8px 0 0", fontSize: 14, color: "#171717", lineHeight: 1.5 }}>{hinge}</p>
            </div>
          ) : null}

          <div style={{ display: "flex", alignItems: "flex-start", gap: 10, fontSize: 13, color: "#171717" }}>
            {gates ? (
              <>
                <CheckCircle size={16} color="#56624b" style={{ marginTop: 2, flexShrink: 0 }} />
                <span>Kill critic: gates OK — la lectura puede avanzar a Campo / Sello.</span>
              </>
            ) : (
              <>
                <AlertTriangle size={16} color="#9b6d4d" style={{ marginTop: 2, flexShrink: 0 }} />
                <span>Kill critic con advertencias — revisá antes de propuesta comercial.</span>
              </>
            )}
          </div>
          {blockers.length > 0 && (
            <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12, color: "#8b3a3a", lineHeight: 1.5 }}>
              {blockers.map((r: string, i: number) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          )}

          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 6 }}>
            {canCampo ? (
              <button type="button" onClick={onGoCampo} style={ctaPrimary}>
                Probar en Campo →
              </button>
            ) : (
              <button type="button" onClick={onGoFenomeno} style={ctaPrimary}>
                Esperar naming / Fenómeno →
              </button>
            )}
            <button type="button" onClick={onGoMapa} style={ctaGhost}>
              Ver traza en Mapa →
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function EncargoSection({
  c,
  symptom,
  hyps,
  extra,
  onContinue,
  continueLabel,
}: {
  c: any;
  symptom: string;
  hyps: any[];
  extra: any;
  onContinue: () => void;
  continueLabel: string;
}) {
  const grey: string[] = c.input_payload?.grey_sources || [];
  return (
    <div>
      <SectionIntro
        kicker="Material en bruto"
        title="Encargo"
        body="Lo que el cliente trae antes de suspender juicios. Acá no se decide todavía — se lee."
      />

      <div className="cw-encargo-grid" style={{ display: "grid", gridTemplateColumns: "minmax(0, 1.4fr) minmax(0, 1fr)", gap: 20 }}>
        <div style={{ background: "#fff", border: "1px solid rgba(23,23,23,0.1)", padding: "24px 26px" }}>
          <p style={metaLabel}>Síntoma / queja</p>
          <p style={{ margin: "10px 0 0", fontSize: 16, lineHeight: 1.55, color: "#171717", fontFamily: "Cormorant Garamond, Georgia, serif" }}>
            {symptom || "Sin síntoma registrado en el intake."}
          </p>
          {extra.expected_outcome && (
            <div style={{ marginTop: 22 }}>
              <p style={metaLabel}>Resultado esperado</p>
              <p style={{ margin: "8px 0 0", fontSize: 14, color: "#3f4a3a", lineHeight: 1.5 }}>{extra.expected_outcome}</p>
            </div>
          )}
          {extra.previous_attempts && (
            <div style={{ marginTop: 18 }}>
              <p style={metaLabel}>Intentos previos</p>
              <p style={{ margin: "8px 0 0", fontSize: 13, color: "#706f69", lineHeight: 1.5 }}>{extra.previous_attempts}</p>
            </div>
          )}
        </div>

        <div style={{ display: "grid", gap: 12, alignContent: "start" }}>
          <MetaBlock label="Contacto" value={[extra.contact_name, extra.contact_role].filter(Boolean).join(" · ") || "—"} />
          <MetaBlock label="Organización" value={[extra.legal_name || c.client_name, extra.city, extra.country].filter(Boolean).join(" · ")} />
          <MetaBlock label="Desde cuándo" value={extra.problem_since || "—"} />
          <MetaBlock label="Áreas" value={extra.areas_count || "—"} />
        </div>
      </div>

      <div style={{ marginTop: 28 }}>
        <p style={metaLabel}>Hipótesis del intake</p>
        {hyps.length === 0 ? (
          <EmptyHint text="No hay paquete de hipótesis en el intake." />
        ) : (
          <div style={{ display: "grid", gap: 8, marginTop: 12 }}>
            {hyps.map((h: any, i: number) => (
              <div
                key={i}
                style={{
                  display: "grid",
                  gridTemplateColumns: "64px 1fr",
                  gap: 14,
                  padding: "14px 16px",
                  background: "#fff",
                  border: "1px solid rgba(23,23,23,0.08)",
                }}
              >
                <span style={{ fontSize: 10, fontFamily: "IBM Plex Mono, monospace", color: "#9b6d4d" }}>
                  {h.confianza || h.confidence || "MEDIA"}
                </span>
                <div>
                  <p style={{ margin: 0, fontSize: 14, color: "#171717", fontWeight: 500 }}>
                    {h.enunciado || h.statement || h.text || `Hipótesis ${i + 1}`}
                  </p>
                  {(h.incidente_texto || h.incident) && (
                    <p style={{ margin: "6px 0 0", fontSize: 12, color: "#706f69", lineHeight: 1.45 }}>
                      {h.incidente_texto || h.incident}
                    </p>
                  )}
                  {h.observacion_refutadora && (
                    <p style={{ margin: "6px 0 0", fontSize: 12, color: "#56624b", lineHeight: 1.45 }}>
                      Refuta: {h.observacion_refutadora}
                    </p>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {grey.length > 0 && (
        <div style={{ marginTop: 24 }}>
          <p style={metaLabel}>Fuentes grises</p>
          <ul style={{ margin: "8px 0 0", paddingLeft: 18, color: "#706f69", fontSize: 13, lineHeight: 1.6 }}>
            {grey.map((g, i) => (
              <li key={i}>{g}</li>
            ))}
          </ul>
        </div>
      )}

      <div style={{ marginTop: 28, display: "flex", justifyContent: "flex-end" }}>
        <button type="button" onClick={onContinue} style={ctaPrimary}>
          {continueLabel}
        </button>
      </div>
    </div>
  );
}

function MetaBlock({ label, value }: { label: string; value: string }) {
  return (
    <div style={{ background: "#fff", border: "1px solid rgba(23,23,23,0.08)", padding: "14px 16px" }}>
      <p style={metaLabel}>{label}</p>
      <p style={{ margin: "6px 0 0", fontSize: 13, color: "#171717", lineHeight: 1.4 }}>{value}</p>
    </div>
  );
}

const metaLabel: CSSProperties = {
  margin: 0,
  fontSize: 10,
  fontFamily: "IBM Plex Mono, monospace",
  color: "#9b6d4d",
  letterSpacing: "0.08em",
  textTransform: "uppercase",
};

const DESIGN_TOOLS = [
  { id: "g01_receptor", label: "Recepción del caso" },
  { id: "g02_configurador", label: "Configuración" },
  { id: "g03_cienciometro", label: "Cienciometría" },
  { id: "g04_cartografo", label: "Cartografía" },
  { id: "g05_brechas", label: "Brechas" },
  { id: "g06_bpmn_architect", label: "Arquitectura AS-IS" },
  { id: "g07_cuellos", label: "Cuellos de botella" },
  { id: "g08_optimizador", label: "Optimización" },
  { id: "bpmn_generator", label: "Diagrama BPMN" },
  { id: "g09a_preguntas", label: "Arquitectura de preguntas" },
  { id: "g09b_ramificacion", label: "Lógica de ramificación" },
  { id: "g09c_validacion", label: "Validación de integridad" },
] as const;

const COHERENCE_GATED = new Set([
  "g03_cienciometro",
  "g04_cartografo",
  "g06_bpmn_architect",
]);

function DesignStageRow({
  agent,
  stage,
  research,
}: {
  agent: (typeof DESIGN_TOOLS)[number];
  stage?: any;
  research: Record<string, any>;
}) {
  const [open, setOpen] = useState(false);
  const [showRaw, setShowRaw] = useState(false);
  const status = stage?.status || "pending";
  const done = status === "completed";
  const active = status === "running";
  const failed = status === "failed";
  const canOpen = Boolean(done || failed) && Boolean(stage?.output || stage?.error || failed);
  const dx = done || failed
    ? explainDesignStage(agent.id, stage?.output, research)
    : null;
  const errText = String(stage?.error || stage?.output?.error || "").trim();
  const recovered = Boolean(
    stage?.output && typeof stage.output === "object" && stage.output._coherence_recovery,
  );
  const coherenceLine = failed && /coherencia/i.test(errText)
    ? `No pasó coherencia: ${errText}`
    : recovered
      ? `Coherencia: recuperado tras desvío — ${String(stage.output._coherence_recovery).slice(0, 160)}`
      : done && COHERENCE_GATED.has(agent.id)
        ? "Coherencia: pasó el gate (anclado al síntoma del caso)."
        : done
          ? "Sin gate de coherencia en este agente (o no aplica)."
          : null;

  function downloadMd() {
    const lines = [
      `# ${agent.label}`,
      "",
      `Agente: \`${agent.id}\``,
      `Estado: ${status}`,
      stage?.model_used ? `Modelo: ${stage.model_used}` : "",
      stage?.tokens_used != null ? `Tokens: ${stage.tokens_used}` : "",
      stage?.latency_ms != null ? `Latencia: ${(stage.latency_ms / 1000).toFixed(1)}s` : "",
      coherenceLine ? coherenceLine : "",
      "",
      "## Qué aportó",
      dx?.what || "—",
      "",
      "## Por qué importa",
      dx?.why || "—",
      "",
      "## Detalle",
      ...(dx?.items?.length ? dx.items.map((i) => `- ${i}`) : ["- (sin ítems)"]),
      "",
      "## Output crudo",
      "```json",
      JSON.stringify(stage?.output ?? { error: errText || null }, null, 2),
      "```",
      "",
    ].filter((l) => l !== "");
    const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${agent.id}.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div
      style={{
        background: "#fff",
        border: `1px solid ${failed ? "rgba(139,58,58,0.35)" : "rgba(23,23,23,0.1)"}`,
        opacity: done || active || failed ? 1 : 0.45,
      }}
    >
      <button
        type="button"
        onClick={() => canOpen && setOpen((v) => !v)}
        disabled={!canOpen}
        title={canOpen ? "Ver qué aportó este agente" : undefined}
        style={{
          width: "100%",
          display: "flex",
          alignItems: "center",
          gap: 14,
          padding: "12px 16px",
          background: "transparent",
          border: "none",
          cursor: canOpen ? "pointer" : "default",
          textAlign: "left",
        }}
      >
        {done ? (
          <div style={{ width: 28, height: 28, background: "#56624b", display: "grid", placeItems: "center", flexShrink: 0 }}>
            <Check size={14} color="#f4f1ea" />
          </div>
        ) : active ? (
          <Loader2 size={22} style={{ color: "#243c4f", animation: "spin 1s linear infinite", flexShrink: 0 }} />
        ) : failed ? (
          <AlertTriangle size={18} style={{ color: "#8b3a3a", flexShrink: 0 }} />
        ) : (
          <div style={{ width: 28, height: 28, border: "1px solid rgba(23,23,23,0.15)", flexShrink: 0 }} />
        )}
        <div style={{ flex: 1, minWidth: 0 }}>
          <p style={{ margin: 0, fontSize: 13, fontWeight: 600, color: "#171717" }}>{agent.label}</p>
          <p style={{ margin: "4px 0 0", fontSize: 11, fontFamily: "IBM Plex Mono, monospace", color: "#706f69" }}>
            {failed ? "Detenido" : done ? "Listo · clic para auditar" : active ? "En curso" : "En espera"}
            {done && stage?.tokens_used != null ? ` · ${Number(stage.tokens_used).toLocaleString()} tok` : ""}
            {done && stage?.latency_ms != null ? ` · ${(stage.latency_ms / 1000).toFixed(1)}s` : ""}
          </p>
        </div>
        {canOpen ? (
          open ? <ChevronUp size={14} color="#706f69" /> : <ChevronDown size={14} color="#706f69" />
        ) : null}
      </button>

      {open && (
        <div style={{ padding: "0 16px 16px 58px", display: "grid", gap: 10 }}>
          {dx?.what ? (
            <p style={{ margin: 0, fontSize: 14, fontWeight: 600, color: "#171717", lineHeight: 1.4 }}>{dx.what}</p>
          ) : null}
          {dx?.why ? (
            <p style={{ margin: 0, fontSize: 13, color: "#54534d", lineHeight: 1.45 }}>{dx.why}</p>
          ) : null}
          {dx?.items && dx.items.length > 0 ? (
            <ul style={{ margin: 0, paddingLeft: 18, display: "grid", gap: 4 }}>
              {dx.items.map((item) => (
                <li key={item} style={{ fontSize: 12, color: "#3f4a3a", lineHeight: 1.45 }}>{item}</li>
              ))}
            </ul>
          ) : null}
          {coherenceLine ? (
            <p
              style={{
                margin: 0,
                fontSize: 12,
                color: failed && /coherencia/i.test(errText) ? "#8b3a3a" : "#56624b",
                lineHeight: 1.45,
                fontFamily: "IBM Plex Mono, monospace",
              }}
            >
              {coherenceLine}
            </p>
          ) : null}
          {errText && failed ? (
            <p style={{ margin: 0, fontSize: 12, color: "#8b3a3a", lineHeight: 1.45 }}>{errText}</p>
          ) : null}
          {(stage?.model_used || stage?.tokens_used != null) && (
            <p style={{ margin: 0, fontSize: 10, fontFamily: "IBM Plex Mono, monospace", color: "#706f69" }}>
              {stage.model_used ? `Modelo · ${stage.model_used}` : "Modelo · —"}
              {stage.tokens_used != null ? ` · ${Number(stage.tokens_used).toLocaleString()} tok` : ""}
              {stage.latency_ms != null ? ` · ${(stage.latency_ms / 1000).toFixed(1)}s` : ""}
            </p>
          )}
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
            <button
              type="button"
              onClick={downloadMd}
              style={{
                background: "transparent",
                border: "none",
                padding: 0,
                fontSize: 11,
                fontFamily: "IBM Plex Mono, monospace",
                color: "#243c4f",
                cursor: "pointer",
                textDecoration: "underline",
                textUnderlineOffset: 3,
              }}
            >
              Descargar .md de este agente
            </button>
            {stage?.output ? (
              <button
                type="button"
                onClick={() => setShowRaw((v) => !v)}
                style={{
                  background: "transparent",
                  border: "none",
                  padding: 0,
                  fontSize: 11,
                  fontFamily: "IBM Plex Mono, monospace",
                  color: "#706f69",
                  cursor: "pointer",
                  textDecoration: "underline",
                  textUnderlineOffset: 3,
                }}
              >
                {showRaw ? "Ocultar datos crudos" : "Ver datos crudos"}
              </button>
            ) : null}
          </div>
          {showRaw && stage?.output ? (
            <pre
              style={{
                margin: 0,
                padding: 12,
                background: "rgba(23,23,23,0.03)",
                border: "1px solid rgba(23,23,23,0.06)",
                fontSize: 11,
                color: "#171717",
                whiteSpace: "pre-wrap",
                overflowX: "auto",
                fontFamily: "IBM Plex Mono, monospace",
              }}
            >
              {JSON.stringify(stage.output, null, 2)}
            </pre>
          ) : null}
        </div>
      )}
    </div>
  );
}

function DesignProgressPanel({ c }: { c: any }) {
  const stages = (c.stages ?? c.pipeline_stages ?? []) as any[];
  const byTool = Object.fromEntries(
    stages.filter((s) => s.tool_name).map((s) => [s.tool_name as string, s]),
  );
  const research = (c.input_payload?.research_design || {}) as Record<string, any>;
  const anyDone = DESIGN_TOOLS.some((a) => byTool[a.id]?.status === "completed" || byTool[a.id]?.status === "failed");

  return (
    <div style={{ display: "grid", gap: 8, maxWidth: 640 }}>
      {anyDone ? (
        <p style={{ margin: "0 0 4px", fontSize: 11, fontFamily: "IBM Plex Mono, monospace", color: "#706f69" }}>
          Clic en un paso Listo = qué aportó ese agente · .md y datos crudos para auditar
        </p>
      ) : null}
      {DESIGN_TOOLS.map((agent) => (
        <DesignStageRow
          key={agent.id}
          agent={agent}
          stage={byTool[agent.id]}
          research={research}
        />
      ))}
    </div>
  );
}

function CampoSection({
  c,
  surveyUrl,
  copied,
  onCopy,
  onRun,
  runningDiag,
  onGoSintesis,
}: {
  c: any;
  surveyUrl: string;
  copied: boolean;
  onCopy: () => void;
  onRun: () => void;
  runningDiag: boolean;
  onGoSintesis: () => void;
}) {
  const open = c.survey?.status === "open";

  // Campo = encuesta. El diseño G01–G09 vive en Método.
  if (isDesigning(c) || c.case_status === "design_failed") {
    return (
      <div>
        <SectionIntro
          kicker="Paso 03 · aún no"
          title="Campo"
          body="El instrumento todavía se arma en Método. Cuando esté listo, aquí aparece el enlace de encuesta."
        />
        <EmptyHint text="Volvé a Método — ahí corre G01–G09." />
      </div>
    );
  }

  if (!c.survey && !open) {
    return (
      <div>
        <SectionIntro kicker="Campo" title="Campo" body="Todavía no hay sesión de encuesta en este caso." />
        <EmptyHint text="Volvé a Método o esperá a que el instrumento se genere." />
      </div>
    );
  }

  const responses = c.survey?.responses_count ?? 0;
  const min = c.survey?.min_responses ?? 1;
  const minReached = responses >= min;
  const canForceRun =
    (minReached && c.case_status === "survey_open")
    || ["error", "synthesis_failed"].includes(c.case_status);

  return (
    <div>
      <SectionIntro
        kicker="Paso 03 · ahora"
        title="Campo"
        body="Única acción de este paso: abrir el enlace y responder. Al llegar al mínimo, la síntesis sigue sola."
      />

      <div
        className="cw-campo-stats"
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
          gap: 12,
          marginBottom: 20,
        }}
      >
        <Stat value={String(responses)} label="Respuestas" />
        <Stat value={String(min)} label="Mínimo" />
        <Stat value={String(c.survey?.question_count ?? "—")} label="Preguntas" />
      </div>

      {open && surveyUrl && (
        <div style={{ background: "#fff", border: "1px solid rgba(23,23,23,0.1)", padding: 20, marginBottom: 20 }}>
          <p style={metaLabel}>Enlace seguro</p>
          <div style={{ display: "flex", gap: 10, marginTop: 10, flexWrap: "wrap" }}>
            <input
              readOnly
              value={surveyUrl}
              style={{
                flex: "1 1 220px",
                minWidth: 0,
                padding: "12px 14px",
                border: "1px solid rgba(23,23,23,0.12)",
                fontSize: 12,
                fontFamily: "IBM Plex Mono, monospace",
                background: "#f4f1ea",
                color: "#171717",
              }}
            />
            <button
              type="button"
              onClick={onCopy}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 8,
                padding: "0 18px",
                background: "#171717",
                color: "#f4f1ea",
                border: "none",
                fontSize: 12,
                fontFamily: "IBM Plex Mono, monospace",
                cursor: "pointer",
              }}
            >
              <Copy size={13} /> {copied ? "Copiado" : "Copiar"}
            </button>
            <a
              href={surveyUrl}
              target="_blank"
              rel="noreferrer"
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 8,
                padding: "0 16px",
                border: "1px solid rgba(23,23,23,0.14)",
                color: "#171717",
                fontSize: 12,
                fontFamily: "IBM Plex Mono, monospace",
                textDecoration: "none",
                minHeight: 42,
              }}
            >
              <Send size={13} /> Abrir
            </a>
          </div>
        </div>
      )}

      {(c.survey?.role_labels?.length ?? 0) > 0 && (
        <div style={{ marginBottom: 20 }}>
          <p style={metaLabel}>Roles esperados</p>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: 10 }}>
            {(c.survey.role_labels as string[]).map((label: string) => (
              <span
                key={label}
                style={{
                  padding: "5px 10px",
                  fontSize: 11,
                  fontFamily: "IBM Plex Mono, monospace",
                  background: "#fff",
                  border: "1px solid rgba(23,23,23,0.12)",
                }}
              >
                {label}
              </span>
            ))}
          </div>
        </div>
      )}

      {minReached && c.case_status === "survey_open" && (
        <div
          style={{
            marginBottom: 16,
            padding: "12px 14px",
            borderLeft: "3px solid #56624b",
            background: "rgba(86,98,75,0.08)",
            fontSize: 13,
            color: "#3f4a3a",
          }}
        >
          Mínimo alcanzado ({responses}/{min}). La síntesis arranca automáticamente; no hace falta pulsar nada más.
        </div>
      )}

      {canForceRun && (
        <button
          type="button"
          onClick={onRun}
          disabled={runningDiag}
          style={{ ...ctaGhost, width: "100%", minHeight: 48, display: "inline-flex", justifyContent: "center" }}
        >
          {runningDiag ? <Loader2 size={16} style={{ animation: "spin 1s linear infinite" }} /> : <Cpu size={16} />}
          {runningDiag
            ? "Iniciando…"
            : c.case_status === "survey_open"
              ? "Forzar síntesis ahora"
              : "Reintentar síntesis manual"}
        </button>
      )}

      {responses > 0 && responses < min && (
        <p style={{ margin: "12px 0 0", fontSize: 12, color: "#9b6d4d", textAlign: "center" }}>
          Progreso {responses}/{min}. Cuando llegue al mínimo, la síntesis arranca sola.
        </p>
      )}

      {["running", "review_pending", "approved", "published"].includes(c.case_status) && (
        <div style={{ marginTop: 20, display: "flex", justifyContent: "flex-end" }}>
          <button type="button" onClick={onGoSintesis} style={ctaPrimary}>
            Ver síntesis →
          </button>
        </div>
      )}
    </div>
  );
}

function Stat({ value, label }: { value: string; label: string }) {
  return (
    <div style={{ background: "#fff", border: "1px solid rgba(23,23,23,0.1)", padding: "18px 16px", textAlign: "center" }}>
      <p style={{ margin: 0, fontSize: 36, fontFamily: "Cormorant Garamond, Georgia, serif", color: "#171717", lineHeight: 1 }}>
        {value}
      </p>
      <p style={{ margin: "8px 0 0", fontSize: 10, fontFamily: "IBM Plex Mono, monospace", color: "#706f69", letterSpacing: "0.06em" }}>
        {label.toUpperCase()}
      </p>
    </div>
  );
}

function SelloSection({
  c,
  canApprove,
  reviewComment,
  onReviewComment,
  onApprove,
  approving,
  approveError,
  onGo,
}: {
  c: any;
  canApprove: boolean;
  reviewComment: string;
  onReviewComment: (v: string) => void;
  onApprove: (action: "approve" | "reject") => void;
  approving: boolean;
  approveError?: boolean;
  onGo?: (s: WorkspaceSection) => void;
}) {
  const [showTech, setShowTech] = useState(false);
  const fusion = c.fusion_result ?? {};
  const thesis = String(fusion.executive_thesis ?? "").trim();
  const nextStep = String(fusion.recommended_next_step ?? "").trim();
  const phenName =
    c.phenomenon?.summary?.phenomenon_named ||
    c.phenomenon?.named_phenomenon ||
    "—";
  const responses = c.survey?.responses_count ?? 0;
  const sealed = c.case_status === "approved" || c.case_status === "published";
  const rejected = c.case_status === "rejected";

  const stages = (c.stages ?? c.pipeline_stages ?? []) as Array<{
    tool_name?: string;
    status?: string;
    recovery?: string;
    model_used?: string;
    output?: Record<string, unknown> | null;
  }>;
  const recoveredStages = stages
    .filter((s) => {
      if (s.status !== "completed") return false;
      const out = s.output && typeof s.output === "object" ? s.output : null;
      const coherence = Boolean(out && out._coherence_recovery);
      const anchorFb = s.recovery === "case_anchor_fallback";
      const modelFb = typeof s.model_used === "string" && /fallback/i.test(s.model_used);
      return coherence || anchorFb || modelFb;
    })
    .map((s) => {
      const out = s.output && typeof s.output === "object" ? s.output : null;
      const reason =
        (out && String(out._coherence_recovery || "").trim()) ||
        (s.recovery === "case_anchor_fallback" ? "Anclado al caso tras desvío (fallback)" : "") ||
        (typeof s.model_used === "string" && /fallback/i.test(s.model_used)
          ? `Modelo de recuperación: ${s.model_used}`
          : "Tramo reconstruido automáticamente");
      return {
        tool: String(s.tool_name || "etapa"),
        reason: reason.length > 160 ? `${reason.slice(0, 158)}…` : reason,
      };
    });

  const checks = [
    { ok: Boolean(c.client_name), label: "Encargo del cliente cargado" },
    {
      ok: Boolean(c.phenomenon?.summary?.phenomenon_named || c.phenomenon?.named_phenomenon),
      label: c.phenomenon?.summary?.phenomenon_named || c.phenomenon?.named_phenomenon
        ? `Fenómeno: ${phenName}`
        : "Fenómeno nombrado (requerido)",
    },
    { ok: responses > 0, label: `${responses} respuesta(s) de campo` },
    { ok: Boolean(thesis || fusion.scoring), label: "Síntesis con hallazgos listos" },
  ];

  return (
    <div>
      <SectionIntro
        kicker="Tu firma profesional"
        title="Sello"
        body="Confirmás que la lectura del caso es defendible ante el cliente. Con tu firma queda habilitada la descarga del informe."
      />

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "minmax(0, 1.15fr) minmax(240px, 0.85fr)",
          gap: 20,
          alignItems: "start",
        }}
        className="cw-sello-grid"
      >
        <div style={{ background: "#fff", border: "1px solid rgba(23,23,23,0.12)", padding: 28 }}>
          <p style={{ margin: 0, fontSize: 11, fontFamily: "IBM Plex Mono, monospace", color: "#9b6d4d", letterSpacing: "0.08em" }}>
            ¿QUÉ ESTÁS APROBANDO?
          </p>
          <h3
            style={{
              margin: "10px 0 0",
              fontSize: 26,
              fontFamily: "Cormorant Garamond, Georgia, serif",
              fontWeight: 500,
              color: "#171717",
              lineHeight: 1.2,
            }}
          >
            {sealed
              ? "Caso sellado"
              : rejected
                ? "Caso rechazado"
                : canApprove
                  ? "Revisá y sellá el diagnóstico"
                  : "Todavía no hay nada que sellar"}
          </h3>
          <p style={{ margin: "12px 0 0", fontSize: 14, color: "#54534d", lineHeight: 1.55, maxWidth: 520 }}>
            {sealed
              ? "Ya firmaste. Podés abrir Mapa o Documentos cuando quieras."
              : rejected
                ? "Quedó marcado como rechazado. Revisá el comentario, corregí en Síntesis o Método si hace falta, y volvé a sellar acá."
                : canApprove
                  ? "Estás confirmando coherencia consultiva: dolor, método, campo y síntesis. No estás firmando un botón de descarga."
                  : c.case_status === "running"
                    ? "La síntesis sigue corriendo. Cuando termine, volvé acá."
                    : "Faltan piezas (método, campo o síntesis) para poder firmar."}
          </p>

          <ul style={{ margin: "22px 0 0", padding: 0, listStyle: "none", display: "grid", gap: 10 }}>
            {checks.map((ch) => (
              <li
                key={ch.label}
                style={{
                  display: "flex",
                  gap: 10,
                  alignItems: "flex-start",
                  fontSize: 13,
                  color: ch.ok ? "#2f3a2c" : "#706f69",
                  lineHeight: 1.4,
                }}
              >
                <span
                  style={{
                    width: 18,
                    height: 18,
                    borderRadius: 999,
                    flexShrink: 0,
                    marginTop: 1,
                    background: ch.ok ? "rgba(86,98,75,0.15)" : "rgba(23,23,23,0.06)",
                    color: ch.ok ? "#56624b" : "#9aa3ad",
                    display: "inline-flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: 11,
                  }}
                >
                  {ch.ok ? "✓" : "·"}
                </span>
                <span>{ch.label}</span>
              </li>
            ))}
          </ul>

          {thesis && (
            <div
              style={{
                marginTop: 24,
                padding: "16px 18px",
                background: "rgba(244,241,234,0.65)",
                borderLeft: "3px solid #9b6d4d",
              }}
            >
              <p style={{ margin: 0, fontSize: 10, fontFamily: "IBM Plex Mono, monospace", color: "#9b6d4d", letterSpacing: "0.08em" }}>
                TESIS DEL CASO
              </p>
              <p style={{ margin: "10px 0 0", fontSize: 15, fontFamily: "Cormorant Garamond, Georgia, serif", lineHeight: 1.45, color: "#171717" }}>
                {thesis.length > 420 ? `${thesis.slice(0, 418)}…` : thesis}
              </p>
              {nextStep && (
                <p style={{ margin: "12px 0 0", fontSize: 12, color: "#54534d", lineHeight: 1.45 }}>
                  Próximo paso sugerido: {nextStep.length > 180 ? `${nextStep.slice(0, 178)}…` : nextStep}
                </p>
              )}
            </div>
          )}

          {canApprove && (
            <div style={{ marginTop: 22, display: "grid", gap: 10 }}>
              {recoveredStages.length > 0 && (
                <div
                  role="status"
                  style={{
                    padding: "14px 16px",
                    background: "rgba(155, 109, 77, 0.1)",
                    border: "1px solid rgba(155, 109, 77, 0.45)",
                    borderLeft: "3px solid #9b6d4d",
                  }}
                >
                  <p
                    style={{
                      margin: 0,
                      fontSize: 11,
                      fontFamily: "IBM Plex Mono, monospace",
                      color: "#9b6d4d",
                      letterSpacing: "0.06em",
                    }}
                  >
                    ETAPAS RECUPERADAS AUTOMÁTICAMENTE
                  </p>
                  <p style={{ margin: "8px 0 0", fontSize: 13, color: "#3d3429", lineHeight: 1.45 }}>
                    Firmar implica aceptar una lectura con tramos reconstruidos. Revisá estos agentes antes de
                    sellar:
                  </p>
                  <ul style={{ margin: "10px 0 0", padding: "0 0 0 18px", display: "grid", gap: 6 }}>
                    {recoveredStages.map((r) => (
                      <li key={r.tool} style={{ fontSize: 12, color: "#54534d", lineHeight: 1.4 }}>
                        <span style={{ fontFamily: "IBM Plex Mono, monospace", color: "#171717" }}>
                          {r.tool}
                        </span>
                        {" — "}
                        {r.reason}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              <label style={{ display: "grid", gap: 6 }}>
                <span style={{ fontSize: 11, fontFamily: "IBM Plex Mono, monospace", color: "#706f69" }}>
                  Nota para el registro (opcional)
                </span>
                <textarea
                  value={reviewComment}
                  onChange={(e) => onReviewComment(e.target.value)}
                  placeholder="Ej.: Lectura coherente con el campo; listo para firmar."
                  rows={3}
                  style={{
                    width: "100%",
                    boxSizing: "border-box",
                    border: "1px solid rgba(23,23,23,0.16)",
                    padding: "12px",
                    background: "#fff",
                    color: "#171717",
                    fontFamily: "Manrope, sans-serif",
                    fontSize: 13,
                    resize: "vertical",
                  }}
                />
              </label>
              <button
                type="button"
                onClick={() => onApprove("approve")}
                disabled={approving}
                style={{
                  ...ctaPrimary,
                  background: "#56624b",
                  width: "100%",
                  minHeight: 48,
                }}
              >
                <CheckCircle size={14} />
                {approving ? "Sellando…" : "Aprobar lectura del caso"}
              </button>
              <button
                type="button"
                onClick={() => onApprove("reject")}
                disabled={approving}
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: 8,
                  minHeight: 40,
                  background: "transparent",
                  border: "1px solid rgba(139,58,58,0.35)",
                  color: "#8b3a3a",
                  fontSize: 12,
                  fontFamily: "IBM Plex Mono, monospace",
                  cursor: "pointer",
                }}
              >
                <X size={12} /> Rechazar lectura
              </button>
              {approveError && (
                <p style={{ margin: 0, color: "#8b3a3a", fontSize: 12 }}>
                  No se pudo registrar la decisión. Reintentá.
                </p>
              )}
            </div>
          )}

          {sealed && onGo && (
            <div style={{ marginTop: 22, display: "flex", gap: 10, flexWrap: "wrap" }}>
              <button type="button" onClick={() => onGo("mapa")} style={ctaPrimary}>
                <Map size={14} /> Explorar mapa
              </button>
              <button type="button" onClick={() => onGo("docs")} style={ctaGhost}>
                <FileText size={14} /> Abrir documentos
              </button>
            </div>
          )}
        </div>

        <aside style={{ display: "grid", gap: 14 }}>
          <div style={{ background: "#222522", color: "#f4f1ea", padding: 20 }}>
            <p style={{ margin: 0, fontSize: 10, fontFamily: "IBM Plex Mono, monospace", color: "rgba(244,241,234,0.45)", letterSpacing: "0.08em" }}>
              VISTAS DEL SISTEMA
            </p>
            <ul style={{ margin: "14px 0 0", padding: "0 0 0 18px", display: "grid", gap: 10, fontSize: 13, lineHeight: 1.4 }}>
              <li>Método — fenómeno y TRIZ (núcleo)</li>
              <li>Campo — evidencia</li>
              <li>Síntesis — hallazgos</li>
              <li style={{ fontWeight: 600 }}>Sello — tu firma</li>
              <li>Mapa / Documentos — explorar</li>
            </ul>
          </div>

          <div style={{ border: "1px solid rgba(23,23,23,0.12)", padding: 16, background: "#fff" }}>
            <p style={{ margin: 0, fontSize: 12, color: "#54534d", lineHeight: 1.5 }}>
              Si la tesis no sostiene el dolor del encargo, rechazá y corregí antes de firmar.
            </p>
          </div>
        </aside>
      </div>

      <div style={{ marginTop: 28 }}>
        <button
          type="button"
          onClick={() => setShowTech((v) => !v)}
          style={{
            background: "transparent",
            border: "none",
            padding: 0,
            fontSize: 11,
            fontFamily: "IBM Plex Mono, monospace",
            color: "#706f69",
            cursor: "pointer",
            textDecoration: "underline",
            textUnderlineOffset: 3,
          }}
        >
          {showTech ? "Ocultar detalle técnico" : "Ver detalle técnico (gobernanza / evidencia)"}
        </button>
        {showTech && (
          <div style={{ marginTop: 14, display: "grid", gap: 12 }}>
            <ProGovernancePanel caseData={c} />
            <ProExecutionMetrics caseData={c} />
            {(c.evidence ?? []).length > 0 && (
              <div>
                <p style={metaLabel}>Evidencia · {c.evidence.length}</p>
                <div style={{ marginTop: 10, display: "grid", gap: 1, background: "rgba(23,23,23,0.1)" }}>
                  {c.evidence.map((e: any, i: number) => (
                    <div
                      key={i}
                      style={{
                        background: "#fff",
                        padding: "12px 14px",
                        display: "grid",
                        gridTemplateColumns: "minmax(120px, 180px) 1fr 80px 110px",
                        gap: 10,
                        alignItems: "center",
                        fontSize: 11,
                        fontFamily: "IBM Plex Mono, monospace",
                      }}
                    >
                      <span style={{ color: "#9b6d4d" }}>{e.event_type}</span>
                      <span style={{ color: "#706f69", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                        {e.trace_id ?? "—"}
                      </span>
                      <span style={{ color: e.outcome === "PERMIT" ? "#56624b" : "#9b6d4d" }}>{e.outcome ?? "—"}</span>
                      <span style={{ color: "#706f69" }}>{formatDate(e.created_at)}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
