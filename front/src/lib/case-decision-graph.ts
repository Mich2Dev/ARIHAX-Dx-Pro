/**
 * Traza auditable DX del caso — mapa que un consultor puede inspeccionar.
 *
 * Capas: Encargo → Método (G01–G09 + Φ opcional) → Campo → Síntesis (G10–G14) → Informe → Sello
 * DX = arquitectura de resolución: agentes, evidencia de campo, síntesis y firma humana.
 *
 * Cada nodo carga dato real del caso con peso, fuente y explicación DX (qué / por qué).
 */

export type NodeKind =
  | "material"
  | "hypothesis"
  | "epoche"
  | "lens"
  | "phenomenon"
  | "triz"
  | "motor"
  | "localize"
  | "kill"
  | "field"
  | "stage"
  | "finding"
  | "document"
  | "gate"
  | "seal"
  | "evidence";

export type NodeStatus = "idle" | "pending" | "running" | "done" | "failed";
export type Activation = "past" | "current" | "future" | "blocked";

export type DxExplain = {
  /** Resumen corto de lo que ocurrió */
  what: string;
  /** Por qué importa — solo si aporta al caso, no manual genérico */
  why: string;
  /** Capa DX en lenguaje humano */
  layer: string;
  /** Hechos del caso (hallazgos, hipótesis, scores…) — lo que el operador vino a leer */
  items?: string[];
};

export type NetNode = {
  id: string;
  kind: NodeKind;
  label: string;
  short: string;
  status: NodeStatus;
  activation: Activation;
  layerIndex: number;
  layerName: string;
  detail: string;
  signal: string;
  /** 0–1: confianza / impacto / peso auditable */
  weight: number;
  /** ruta de dato (para transparencia) */
  source: string;
  bornAt: number;
  visible: boolean;
  meta: Record<string, string | number | boolean | null>;
  position: [number, number, number];
  dx?: DxExplain;
};

export type Synapse = {
  id: string;
  from: string;
  to: string;
  weight: number;
  live: boolean;
  visible: boolean;
};

export type NeuralCaseGraph = {
  nodes: NetNode[];
  synapses: Synapse[];
  layerLabels: {
    index: number;
    name: string;
    azimuth: number;
    centroid: [number, number, number];
  }[];
  cursorId: string | null;
  progress: number;
  phaseLabel: string;
  methodCoverage: number;
  stats: {
    units: number;
    visible: number;
    live: number;
    gates: number;
    clientName: string;
    caseStatus: string;
  };
};

const LAYER_NAMES = ["Encargo", "Método", "Campo", "Síntesis", "Informe", "Sello"];
const SPHERE_R = 5.5;

const SEVEN_LENSES = [
  { id: "ver", tradition: "Husserl–Heidegger", verb: "Ver" },
  { id: "interpretar", tradition: "Gadamer", verb: "Interpretar" },
  { id: "ampliar", tradition: "B. de Sousa Santos", verb: "Ampliar" },
  { id: "localizar", tradition: "Luhmann", verb: "Localizar" },
  { id: "proteger", tradition: "Benjamin", verb: "Proteger" },
  { id: "resolver", tradition: "TRIZ–Salamatov", verb: "Resolver" },
  { id: "transformar", tradition: "Dewey", verb: "Transformar" },
] as const;

const STAGE_LABELS: Record<string, string> = {
  g01_receptor: "Recepción del caso",
  g02_configurador: "Configuración",
  g03_cienciometro: "Cienciometría",
  g04_cartografo: "Cartografía",
  g05_brechas: "Brechas",
  g06_bpmn_architect: "Arquitectura AS-IS",
  g07_cuellos: "Cuellos de botella",
  g08_optimizador: "Optimización",
  bpmn_generator: "Diagrama BPMN",
  g09a_preguntas: "Arquitectura de preguntas",
  g09b_ramificacion: "Ramificación",
  g09c_validacion: "Validación del instrumento",
  g10a_scoring: "Scoring",
  g10b_psicometria: "Psicometría",
  g11a_bayesiano: "Bayes",
  g11b_nlp: "Texto libre",
  irr_calculator: "IRR",
  scoring_engine: "Normalización",
  g12_hallazgos: "Hallazgos",
  g13_redactor: "Redacción",
  g14_qa_control: "QA",
};

const DESIGN_TOOLS = [
  "g01_receptor",
  "g02_configurador",
  "g03_cienciometro",
  "g04_cartografo",
  "g05_brechas",
  "g06_bpmn_architect",
  "g07_cuellos",
  "g08_optimizador",
  "bpmn_generator",
  "g09a_preguntas",
  "g09b_ramificacion",
  "g09c_validacion",
] as const;

const EVIDENCE_DX: Record<string, { label: string; what: string; why: string }> = {
  case_created: {
    label: "Caso abierto en DX",
    what: "Se registró el encargo (cliente, dominio, síntoma, hipótesis) y arrancó el ciclo Pro.",
    why: "Sin este ancla no hay traza: todo lo demás se audita contra este momento.",
  },
  survey_generation_started: {
    label: "Diseño de instrumento iniciado",
    what: "Los agentes de Método (G01–G09) empezaron a construir la encuesta del caso.",
    why: "Es la arquitectura DX: el instrumento no se inventa a mano; se deriva del encargo.",
  },
  research_design_started: {
    label: "Arquitectura metodológica en curso",
    what: "G01–G08 mapearon proceso, brechas y cuellos antes de preguntar en Campo.",
    why: "Así el campo mide el proceso real, no una encuesta genérica.",
  },
  research_design_completed: {
    label: "Arquitectura metodológica lista",
    what: "Quedó el diseño AS-IS / brechas / optimización listo para armar preguntas.",
    why: "Checkpoint: el método ya puede convertirse en instrumento.",
  },
  survey_instrument_validated: {
    label: "Instrumento validado",
    what: "G09 validó integridad y ramificación; la encuesta quedó lista para Campo.",
    why: "Sin validación no se abre el enlace: coherencia antes de pedir respuestas.",
  },
  diagnostic_auto_started: {
    label: "Síntesis arrancó sola",
    what: "Al alcanzar el mínimo de respuestas, DX lanzó G10–G14 sin botón humano.",
    why: "Transparencia del contrato: Campo humano → síntesis automática.",
  },
  diagnostic_started: {
    label: "Síntesis iniciada",
    what: "Se cerró la encuesta y corrió el pipeline de análisis (scores, Bayes, hallazgos, QA).",
    why: "Aquí el sistema convierte evidencia de campo en lectura defendible.",
  },
  diagnostic_evaluation: {
    label: "Evaluación consolidada",
    what: "Se fusionaron scores, hallazgos y tesis en el resultado del caso.",
    why: "Es el paquete que el consultor revisa antes del sello.",
  },
  approval_action: {
    label: "Decisión humana registrada",
    what: "Un consultor aprobó o rechazó la lectura del caso (sello HIL).",
    why: "Única firma humana obligatoria: habilita o frena la entrega al cliente.",
  },
  cryptographic_seal: {
    label: "Sello criptográfico",
    what: "Quedó registrado el hash/traza de la aprobación para auditoría.",
    why: "Prueba de integridad: qué se selló y cuándo.",
  },
  deliverables_generated: {
    label: "Informe generado",
    what: "DX produjo PDF/DOCX/MD a partir de la síntesis sellada.",
    why: "El cliente recibe el artefacto; la traza queda en el mapa.",
  },
};

/** Explicación DX para el panel de detalle (siempre en español claro). */
export function dxExplain(n: NetNode): DxExplain {
  if (n.dx) return n.dx;
  switch (n.kind) {
    case "material":
      return {
        layer: "Encargo",
        what: n.detail,
        why: "Material bruto del cliente. DX no decide aquí: solo lee.",
      };
    case "hypothesis":
      return {
        layer: "Encargo",
        what: n.detail,
        why: "Sospechas iniciales que Campo y Bayes van a confirmar o refutar.",
      };
    case "stage":
      return {
        layer: n.layerName.includes("Método") || n.id.includes("g0") ? "Método DX" : "Síntesis DX",
        what: n.detail,
        why: n.signal || "Agente del pipeline que deja traza medible (tiempo, tokens, salida).",
      };
    case "field":
      return {
        layer: "Campo",
        what: n.detail,
        why: "Única evidencia humana masiva del ciclo: respuestas reales.",
      };
    case "finding":
      return {
        layer: "Síntesis",
        what: n.detail,
        why: "Salida que el consultor defiende ante el cliente.",
      };
    case "document":
      return {
        layer: "Informe",
        what: n.detail,
        why: "Artefacto descargable; no reemplaza la traza de agentes.",
      };
    case "seal":
      return {
        layer: "Sello HIL",
        what: n.detail,
        why: "Gobernanza humana: sin esto no hay entrega.",
      };
    case "evidence":
      return {
        layer: "Bitácora DX",
        what: n.detail,
        why: "Registro automático de hitos. No es tu aprobación del informe.",
      };
    case "phenomenon":
      return {
        layer: "Fenómeno · núcleo Dx",
        what: n.detail,
        why: "Sin fenómeno nombrado el ciclo no abre Campo.",
      };
    default:
      return {
        layer: n.layerName || "DX",
        what: n.detail,
        why: n.signal || "Nodo de la arquitectura de resolución del caso.",
      };
  }
}

/** Fuente legible para el consultor (nunca rutas/tablas/códigos de agente). */
export function humanSourceLabel(source: string): string {
  const s = (source || "").trim();
  if (!s || s === "—") return "Registro del caso";
  const map: Record<string, string> = {
    "pro_cases.client_name + input_payload": "Ficha del encargo",
    "input_payload.symptom": "Síntoma del intake",
    "input_payload.paquete_hipotesis": "Hipótesis del intake",
    "input_payload.phenomenon_analysis.p02_epoche": "Análisis · epojé",
    "phenomenon_analysis.p03_convergence": "Análisis · siete puntas",
    "phenomenon_analysis.summary.phenomenon_named": "Fenómeno nombrado",
    "phenomenon_analysis.p04_contradiction.technical_contradiction": "Contradicción técnica (TRIZ)",
    "phenomenon_analysis.p04_contradiction.physical_contradiction": "Contradicción física (TRIZ)",
    "phenomenon_analysis.summary.resolution_motor": "Motor de resolución",
    "phenomenon_analysis.p06_kill_critic": "Kill critic",
    "pro_survey_sessions": "Instrumento de campo",
    "pro_survey_responses": "Respuestas de encuesta",
    fusion_result: "Síntesis consolidada",
    "pipeline_error / fusion_result.error": "Error de ejecución",
    "download/phenomenon-*": "Documento de método",
    "deliverables / render_result": "Informe ejecutivo",
    "pro_cases.approval_status / case_status": "Sello humano",
    "pro_cases.pmel_outcome + trace_id": "Gobernanza del ciclo",
    "pro_evidence": "Registro de evidencia",
  };
  if (map[s]) return map[s];
  if (s.startsWith("pipeline_stages.")) {
    const tool = s.replace("pipeline_stages.", "");
    return `Etapa de síntesis · ${STAGE_LABELS[tool] || "análisis"}`;
  }
  if (/^[a-z0-9_.]+$/i.test(s) && (s.includes("_") || s.includes("."))) {
    return "Registro interno del caso";
  }
  return s;
}

function clip(s: unknown, n: number) {
  const t = String(s ?? "").trim();
  if (!t) return "—";
  return t.length <= n ? t : `${t.slice(0, n - 1)}…`;
}

function confWeight(c: unknown): number {
  const s = String(c ?? "").toUpperCase();
  if (s.includes("ALTA") || s === "HIGH") return 0.92;
  if (s.includes("BAJA") || s === "LOW") return 0.38;
  return 0.62;
}

function spherePos(
  layer: number,
  i: number,
  n: number,
  opts?: { core?: boolean; rScale?: number }
): [number, number, number] {
  if (opts?.core) return [0, 0.08, 0];
  const lon = -Math.PI * 0.9 + (layer / Math.max(LAYER_NAMES.length - 1, 1)) * Math.PI * 1.8;
  const latSpan = Math.min(Math.PI * 0.7, 0.22 + n * 0.1);
  const lat = n <= 1 ? 0 : -latSpan / 2 + (i / Math.max(n - 1, 1)) * latSpan;
  const r = SPHERE_R * (opts?.rScale ?? 1);
  return [
    r * Math.cos(lat) * Math.sin(lon),
    r * Math.sin(lat),
    r * Math.cos(lat) * Math.cos(lon),
  ];
}

function layerAzimuth(layer: number): number {
  return -Math.PI * 0.9 + (layer / Math.max(LAYER_NAMES.length - 1, 1)) * Math.PI * 1.8;
}

function layerCentroid(layer: number): [number, number, number] {
  return spherePos(layer, 0, 1);
}

function stPhen(p: any): NodeStatus {
  const s = p?.status;
  if (s === "running") return "running";
  if (s === "failed" || s === "error") return "failed";
  if (s === "completed" || s === "completed_with_warnings") return "done";
  return p?.summary?.phenomenon_named ? "done" : "idle";
}

function phaseDone(full: any, key: string): boolean {
  if (!full) return false;
  const block = full[key];
  return Boolean(block && (typeof block !== "object" || Object.keys(block).length > 0));
}

function activationOf(status: NodeStatus, isCursor: boolean): Activation {
  if (status === "failed") return "blocked";
  if (isCursor || status === "running") return "current";
  if (status === "done") return "past";
  return "future";
}

export function activationColor(a: Activation): string {
  switch (a) {
    case "past":
      return "#6e7a68";
    case "current":
      return "#9b6d4d";
    case "blocked":
      return "#8b3a3a";
    default:
      return "#706f69";
  }
}

export function statusLabelEs(s: NodeStatus): string {
  switch (s) {
    case "running":
      return "En curso";
    case "done":
      return "Registrado";
    case "failed":
      return "Bloqueado";
    case "pending":
      return "Pendiente";
    default:
      return "Sin dato aún";
  }
}

/** Etiqueta de estado con contexto: idle de fenómeno opcional ≠ fallo del caso. */
export function nodeStatusLabelEs(n: Pick<NetNode, "status" | "kind" | "meta">): string {
  if (n.meta?.optional_skipped) return "Omitido · opcional";
  if (n.meta?.optional_omitted && n.kind === "phenomenon") return "Omitido · opcional";
  return statusLabelEs(n.status);
}

function lensFindings(full: any): Map<string, string> {
  const map = new Map<string, string>();
  const conv = full?.p03_convergence || {};
  const lenses: any[] = conv.lenses_used || conv.lenses || conv.findings_by_lens || [];
  lenses.forEach((L: any, i: number) => {
    const id = String(L.id || L.lens_id || SEVEN_LENSES[i]?.id || "").toLowerCase();
    const finding = L.finding || L.hallazgo || L.result || L.summary || "";
    if (finding && id) map.set(id, String(finding));
    const trad = String(L.tradition || L.name || "").toLowerCase();
    SEVEN_LENSES.forEach((S) => {
      if (trad.includes(S.id) || trad.includes(S.verb.toLowerCase())) {
        if (finding) map.set(S.id, String(finding));
      }
    });
  });
  return map;
}

function unwrapStageOutput(output: any): any {
  if (!output || typeof output !== "object") return {};
  return output.output ?? output.result ?? output;
}

function findingLine(f: any, i: number): string {
  const text = String(f?.finding || f?.hallazgo || f?.title || f?.summary || "").trim();
  if (!text) return "";
  const pri = String(f?.priority || "").trim();
  const id = String(f?.id || `F${String(i + 1).padStart(2, "0")}`);
  return pri ? `${id} · ${pri} — ${text}` : `${id} — ${text}`;
}

/** Resumen auditable de un agente G01–G09 (para panel clickeable en Fenómeno). */
export function explainDesignStage(
  tool: string,
  stageOutput: any,
  research: Record<string, any> = {},
): { what: string; why: string; items: string[] } {
  return designDxContent(tool, stageOutput, research);
}

/** Resumen auditable de un agente G10–G14 / IRR / scoring (Síntesis). */
export function explainSynthesisStage(
  tool: string,
  stageOutput: any,
): { what: string; why: string; items: string[] } {
  return stageDxContent(tool, stageOutput);
}

/** Contenido auditable del nodo de síntesis: hechos del caso, no el manual del módulo. */
function stageDxContent(tool: string, output: any): { what: string; why: string; items: string[] } {
  const raw = unwrapStageOutput(output);
  switch (tool) {
    case "g10a_scoring": {
      const overall = raw.scoring_summary?.overall_score ?? raw.overall_score;
      const dims = raw.scoring_summary?.by_dimension || raw.dimension_scores || raw.scores_by_dimension || {};
      const fmtDim = (k: string, v: unknown): string => {
        if (v == null) return `${k}: —`;
        if (typeof v === "number" || typeof v === "string") return `${k}: ${v}`;
        if (typeof v === "object") {
          const o = v as Record<string, unknown>;
          const score = o.score ?? o.overall ?? o.value ?? o.mean ?? o.avg;
          const label = String(o.dimension || o.name || o.label || k);
          return score != null ? `${label}: ${score}` : `${label}: ${clip(JSON.stringify(o), 80)}`;
        }
        return `${k}: ${String(v)}`;
      };
      const items = Array.isArray(dims)
        ? dims.slice(0, 6).map((d: any, i: number) => fmtDim(String(d?.dimension || d?.name || i), d))
        : Object.entries(dims as Record<string, unknown>)
            .slice(0, 6)
            .map(([k, v]) => fmtDim(k, v));
      return {
        what: overall != null ? `Score global ${overall}/100` : "Matrices de scoring sin score global",
        why: "Es la madurez medida en Campo — base numérica de los hallazgos.",
        items,
      };
    }
    case "g10b_psicometria": {
      const a = raw.cronbach_alpha_overall;
      return {
        what: a != null ? `α Cronbach = ${a}` : "Psicometría sin α global",
        why: "Si la fiabilidad es baja, los scores no sostienen el sello.",
        items: [],
      };
    }
    case "g11a_bayesiano": {
      const conf = (raw.confirmed_hypotheses || []).map((h: any) =>
        typeof h === "string" ? `Confirmada: ${h}` : `Confirmada: ${h?.id || h?.hypothesis || h?.name || JSON.stringify(h).slice(0, 80)}`
      );
      const rej = (raw.rejected_hypotheses || []).map((h: any) =>
        typeof h === "string" ? `Rechazada: ${h}` : `Rechazada: ${h?.id || h?.hypothesis || h?.name || JSON.stringify(h).slice(0, 80)}`
      );
      const items = [...conf, ...rej].slice(0, 8);
      return {
        what: items.length
          ? `${conf.length} confirmadas · ${rej.length} rechazadas`
          : "Bayes sin hipótesis listadas",
        why: "Cierra o mata las sospechas del Encargo con evidencia de Campo.",
        items,
      };
    }
    case "g11b_nlp": {
      const themes = raw.themes || raw.topics || raw.hidden_problems || [];
      const items = (Array.isArray(themes) ? themes : [])
        .slice(0, 6)
        .map((t: any) => (typeof t === "string" ? t : t?.theme || t?.label || t?.problem || ""))
        .filter(Boolean);
      return {
        what: items.length ? `${items.length} temas en texto libre` : "NLP sin temas extraídos",
        why: "Saca fricción que el scoring cerrado no ve.",
        items,
      };
    }
    case "irr_calculator": {
      const a = raw.krippendorff_alpha ?? raw.alpha ?? raw.irr;
      return {
        what: a != null ? `α inter-evaluador = ${a}` : "IRR sin α",
        why: "Si los roles no coinciden, el hallazgo no es estable.",
        items: [],
      };
    }
    case "g12_hallazgos": {
      const matrix = raw.findings_matrix || raw.findings || [];
      const items = (Array.isArray(matrix) ? matrix : [])
        .map((f: any, i: number) => findingLine(f, i))
        .filter(Boolean)
        .slice(0, 8);
      return {
        what: items.length
          ? `${items.length} hallazgos priorizados — leé el listado`
          : "Sin matriz de hallazgos en este output",
        why: "Esto es lo que defendés en Sello: el texto del hallazgo, no el contador.",
        items,
      };
    }
    case "g13_redactor": {
      const thesis = raw.executive_thesis || raw.executive_summary || raw.summary;
      const items = thesis ? [clip(thesis, 320)] : [];
      return {
        what: items.length ? "Tesis / resumen ejecutivo generado" : "Redactor sin tesis visible",
        why: "Es el relato que llega al cliente tras el sello.",
        items,
      };
    }
    case "g14_qa_control": {
      const score = raw.qa_score;
      const issues = raw.issues || raw.flags || raw.blocking_reasons || [];
      const items = (Array.isArray(issues) ? issues : [])
        .slice(0, 5)
        .map((x: any) => (typeof x === "string" ? x : x?.message || x?.reason || ""))
        .filter(Boolean);
      return {
        what: score != null ? `QA ${score}/100` : "Control de calidad",
        why: "Gate interno antes de render; no reemplaza tu sello HIL.",
        items,
      };
    }
    default:
      return {
        what: STAGE_LABELS[tool] || tool,
        why: "Etapa del pipeline de síntesis.",
        items: [],
      };
  }
}

/** Contenido auditable de agentes G01–G09: hechos del caso, no “aportó su pieza”. */
function designDxContent(
  tool: string,
  stageOutput: any,
  research: Record<string, any>,
): { what: string; why: string; items: string[] } {
  const raw = unwrapStageOutput(stageOutput) || {};
  const fromResearch = research?.[tool];
  const data =
    Object.keys(raw).length > 0
      ? raw
      : unwrapStageOutput(fromResearch);

  const label = STAGE_LABELS[tool] || tool;

  switch (tool) {
    case "g01_receptor": {
      const org = data.organization_name || data.client_name || data.normalized_client;
      const symptom = data.symptom || data.objective || data.declared_problem;
      const items = [
        org ? `Organización: ${org}` : "",
        symptom ? `Síntoma leído: ${clip(symptom, 160)}` : "",
        data.sector ? `Sector: ${data.sector}` : "",
        data.subprocess ? `Subproceso: ${data.subprocess}` : "",
      ].filter(Boolean);
      return {
        what: items.length ? "Recepción normalizó el encargo" : `${label} sin detalle persistido`,
        why: "Es el ancla: todo lo demás se audita contra este material.",
        items,
      };
    }
    case "g02_configurador": {
      const roles = data.roles || data.role_set || data.survey_roles || [];
      const dims = data.dimensions || data.dimension_set || [];
      const items = [
        ...(Array.isArray(roles) ? roles.slice(0, 5).map((r: any) => `Rol: ${typeof r === "string" ? r : r?.label || r?.id}`) : []),
        ...(Array.isArray(dims) ? dims.slice(0, 5).map((d: any) => `Dimensión: ${typeof d === "string" ? d : d?.label || d?.id}`) : []),
      ].filter(Boolean);
      return {
        what: items.length ? "Configuró roles y dimensiones del instrumento" : `${label} sin detalle`,
        why: "Define quién responde y qué se mide en Campo.",
        items,
      };
    }
    case "g03_cienciometro": {
      const papers = data.papers || data.sources || data.references || [];
      const items = (Array.isArray(papers) ? papers : [])
        .slice(0, 5)
        .map((p: any) => (typeof p === "string" ? p : p?.title || p?.citation || ""))
        .filter(Boolean)
        .map((t: string) => clip(t, 120));
      return {
        what: items.length ? `${items.length} referencias de marco` : data.summary ? clip(data.summary, 200) : `${label} sin detalle`,
        why: "Ancla el caso en evidencia externa, no en intuición.",
        items: items.length ? items : data.summary ? [clip(data.summary, 200)] : [],
      };
    }
    case "g04_cartografo": {
      const bens = data.benchmarks || data.sector_benchmarks || data.peers || [];
      const items = (Array.isArray(bens) ? bens : [])
        .slice(0, 5)
        .map((b: any) => (typeof b === "string" ? b : b?.name || b?.metric || b?.label || ""))
        .filter(Boolean);
      return {
        what: items.length ? `Cartografía con ${items.length} anclas de sector` : data.summary ? clip(data.summary, 200) : `${label} sin detalle`,
        why: "Ubica el proceso frente al sector antes de preguntar.",
        items: items.length ? items : data.map_summary ? [clip(data.map_summary, 200)] : [],
      };
    }
    case "g05_brechas": {
      const gaps = data.gaps || data.brechas || data.gap_list || [];
      const items = (Array.isArray(gaps) ? gaps : [])
        .slice(0, 6)
        .map((g: any, i: number) => {
          if (typeof g === "string") return g;
          const name = g?.name || g?.gap || g?.title || `Brecha ${i + 1}`;
          const desc = g?.description || g?.detail || "";
          return desc ? `${name} — ${clip(desc, 100)}` : String(name);
        })
        .filter(Boolean);
      return {
        what: items.length ? `${items.length} brechas identificadas` : `${label} sin detalle`,
        why: "Son las tensiones que el instrumento debe medir.",
        items,
      };
    }
    case "g06_bpmn_architect": {
      const acts = data.activities || data.as_is_activities || data.steps || [];
      const items = (Array.isArray(acts) ? acts : [])
        .slice(0, 6)
        .map((a: any) => {
          if (typeof a === "string") return a;
          const id = a?.id || "";
          const name = a?.name || a?.label || "";
          const bn = a?.is_bottleneck ? " · cuello" : "";
          return `${id ? `${id} ` : ""}${name}${bn}`.trim();
        })
        .filter(Boolean);
      return {
        what: items.length ? `AS-IS con ${items.length} actividades visibles` : `${label} sin detalle`,
        why: "El mapa del proceso real antes de estimar fricción.",
        items,
      };
    }
    case "g07_cuellos": {
      const bots = data.bottlenecks || data.cuellos || [];
      const items = (Array.isArray(bots) ? bots : [])
        .slice(0, 8)
        .map((b: any, i: number) => {
          if (typeof b === "string") return b;
          const id = b?.id || `CB-${String(i + 1).padStart(2, "0")}`;
          const pri = b?.severity || "";
          const name = b?.name || b?.title || "Cuello";
          const desc = b?.description || b?.root_cause_hypothesis || "";
          const head = pri ? `${id} · ${pri} — ${name}` : `${id} — ${name}`;
          return desc ? `${head}: ${clip(desc, 120)}` : head;
        })
        .filter(Boolean);
      const loss = data.total_opportunity_loss_usd_month;
      const hours = data.total_hours_lost_month;
      const extras = [
        loss != null ? `Pérdida estimada: USD ${loss}/mes` : "",
        hours != null ? `Horas perdidas estimadas: ${hours}/mes` : "",
      ].filter(Boolean);
      return {
        what: items.length
          ? `${items.length} cuellos priorizados en este caso`
          : `${label} sin cuellos en el registro`,
        why: "Aquí está la fricción concreta que Campo debe probar o matar.",
        items: [...items, ...extras],
      };
    }
    case "g08_optimizador": {
      const opts = data.options || data.to_be_options || data.scenarios || [];
      const items = (Array.isArray(opts) ? opts : [])
        .slice(0, 5)
        .map((o: any, i: number) => {
          if (typeof o === "string") return o;
          const name = o?.name || o?.title || `Opción ${i + 1}`;
          const rec = o?.recommended || o?.is_recommended ? " · recomendada" : "";
          const roi = o?.roi != null ? ` · ROI ${o.roi}` : "";
          return `${name}${rec}${roi}`;
        })
        .filter(Boolean);
      const rec = data.recommended_option || data.recommendation;
      if (rec && typeof rec === "string") items.unshift(`Recomendación: ${clip(rec, 140)}`);
      return {
        what: items.length ? "Opciones TO-BE del caso" : `${label} sin detalle`,
        why: "Diseño de mejora hipotética — Campo dirá si sostiene.",
        items,
      };
    }
    case "bpmn_generator": {
      const note = data.diagram_summary || data.summary || data.notation;
      return {
        what: note ? clip(note, 200) : "Diagrama BPMN generado",
        why: "Visual del AS-IS para auditar el proceso.",
        items: note ? [clip(note, 240)] : [],
      };
    }
    case "g09a_preguntas": {
      const qs = data.questions || [];
      const items = (Array.isArray(qs) ? qs : [])
        .slice(0, 6)
        .map((q: any, i: number) => {
          if (typeof q === "string") return q;
          return `${q?.id || `Q${i + 1}`}: ${clip(q?.text || q?.prompt || "", 100)}`;
        })
        .filter((t: string) => t.length > 3);
      return {
        what: items.length ? `${qs.length || items.length} preguntas del instrumento` : `${label} sin preguntas`,
        why: "El texto que la gente responde en Campo.",
        items,
      };
    }
    case "g09b_ramificacion": {
      const tracks = data.role_tracks || data.tracks || {};
      const items = Object.keys(tracks).slice(0, 6).map((k) => `Track «${k}»`);
      return {
        what: items.length ? `Ramificación por ${items.length} roles` : `${label} sin tracks`,
        why: "Cada rol ve el tramo que le corresponde.",
        items,
      };
    }
    case "g09c_validacion": {
      const ok = data.valid ?? data.passed ?? data.is_valid;
      const issues = data.issues || data.errors || data.warnings || [];
      const items = (Array.isArray(issues) ? issues : [])
        .slice(0, 5)
        .map((x: any) => (typeof x === "string" ? x : x?.message || ""))
        .filter(Boolean);
      return {
        what: ok === false ? "Validación con problemas" : ok === true ? "Instrumento validado" : `${label} sin veredicto`,
        why: "Gate antes de abrir el enlace de Campo.",
        items,
      };
    }
    default:
      return {
        what: `${label} completado`,
        why: "Pieza de la arquitectura del instrumento.",
        items: [],
      };
  }
}

function stageSnippet(tool: string, output: any): string {
  const { what, items } = stageDxContent(tool, output);
  if (items.length && tool === "g12_hallazgos") {
    return items.slice(0, 3).join(" · ");
  }
  return what;
}

export function caseProgress(caseData: any): { progress: number; phaseLabel: string } {
  const st = caseData?.case_status ?? "draft";
  const phen = caseData?.input_payload?.phenomenon_analysis || caseData?.phenomenon;
  const qCount = caseData?.survey?.question_count ?? 0;
  if (st === "approved" || st === "published") return { progress: 1, phaseLabel: "Ciclo sellado · auditable" };
  if (st === "rejected") return { progress: 0.9, phaseLabel: "Diagnóstico rechazado · en Sello" };
  if (st === "review_pending") return { progress: 0.88, phaseLabel: "Informe listo · espera sello HIL" };
  if (st === "running") return { progress: 0.72, phaseLabel: "Síntesis en ejecución" };
  if (st === "synthesis_failed") return { progress: 0.68, phaseLabel: "Síntesis detenida · reanudable" };
  if (st === "design_failed" || (st === "error" && qCount === 0)) {
    return { progress: 0.22, phaseLabel: "Método detenido · recuperable" };
  }
  if (st === "error") return { progress: 0.55, phaseLabel: "Ciclo interrumpido · revisable" };
  if ((caseData?.survey?.responses_count ?? 0) > 0) return { progress: 0.55, phaseLabel: "Campo con respuestas" };
  if (st === "survey_open" || caseData?.survey?.status === "open") {
    return { progress: 0.42, phaseLabel: "Campo abierto" };
  }
  if (st === "design_recovering") return { progress: 0.2, phaseLabel: "Método · recuperando instrumento" };
  if (st === "designing" || caseData?.survey?.status === "designing") {
    return { progress: 0.18, phaseLabel: "Método · diseñando instrumento" };
  }
  if (stPhen(phen) === "running" || st === "naming") return { progress: 0.28, phaseLabel: "Fenómeno · nombrando" };
  if (st === "naming_failed") return { progress: 0.26, phaseLabel: "Fenómeno detenido" };
  if (phen?.summary?.phenomenon_named || caseData?.phenomenon?.summary?.phenomenon_named) {
    return { progress: 0.32, phaseLabel: "Fenómeno nombrado" };
  }
  return { progress: 0.1, phaseLabel: "Encargo recibido" };
}

export function buildNeuralCaseGraph(caseData: any): NeuralCaseGraph {
  const nodes: NetNode[] = [];
  const synapses: Synapse[] = [];
  const { progress, phaseLabel } = caseProgress(caseData);

  const push = (n: Omit<NetNode, "visible" | "activation" | "position"> & { position?: [number, number, number] }) => {
    // Nodos idle opcionales no deben "aparecer" solo porque el ciclo llegó al 100%.
    const optionalIdle = n.status === "idle" && Boolean(n.meta?.optional_skipped);
    nodes.push({
      ...n,
      position: n.position || [0, 0, 0],
      activation: "future",
      visible:
        optionalIdle
          ? false
          : progress >= n.bornAt - 0.03
            || n.status === "running"
            || n.status === "done"
            || n.status === "failed"
            || n.status === "pending",
    });
  };

  const client = caseData?.client_name ?? "Cliente";
  const caseStatus = caseData?.case_status ?? "draft";
  const payload = caseData?.input_payload ?? {};
  const flat = { ...(payload.extra || {}), ...payload };
  const symptom = String(flat.symptom || "");
  const phenSlim = caseData?.phenomenon || {};
  const phenFull = payload.phenomenon_analysis || phenSlim?.result || {};
  const summary = phenSlim.summary || phenFull.summary || {};
  const hasPhen = Boolean(summary.phenomenon_named);
  const p02 = phenFull.p02_epoche;
  const p04 = phenFull.p04_contradiction;
  const p05 = phenFull.p05_localization;
  const p06 = phenFull.p06_kill_critic;
  const findingsByLens = lensFindings(phenFull);
  const survey = caseData?.survey;
  const stages: any[] = caseData?.stages || caseData?.pipeline_stages || [];
  const fusion = caseData?.fusion_result || {};
  const evidence: any[] = caseData?.evidence || [];
  const err = String(caseData?.pipeline_error || fusion.error || "");

  // ── L0 Encargo ───────────────────────────────────────────────────────────
  push({
    id: "mat:client",
    kind: "material",
    label: client,
    short: "CASO",
    status: "done",
    layerIndex: 0,
    layerName: LAYER_NAMES[0],
    detail: [flat.legal_name, flat.city, flat.sector, caseData?.domain].filter(Boolean).join(" · ") || "Encargo",
    signal: "Identidad del encargo consultivo.",
    weight: 1,
    source: "pro_cases.client_name + input_payload",
    bornAt: 0,
    meta: { dominio: caseData?.domain ?? null },
  });
  push({
    id: "mat:symptom",
    kind: "material",
    label: "Síntoma / queja",
    short: "SÍNTOMA",
    status: symptom ? "done" : "idle",
    layerIndex: 0,
    layerName: LAYER_NAMES[0],
    detail: clip(symptom || "Sin síntoma en intake", 280),
    signal: "Material bruto del cliente — punto de partida del diagnóstico.",
    weight: symptom ? 0.95 : 0.2,
    source: "input_payload.symptom",
    bornAt: 0.02,
    meta: {},
  });

  const hyps: any[] = payload.paquete_hipotesis || payload.hypothesis_pack || [];
  hyps.slice(0, 6).forEach((h, i) => {
    const w = confWeight(h.confianza || h.confidence);
    push({
      id: `hyp:${i}`,
      kind: "hypothesis",
      label: clip(h.enunciado || h.statement || h.text || `Hipótesis ${i + 1}`, 48),
      short: `H${i + 1}`,
      status: "done",
      layerIndex: 0,
      layerName: LAYER_NAMES[0],
      detail: clip(
        [h.incidente_texto || h.incident, h.observacion_refutadora ? `Refuta: ${h.observacion_refutadora}` : ""]
          .filter(Boolean)
          .join(" · ") || "Hipótesis del intake",
        260
      ),
      signal: `Peso ${Math.round(w * 100)}% · confianza ${h.confianza || "MEDIA"}.`,
      weight: w,
      source: "input_payload.paquete_hipotesis",
      bornAt: 0.04 + i * 0.01,
      meta: { confianza: h.confianza || null, informante: h.informante_id || null },
    });
  });

  // ── L1 Método (fenómeno/TRIZ = opcional; sin datos no debe verse como fallo) ──
  const phenStatus = stPhen(phenSlim.status ? phenSlim : phenFull);
  const phenSkipped = !hasPhen && phenStatus !== "running" && phenStatus !== "failed";
  // Si no hubo fenómeno, NO crear lentes/TRIZ: evitan el falso “sin hallazgo”.
  if (!phenSkipped) {
  push({
    id: "epoche",
    kind: "epoche",
    label: "Epojé",
    short: "P02",
    status: phaseDone(phenFull, "p02_epoche") ? "done" : phenStatus === "running" ? "running" : "idle",
    layerIndex: 1,
    layerName: LAYER_NAMES[1],
    detail: phaseDone(phenFull, "p02_epoche")
      ? clip(p02?.summary || p02?.epoche_note || "Juicios del cliente suspendidos", 220)
      : "Pendiente: suspender el diagnóstico declarado antes de nombrar.",
    signal: "Operación metodológica · precede al agente.",
    weight: phaseDone(phenFull, "p02_epoche") ? 0.9 : 0.25,
    source: "input_payload.phenomenon_analysis.p02_epoche",
    bornAt: 0.12,
    meta: { fase: "p02_epoche" },
  });

  SEVEN_LENSES.forEach((L, i) => {
    const finding = findingsByLens.get(L.id);
    const done = Boolean(finding);
    push({
      id: `lens:${L.id}`,
      kind: "lens",
      label: `${L.verb} · ${L.tradition}`,
      short: `P${i + 1}`,
      status: done ? "done" : phenStatus === "running" ? "running" : "idle",
      layerIndex: 1,
      layerName: LAYER_NAMES[1],
      detail: finding
        ? clip(finding, 260)
        : phenStatus === "running"
          ? "Análisis de fenómeno en curso…"
          : "Esta lente aún no aportó texto en el análisis.",
      signal: finding ? "Hallazgo triangulado en convergencia." : "Espera resultado de fenómeno.",
      weight: finding ? 0.85 : 0.3,
      source: "phenomenon_analysis.p03_convergence",
      bornAt: 0.16 + i * 0.01,
      meta: {
        tradición: L.tradition,
        verbo: L.verb,
        con_hallazgo: Boolean(finding),
      },
    });
  });
  } // end !phenSkipped cluster (epoche + lentes)

  // ── Núcleo Φ: solo si el caso usó (o está usando) fenómeno ───────────────
  if (!phenSkipped) {
  push({
    id: "phenomenon",
    kind: "phenomenon",
    label: hasPhen ? clip(summary.phenomenon_named, 52) : "Fenómeno en curso",
    short: "Φ",
    status: hasPhen
      ? "done"
      : phenStatus === "running"
        ? "running"
        : phenStatus === "failed"
          ? "failed"
          : "idle",
    layerIndex: 1,
    layerName: LAYER_NAMES[1],
    detail: hasPhen
      ? clip(summary.convergence_summary || summary.phenomenon_named, 280)
      : "Análisis fenomenológico en curso o pendiente.",
    signal: "Núcleo fenomenológico · auditable.",
    weight: hasPhen ? 1 : 0.45,
    source: "phenomenon_analysis.summary.phenomenon_named",
    bornAt: 0.28,
    meta: { nombrado: hasPhen, gates: summary.gates_passed ?? null },
    dx: {
      layer: "Método · fenómeno",
      what: hasPhen
        ? `Se nombró el fenómeno: ${summary.phenomenon_named}`
        : "El motor fenomenológico está trabajando este caso.",
      why: "Enriquecimiento de Método. Alimenta TRIZ y docs internos 7 puntas.",
    },
  });
  }

  const tech = p04?.technical_contradiction;
  const phys = p04?.physical_contradiction;
  const gates = summary.gates_passed ?? p06?.gates_passed;
  if (!phenSkipped) {
  push({
    id: "triz:tech",
    kind: "triz",
    label: "TRIZ · Contradicción técnica",
    short: "TRIZ-T",
    status: tech ? "done" : "idle",
    layerIndex: 1,
    layerName: LAYER_NAMES[1],
    detail: tech
      ? clip(
          typeof tech === "string"
            ? tech
            : `${tech.improving || ""} vs ${tech.worsening || tech.degrading || ""} · ${tech.statement || ""}`,
          240
        )
      : "Aparece tras P04 (contradicción).",
    signal: "Método · TRIZ–Salamatov · lo que el informe nombra como tensión.",
    weight: tech ? 0.88 : 0.2,
    source: "phenomenon_analysis.p04_contradiction.technical_contradiction",
    bornAt: 0.3,
    meta: { en_informe: Boolean(tech) },
  });
  push({
    id: "triz:phys",
    kind: "triz",
    label: "TRIZ · Contradicción física",
    short: "TRIZ-F",
    status: phys ? "done" : "idle",
    layerIndex: 1,
    layerName: LAYER_NAMES[1],
    detail: phys
      ? clip(
          typeof phys === "string"
            ? phys
            : `${phys.statement || phys.parameter || ""} · ${phys.requirement_a || ""} / ${phys.requirement_b || ""}`,
          240
        )
      : "Aparece tras P04 si el caso exige polaridades incompatibles.",
    signal: "Método · TRIZ físico · auditable en el PDF interno/final.",
    weight: phys ? 0.86 : 0.18,
    source: "phenomenon_analysis.p04_contradiction.physical_contradiction",
    bornAt: 0.305,
    meta: { en_informe: Boolean(phys) },
  });
  push({
    id: "motor",
    kind: "motor",
    label: "Motor de resolución",
    short: "MOTOR",
    status: summary.resolution_motor ? "done" : "idle",
    layerIndex: 1,
    layerName: LAYER_NAMES[1],
    detail: summary.resolution_motor
      ? clip(`${summary.resolution_motor} · ${summary.resolution_rule || ""}`, 240)
      : "Pendiente de nombramiento / P04–P05.",
    signal: "Cómo se disuelve la contradicción · sale en el informe.",
    weight: summary.resolution_motor ? 0.9 : 0.2,
    source: "phenomenon_analysis.summary.resolution_motor",
    bornAt: 0.32,
    meta: { regla: summary.resolution_rule ?? null, en_informe: Boolean(summary.resolution_motor) },
  });
  push({
    id: "kill",
    kind: "kill",
    label: "Kill Critic",
    short: "P06",
    status: gates === false ? "failed" : gates === true ? "done" : "idle",
    layerIndex: 1,
    layerName: LAYER_NAMES[1],
    detail:
      gates === false
        ? clip((summary.blocking_reasons || []).join(" · ") || "Gates no pasaron", 240)
        : gates === true
          ? "Gates OK — propuesta comercial solo después de esto."
          : "Compuerta pre-comercial pendiente.",
    signal: "Compuerta antes de propuesta comercial.",
    weight: gates === true ? 0.95 : gates === false ? 0.7 : 0.25,
    source: "phenomenon_analysis.p06_kill_critic",
    bornAt: 0.34,
    meta: { gates_passed: gates ?? null },
  });
  } // end !phenSkipped TRIZ/motor/kill

  // ── L1b Método DX: agentes G01–G09 (arquitectura del instrumento) ───────
  const research = (payload.research_design || {}) as Record<string, any>;
  const hasAnyDesignStage = DESIGN_TOOLS.some((t) => stages.some((s: any) => s.tool_name === t));
  const instrumentBuilt = (survey?.question_count ?? 0) > 0 || ["survey_open", "running", "review_pending", "approved", "published", "rejected", "synthesis_failed"].includes(caseStatus);
  const designOrdered: string[] = [];
  DESIGN_TOOLS.forEach((tool, i) => {
    const st = stages.find((s: any) => s.tool_name === tool);
    if (!st && !hasAnyDesignStage && !instrumentBuilt && caseStatus !== "designing" && caseStatus !== "design_recovering") {
      return;
    }
    let statusFixed: NodeStatus =
      st?.status === "completed"
        ? "done"
        : st?.status === "running"
          ? "running"
          : st?.status === "failed"
            ? "failed"
            : caseStatus === "designing" || caseStatus === "design_recovering"
              ? "pending"
              : "idle";
    if (!st && instrumentBuilt) statusFixed = "done";
    if (statusFixed === "idle" && !st) return;
    designOrdered.push(tool);

    const dxDesign =
      statusFixed === "done" || statusFixed === "failed"
        ? designDxContent(tool, st?.output, research)
        : null;
    const detailFallback =
      statusFixed === "done"
        ? dxDesign?.items?.length
          ? dxDesign.items.slice(0, 2).join(" · ")
          : dxDesign?.what || `${STAGE_LABELS[tool]} completado`
        : statusFixed === "running"
          ? "Ejecutando ahora en el diseño del instrumento."
          : statusFixed === "failed"
            ? "Falló · recuperable con «Recuperar arquitectura»."
            : "En espera dentro de G01–G09.";

    push({
      id: `design:${tool}`,
      kind: "stage",
      label: STAGE_LABELS[tool] || tool,
      short: tool.startsWith("g0") ? tool.slice(0, 3).toUpperCase() : "BPMN",
      status: statusFixed,
      layerIndex: 1,
      layerName: "Método DX",
      detail: detailFallback,
      signal: "Agente de arquitectura DX (instrumento).",
      weight: statusFixed === "done" ? 0.82 : statusFixed === "running" ? 0.75 : 0.25,
      source: `pipeline_stages.${tool}`,
      bornAt: 0.2 + i * 0.012,
      meta: {
        model: st?.model_used ?? null,
        tokens: st?.tokens_used ?? null,
        latency_ms: st?.latency_ms ?? null,
      },
      dx: {
        layer: "Método DX · G01–G09",
        what:
          statusFixed === "done"
            ? dxDesign?.what || `${STAGE_LABELS[tool]} completado en este caso`
            : statusFixed === "failed"
              ? dxDesign?.what || `${STAGE_LABELS[tool]} falló`
              : `El agente ${STAGE_LABELS[tool]} forma la arquitectura antes de Campo.`,
        why:
          statusFixed === "done" || statusFixed === "failed"
            ? dxDesign?.why || "Pieza del instrumento de este caso."
            : "Todavía no hay salida persistida para auditar.",
        items: dxDesign?.items?.length ? dxDesign.items : undefined,
      },
    });
  });

  // ── L2 Campo ─────────────────────────────────────────────────────────────
  push({
    id: "field:instrument",
    kind: "field",
    label: "Instrumento de campo",
    short: "Campo",
    status:
      survey?.status === "open"
        ? "done"
        : survey?.status === "designing"
          ? "running"
          : survey
            ? "pending"
            : "idle",
    layerIndex: 2,
    layerName: LAYER_NAMES[2],
    detail: survey
      ? `${survey.question_count ?? "—"} preguntas · ${survey.responses_count ?? 0}/${survey.min_responses ?? "—"} respuestas`
      : "Sin sesión de encuesta.",
    signal: "Salida de Método DX: encuesta lista para humanos.",
    weight: survey?.status === "open" || (survey?.responses_count ?? 0) > 0 ? 0.85 : 0.3,
    source: "pro_survey_sessions",
    bornAt: 0.4,
    meta: {
      respuestas: survey?.responses_count ?? 0,
      minimo: survey?.min_responses ?? null,
      preguntas: survey?.question_count ?? null,
    },
    dx: {
      layer: "Campo",
      what: survey
        ? `Instrumento con ${survey.question_count ?? "—"} preguntas derivado de G01–G09.`
        : "Aún no hay instrumento.",
      why: "Es el puente DX: arquitectura → evidencia humana.",
    },
  });
  push({
    id: "field:responses",
    kind: "field",
    label: "Respuestas capturadas",
    short: "RSPS",
    status: (survey?.responses_count ?? 0) > 0 ? "done" : survey?.status === "open" ? "pending" : "idle",
    layerIndex: 2,
    layerName: LAYER_NAMES[2],
    detail:
      (survey?.responses_count ?? 0) > 0
        ? `${survey.responses_count} respuesta(s) capturada(s). Revisá el detalle en Campo o Síntesis.`
        : "Aún sin respuestas. La evidencia de campo queda incompleta.",
    signal: "Evidencia de campo del diagnóstico.",
    weight: Math.min(1, (survey?.responses_count ?? 0) / Math.max(1, survey?.min_responses ?? 1)),
    source: "pro_survey_responses",
    bornAt: 0.44,
    meta: { count: survey?.responses_count ?? 0 },
  });

  // ── L3 Síntesis ──────────────────────────────────────────────────────────
  const orderedTools = [
    "g10a_scoring",
    "g10b_psicometria",
    "g11a_bayesiano",
    "g11b_nlp",
    "irr_calculator",
    "scoring_engine",
    "g12_hallazgos",
    "g13_redactor",
    "g14_qa_control",
  ];
  const stageMap = new Map(stages.map((s: any) => [s.tool_name, s]));
  orderedTools.forEach((tool, i) => {
    const st = stageMap.get(tool);
    const status: NodeStatus =
      st?.status === "completed"
        ? "done"
        : st?.status === "running"
          ? "running"
          : st?.status === "failed"
            ? "failed"
            : caseStatus === "running"
              ? "pending"
              : "idle";
    const dxStage = st ? stageDxContent(tool, st.output) : null;
    push({
      id: `stage:${tool}`,
      kind: "stage",
      label: STAGE_LABELS[tool] || tool,
      short: STAGE_LABELS[tool] || tool,
      status,
      layerIndex: 3,
      layerName: LAYER_NAMES[3],
      detail: st
        ? (dxStage?.items?.length
          ? dxStage.items.slice(0, 3).join("\n")
          : stageSnippet(tool, st.output))
        : "Etapa aún no ejecutada en este caso.",
      signal:
        status === "done"
          ? `Completada${st?.latency_ms ? ` · ${Math.round(st.latency_ms / 1000)} s` : ""}`
          : status === "running"
            ? "Ejecutando ahora"
            : "Espera síntesis",
      weight: status === "done" ? 0.8 : status === "running" ? 0.7 : 0.2,
      source: `pipeline_stages.${tool}`,
      bornAt: 0.55 + i * 0.015,
      meta: {
        model: st?.model_used ?? null,
        tokens: st?.tokens_used ?? null,
        latency_ms: st?.latency_ms ?? null,
      },
      dx: {
        layer: "Síntesis DX · G10–G14",
        what: dxStage?.what || `Etapa ${STAGE_LABELS[tool]} del análisis.`,
        why: dxStage?.why || "Salida de síntesis de este caso.",
        items: dxStage?.items?.length ? dxStage.items : undefined,
      },
    });
  });

  if (fusion.executive_thesis || fusion.scoring?.overall_score != null) {
    push({
      id: "find:thesis",
      kind: "finding",
      label: "Tesis ejecutiva",
      short: "TESIS",
      status: "done",
      layerIndex: 3,
      layerName: LAYER_NAMES[3],
      detail: clip(
        fusion.executive_thesis ||
          `Score ${fusion.scoring?.overall_score}/100 · ${fusion.outcome || ""}`,
        280
      ),
      signal: "Salida consolidada para el cliente.",
      weight: 0.92,
      source: "fusion_result",
      bornAt: 0.7,
      meta: {
        score: fusion.scoring?.overall_score ?? null,
        outcome: fusion.outcome ?? null,
      },
    });
  }

  if (err) {
    push({
      id: "gate:error",
      kind: "gate",
      label: "Error / coherencia",
      short: "ERR",
      status: "failed",
      layerIndex: 3,
      layerName: LAYER_NAMES[3],
      detail: clip(err, 280),
      signal: "Bloqueo runtime — parte de la traza auditable.",
      weight: 0.85,
      source: "pipeline_error / fusion_result.error",
      bornAt: 0.71,
      meta: {},
    });
  }

  // ── L4 Informe: solo docs que este caso puede tener ──────────────────────
  const docs = [
    ...(hasPhen
      ? [
          { id: "discovery", label: "Formulario descubrimiento", type: "discovery_form", download: true, short: "DSC" },
          { id: "internal", label: "Análisis interno (7 puntas + TRIZ)", type: "internal_phenomenon", download: true, short: "7P" },
        ]
      : []),
    { id: "report", label: "Informe / PDF diagnóstico", type: "executive_report", download: false, short: "PDF" },
  ];
  const recommended: any[] = summary.recommended_documents || [];
  const recTypes = new Set(recommended.map((d: any) => d.type || d.id));
  docs.forEach((d, i) => {
    const ready =
      (d.id === "discovery" || d.id === "internal") && hasPhen
        ? true
        : recTypes.has(d.type) ||
          (d.id === "report" && ["review_pending", "approved", "published"].includes(caseStatus));
    push({
      id: `doc:${d.id}`,
      kind: "document",
      label: d.label,
      short: d.short,
      status: ready ? "done" : "pending",
      layerIndex: 4,
      layerName: LAYER_NAMES[4],
      detail: ready
        ? d.download
          ? "Documento del análisis fenomenológico (epojé, siete puntas, TRIZ)."
          : "Informe ejecutivo del diagnóstico Pro: tesis, scores y hallazgos de síntesis."
        : "Aún no generado para este caso.",
      signal: d.id === "report" ? "Lo que el cliente recibe tras el sello." : "Solo existe si se nombró fenómeno.",
      weight: ready ? 0.88 : 0.25,
      source: d.download ? `download/phenomenon-*` : "deliverables / render_result",
      bornAt: 0.75 + i * 0.02,
      meta: { type: d.type, ready, en_pdf: d.id === "report" || d.id === "internal" },
      dx: {
        layer: "Informe",
        what: ready ? d.label + " disponible." : d.label + " todavía no generado.",
        why:
          d.id === "report"
            ? "Salida cliente del ciclo DX (síntesis sellada)."
            : "Salida del enriquecimiento fenomenológico — no del pipeline Pro G01–G14.",
      },
    });
  });

  // ── L5 Sello ─────────────────────────────────────────────────────────────
  push({
    id: "seal:hil",
    kind: "seal",
    label: "Tu firma del diagnóstico",
    short: "Sello",
    status: ["approved", "published"].includes(caseStatus)
      ? "done"
      : caseStatus === "rejected"
        ? "failed"
        : caseStatus === "review_pending"
          ? "pending"
          : "idle",
    layerIndex: 5,
    layerName: LAYER_NAMES[5],
    detail:
      caseStatus === "approved" || caseStatus === "published"
        ? "Firmaste la lectura. El informe ya se puede descargar en Documentos."
        : caseStatus === "review_pending"
          ? "Es tu turno: revisá la tesis en Sello y aprobá o rechazá."
          : "Todavía no hay ciclo de revisión.",
    signal: "Única decisión humana obligatoria del ciclo DX.",
    weight: ["approved", "published"].includes(caseStatus) ? 1 : 0.35,
    source: "pro_cases.approval_status / case_status",
    bornAt: 0.85,
    meta: { approval: caseData?.approval_status ?? null },
    dx: {
      layer: "Sello HIL",
      what:
        caseStatus === "approved" || caseStatus === "published"
          ? "Consultor aprobó la tesis y habilitó la entrega."
          : "Compuerta humana antes de entregar al cliente.",
      why: "DX no publica solo: la arquitectura termina en una firma responsable.",
    },
  });
  push({
    id: "seal:pmel",
    kind: "seal",
    label: "Controles del ciclo",
    short: "CTRL",
    status: caseData?.pmel_outcome && caseData.pmel_outcome !== "PENDING" ? "done" : "pending",
    layerIndex: 5,
    layerName: LAYER_NAMES[5],
    detail:
      caseData?.pmel_outcome === "PERMIT"
        ? "Los controles técnicos del ciclo dejaron pasar la ejecución (no reemplaza tu firma)."
        : caseData?.pmel_outcome === "DENY"
          ? "Un control técnico bloqueó el ciclo."
          : caseData?.pmel_outcome && caseData.pmel_outcome !== "PENDING"
            ? `Control: ${caseData.pmel_outcome}`
            : "Controles técnicos aún pendientes.",
    signal: "Gobernanza automática · distinta del sello humano.",
    weight: 0.7,
    source: "pro_cases.pmel_outcome + trace_id",
    bornAt: 0.87,
    meta: { outcome: caseData?.pmel_outcome ?? null },
    dx: {
      layer: "Gobernanza técnica",
      what: "Políticas/controles del runtime registraron si el pipeline podía seguir.",
      why: "Auditoría de sistema. Tu sello HIL es otro nodo: la firma profesional.",
    },
  });

  evidence.slice(0, 8).forEach((e, i) => {
    const eventType = String(e.event_type || `evento_${i + 1}`);
    const dxEv = EVIDENCE_DX[eventType];
    const humanEvent =
      dxEv?.label ||
      eventType
        .replace(/_/g, " ")
        .replace(/\b\w/g, (ch: string) => ch.toUpperCase());
    push({
      id: `ev:${i}`,
      kind: "evidence",
      label: humanEvent,
      short: `E${i + 1}`,
      status: e.outcome === "DENY" ? "failed" : "done",
      layerIndex: 5,
      layerName: "Bitácora DX",
      detail: dxEv?.what || "Hito registrado en la bitácora del caso.",
      signal: dxEv?.why || "Traza automática del ciclo.",
      weight: 0.55,
      source: "pro_evidence",
      bornAt: 0.88 + i * 0.005,
      meta: { outcome: e.outcome ?? null, event_type: eventType },
      dx: {
        layer: "Bitácora DX",
        what: dxEv?.what || humanEvent,
        why: dxEv?.why || "Registro de qué pasó y en qué orden — para auditar el sistema.",
      },
    });
  });

  // Layout esférico
  for (let L = 0; L < LAYER_NAMES.length; L++) {
    const group = nodes.filter((n) => n.layerIndex === L && n.id !== "phenomenon");
    group.forEach((n, i) => {
      n.position = spherePos(L, i, group.length, {
        rScale: n.kind === "evidence" ? 1.08 : n.kind === "stage" ? 0.95 : 1,
      });
    });
  }
  const phenNode = nodes.find((n) => n.id === "phenomenon");
  if (phenNode) phenNode.position = spherePos(1, 0, 1, { core: true });

  // Coverage metodológica + operativa
  const methodChecks = [
    phaseDone(phenFull, "p02_epoche"),
    phaseDone(phenFull, "p03_convergence") || hasPhen,
    hasPhen,
    Boolean(tech || phys || summary.resolution_motor),
    gates === true,
    (survey?.responses_count ?? 0) > 0,
    stages.some((s: any) => s.status === "completed"),
    ["approved", "published", "review_pending"].includes(caseStatus),
  ];
  const methodCoverage = methodChecks.filter(Boolean).length / methodChecks.length;

  let cursorId: string | null = null;
  if (["approved", "published"].includes(caseStatus)) {
    cursorId = "seal:hil";
  } else if (caseStatus === "review_pending") {
    cursorId = "seal:hil";
  } else if (caseStatus === "running") {
    cursorId = nodes.find((n) => n.status === "running")?.id ?? "stage:g10a_scoring";
  } else if (caseStatus === "synthesis_failed" || caseStatus === "error") {
    cursorId = nodes.find((n) => n.status === "failed")?.id ?? (err ? "gate:error" : "seal:hil");
  } else if (phenStatus === "running") {
    cursorId = "epoche";
  } else if (err) {
    cursorId = "gate:error";
  } else if (caseStatus === "survey_open") {
    cursorId = (survey?.responses_count ?? 0) > 0 ? "field:responses" : "field:instrument";
  } else if (caseStatus === "designing" || caseStatus === "design_recovering") {
    cursorId = "field:instrument";
  } else if (hasPhen) {
    cursorId = "phenomenon";
  } else {
    cursorId = "mat:symptom";
  }

  nodes.forEach((n) => {
    n.activation = activationOf(n.status, n.id === cursorId);
  });

  const link = (from: string, to: string, weight: number) => {
    const a = nodes.find((n) => n.id === from);
    const b = nodes.find((n) => n.id === to);
    if (!a || !b) return;
    synapses.push({
      id: `${from}→${to}`,
      from,
      to,
      weight,
      live: a.activation === "current" || b.activation === "current",
      visible: a.visible && b.visible,
    });
  };

  link("mat:client", "mat:symptom", 0.7);
  if (nodes.some((n) => n.id === "epoche" && n.visible)) {
    link("mat:symptom", "epoche", 0.9);
    hyps.slice(0, 6).forEach((_, i) => link(`hyp:${i}`, "epoche", 0.55 + confWeight(hyps[i]?.confianza) * 0.2));
    SEVEN_LENSES.forEach((L) => {
      link("epoche", `lens:${L.id}`, 0.55);
      link(`lens:${L.id}`, "phenomenon", 0.9);
    });
    link("phenomenon", "triz:tech", 0.85);
    link("phenomenon", "triz:phys", 0.7);
    link("triz:tech", "motor", 0.88);
    link("triz:phys", "motor", 0.75);
    link("motor", "kill", 0.9);
    link("kill", "field:instrument", 0.55);
  } else {
    // Sin fenómeno: Encargo → Método DX (G01–G09) → Campo.
    link("mat:symptom", designOrdered[0] ? `design:${designOrdered[0]}` : "field:instrument", 0.85);
    hyps.slice(0, 6).forEach((_, i) => link(`hyp:${i}`, designOrdered[0] ? `design:${designOrdered[0]}` : "field:instrument", 0.45));
  }
  for (let i = 0; i < designOrdered.length - 1; i++) {
    link(`design:${designOrdered[i]}`, `design:${designOrdered[i + 1]}`, 0.75);
  }
  if (designOrdered.length) {
    link(`design:${designOrdered[designOrdered.length - 1]}`, "field:instrument", 0.85);
  }
  link("field:instrument", "field:responses", 0.8);
  link("field:responses", "stage:g10a_scoring", 0.75);
  for (let i = 0; i < orderedTools.length - 1; i++) {
    link(`stage:${orderedTools[i]}`, `stage:${orderedTools[i + 1]}`, 0.7);
  }
  link("stage:g14_qa_control", "doc:report", 0.65);
  if (nodes.some((n) => n.id === "phenomenon")) {
    link("phenomenon", "doc:discovery", 0.7);
    link("phenomenon", "doc:internal", 0.75);
  }
  link("doc:report", "seal:hil", 0.85);
  link("seal:hil", "seal:pmel", 0.6);
  evidence.slice(0, 4).forEach((_, i) => link("seal:pmel", `ev:${i}`, 0.4));
  if (nodes.some((n) => n.id === "find:thesis")) {
    link("stage:g13_redactor", "find:thesis", 0.85);
    link("find:thesis", "doc:report", 0.8);
  }
  if (nodes.some((n) => n.id === "gate:error")) link("stage:g12_hallazgos", "gate:error", 0.5);

  return {
    nodes,
    synapses,
    layerLabels: LAYER_NAMES.map((name, index) => ({
      index,
      name,
      azimuth: layerAzimuth(index),
      centroid: layerCentroid(index),
    })),
    cursorId,
    progress,
    phaseLabel,
    methodCoverage,
    stats: {
      units: nodes.length,
      visible: nodes.filter((n) => n.visible).length,
      live: synapses.filter((s) => s.live).length,
      gates: nodes.filter((n) => n.kind === "kill" || n.kind === "gate").length,
      clientName: client,
      caseStatus,
    },
  };
}

/** Familias para filtrar el mapa — labels alineados al recorrido del workspace. */
export type GraphFilterId =
  | "all"
  | "encargo"
  | "metodo"
  | "triz"
  | "field"
  | "pipeline"
  | "report"
  | "seal";

export const GRAPH_FILTERS: {
  id: GraphFilterId;
  label: string;
  hint: string;
  kinds?: NodeKind[];
  ids?: string[];
}[] = [
  { id: "all", label: "Todo", hint: "Ciclo completo" },
  {
    id: "encargo",
    label: "Encargo",
    hint: "Material e hipótesis del caso",
    kinds: ["material", "hypothesis"],
  },
  {
    id: "metodo",
    label: "Fenómeno",
    hint: "Nombrar · G01–G09 · lentes",
    kinds: ["epoche", "lens", "phenomenon", "kill"],
  },
  {
    id: "triz",
    label: "Resolución",
    hint: "Contradicciones + motor",
    kinds: ["triz", "motor"],
    ids: ["lens:resolver"],
  },
  {
    id: "field",
    label: "Campo",
    hint: "Encuesta y respuestas",
    kinds: ["field"],
  },
  {
    id: "pipeline",
    label: "Síntesis",
    hint: "G10–G14 · scores · tesis",
    kinds: ["stage", "finding", "gate"],
  },
  {
    id: "report",
    label: "Documentos",
    hint: "Paquete que sale al cliente",
    kinds: ["document", "finding"],
  },
  {
    id: "seal",
    label: "Sello",
    hint: "Firma humana · bitácora",
    kinds: ["seal", "evidence"],
  },
];

export function nodeMatchesFilter(n: NetNode, filter: GraphFilterId): boolean {
  if (filter === "all") return true;
  // Fenómeno: lentes/Φ + agentes G01–G09 — sin TRIZ/motor (eso es Resolución)
  if (filter === "metodo") {
    if (n.kind === "triz" || n.kind === "motor" || n.id === "lens:resolver") return false;
    if (n.id.startsWith("design:")) return true;
    if (n.layerName === "Método DX" && !["triz", "motor"].includes(n.kind)) return true;
    return ["epoche", "lens", "phenomenon", "kill"].includes(n.kind);
  }
  // Síntesis: solo G10–G14 / findings (no design:*)
  if (filter === "pipeline") {
    if (n.id.startsWith("design:")) return false;
    return ["stage", "finding", "gate"].includes(n.kind) || n.id.startsWith("stage:");
  }
  const def = GRAPH_FILTERS.find((f) => f.id === filter);
  if (!def) return true;
  if (def.ids?.includes(n.id)) return true;
  if (def.kinds?.includes(n.kind)) return true;
  return false;
}

/** Color de familia — gama oliva/piedra/carbón (misma familia visual que el workspace). */
export function kindHue(kind: NodeKind): string {
  switch (kind) {
    case "triz":
    case "motor":
      return "#6b5a3e";
    case "epoche":
    case "lens":
    case "phenomenon":
    case "kill":
      return "#3f4a3a";
    case "field":
      return "#7a6a52";
    case "stage":
    case "finding":
    case "gate":
      return "#243c4f";
    case "document":
      return "#56624b";
    case "seal":
      return "#5c4a3a";
    case "evidence":
      return "#7a7468";
    case "material":
    case "hypothesis":
      return "#6e6558";
    default:
      return "#8a8680";
  }
}

export function familyLabel(kind: NodeKind): string {
  switch (kind) {
    case "epoche":
    case "lens":
    case "phenomenon":
    case "kill":
      return "Fenómeno";
    case "triz":
    case "motor":
      return "Resolución";
    case "field":
      return "Campo";
    case "stage":
    case "finding":
    case "gate":
      return "Síntesis";
    case "document":
      return "Documentos";
    case "seal":
      return "Sello";
    case "evidence":
      return "Bitácora";
    case "material":
    case "hypothesis":
      return "Encargo";
    default:
      return "Otro";
  }
}
