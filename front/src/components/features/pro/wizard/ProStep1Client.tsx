"use client";

import { SECTORS, AREAS } from "@/config/pipeline-presets";
import { COUNTRIES, getCities } from "@/lib/utils/geo";

// ── tipos ─────────────────────────────────────────────────────────────────────
export interface ProClientData {
  // Identidad
  client_name: string;
  legal_name: string;
  nit: string;
  sector: string;
  city: string;
  country: string;
  size_org: string;
  years_operating: string;
  // Contacto
  contact_name: string;
  contact_role: string;
  contact_email: string;
  contact_phone: string;
  // Problema
  domain: string;
  symptom: string;
  problem_since: string;
  areas_count: string;
  previous_attempts: string;
  expected_outcome: string;
  // Alcance
  engagement_id: string;
  deadline: string;
  confidentiality: string;
}

export const defaultClient: ProClientData = {
  client_name: "", legal_name: "", nit: "", sector: "",
  city: "", country: "Colombia", size_org: "", years_operating: "",
  contact_name: "", contact_role: "", contact_email: "", contact_phone: "",
  domain: "", symptom: "", problem_since: "", areas_count: "1",
  previous_attempts: "", expected_outcome: "",
  engagement_id: "", deadline: "", confidentiality: "Confidencial - Uso Estratégico",
};

// ── estilos compartidos ───────────────────────────────────────────────────────
const inp: React.CSSProperties = {
  width: "100%", minHeight: "38px", padding: "8px 12px",
  border: "1px solid rgba(23,23,23,0.18)",
  background: "rgba(255,255,255,0.6)",
  backdropFilter: "blur(4px)",
  color: "#171717", fontFamily: "Manrope, sans-serif", fontSize: "13px",
  outline: "none", boxSizing: "border-box",
  transition: "border-color 0.15s, background 0.15s",
};
const lbl: React.CSSProperties = {
  display: "block", marginBottom: "4px",
  fontSize: "11px", color: "#706f69", fontFamily: "IBM Plex Mono, monospace",
  letterSpacing: "0.02em",
};
const hintStyle: React.CSSProperties = {
  margin: "0 0 8px",
  fontSize: "12px",
  color: "#54534d",
  lineHeight: 1.45,
};
const warnStyle: React.CSSProperties = {
  margin: "6px 0 0",
  fontSize: "11px",
  color: "#9b6d4d",
  lineHeight: 1.4,
  fontFamily: "IBM Plex Mono, monospace",
};
const err: React.CSSProperties = {
  fontSize: "10px", color: "#8b3a3a", marginTop: "4px",
  fontFamily: "IBM Plex Mono, monospace",
};

// ── helpers ───────────────────────────────────────────────────────────────────
function Field({
  label,
  hint,
  warn,
  error,
  children,
  span2,
}: {
  label: string;
  hint?: string;
  /** Qué pasa si el campo queda flojo (campos críticos). */
  warn?: string;
  error?: string;
  children: React.ReactNode;
  span2?: boolean;
}) {
  return (
    <div style={{ gridColumn: span2 ? "1 / -1" : undefined, minWidth: 0 }}>
      <label style={lbl}>{label}</label>
      {hint && <p style={hintStyle}>{hint}</p>}
      {children}
      {warn && !error && <p style={warnStyle}>{warn}</p>}
      {error && <p style={err}>{error}</p>}
    </div>
  );
}

function Section({ title, lead, children }: { title: string; lead?: string; children: React.ReactNode }) {
  return (
    <div style={{ marginBottom: "28px" }}>
      <p style={{
        margin: "0 0 6px", fontSize: "11px", fontWeight: 500, color: "#171717",
        fontFamily: "IBM Plex Mono, monospace", paddingBottom: lead ? "0" : "10px",
        borderBottom: lead ? "none" : "1px solid rgba(23,23,23,0.1)", letterSpacing: "0.04em",
      }}>{title}</p>
      {lead && (
        <p style={{
          margin: "0 0 14px", fontSize: "12px", color: "#706f69", lineHeight: 1.45,
          paddingBottom: "10px", borderBottom: "1px solid rgba(23,23,23,0.1)",
        }}>{lead}</p>
      )}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "16px", minWidth: 0 }}>
        {children}
      </div>
    </div>
  );
}

// ── componente ────────────────────────────────────────────────────────────────
export function ProStep1Client({
  data, onChange, onNext, errors,
}: {
  data: ProClientData;
  onChange: (d: ProClientData) => void;
  onNext: () => void;
  errors: Partial<Record<keyof ProClientData, string>>;
}) {
  const set = (k: keyof ProClientData) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    onChange({ ...data, [k]: e.target.value });

  const cities = getCities(data.country);

  return (
    <div>
      <div style={{ marginBottom: "24px" }}>
        <h2 style={{ margin: 0, fontSize: "20px", fontWeight: 500, color: "#171717", fontFamily: "Cormorant Garamond, serif" }}>
          Datos del cliente
        </h2>
        <p style={{ margin: "6px 0 0", fontSize: "13px", color: "#706f69", lineHeight: 1.5 }}>
          Esta pantalla es el instructivo del caso: cada campo alimenta Fenómeno, Campo y Documentos. Completá con hechos del cliente, no con jerga genérica.
        </p>
      </div>

      <Section
        title="Identidad de la empresa"
        lead="Identifica al cliente en el encargo y en los entregables. Usá el nombre con el que el sponsor reconoce a la empresa."
      >
        <Field
          label="Nombre comercial *"
          hint="Nombre de marca o comercial con el que el sponsor reconoce a la empresa. Sale en Encargo y en la portada de documentos."
          error={errors.client_name}
        >
          <input style={inp} value={data.client_name} onChange={set("client_name")} placeholder="Ej: CD Global" />
        </Field>
        <Field
          label="Razón social (nombre legal) *"
          hint="Nombre registrado. Si es igual al comercial, repetilo."
          error={errors.legal_name}
        >
          <input style={inp} value={data.legal_name} onChange={set("legal_name")} placeholder="Ej: CD Global S.A.S." />
        </Field>
        <Field
          label="NIT *"
          hint="Identificación tributaria. Solo referencia del encargo."
          error={errors.nit}
        >
          <input style={inp} value={data.nit} onChange={set("nit")} placeholder="900.123.456-7" />
        </Field>
        <Field
          label="Sector económico *"
          hint="Enmarca cienciometría y cartografía. Elegí el sector real del cliente."
          error={errors.sector}
        >
          <select style={inp} value={data.sector} onChange={set("sector")}>
            <option value="">Seleccionar...</option>
            {SECTORS.map(s => <option key={s} value={s}>{s}</option>)}
          </select>
        </Field>
        <Field label="País *" hint="País de operación principal." error={errors.country}>
          <select style={inp} value={data.country} onChange={set("country")}>
            {COUNTRIES.map(c => <option key={c} value={c}>{c}</option>)}
          </select>
        </Field>
        <Field label="Ciudad *" hint="Sede o plaza donde duele el proceso." error={errors.city}>
          <select style={inp} value={data.city} onChange={set("city")}>
            <option value="">Seleccionar...</option>
            {cities.map(c => <option key={c} value={c}>{c}</option>)}
          </select>
        </Field>
        <Field
          label="Número de empleados *"
          hint="Orden de magnitud de la organización (no hace falta exactitud al 1)."
          error={errors.size_org}
        >
          <input style={inp} type="number" min="1" value={data.size_org} onChange={set("size_org")} placeholder="250" />
        </Field>
        <Field
          label="Años de operación *"
          hint="Antigüedad aproximada. Contextualiza madurez."
          error={errors.years_operating}
        >
          <input style={inp} type="number" min="0" value={data.years_operating} onChange={set("years_operating")} placeholder="12" />
        </Field>
      </Section>

      <Section
        title="Contacto principal"
        lead="Persona que firma el encargo o abre puertas en campo. No tiene que ser quien responde la encuesta."
      >
        <Field label="Nombre completo *" hint="Sponsor o interlocutor del caso." error={errors.contact_name}>
          <input style={inp} value={data.contact_name} onChange={set("contact_name")} placeholder="Juan Pérez" />
        </Field>
        <Field label="Cargo *" hint="Rol en la empresa (Gerente Ops, CEO, etc.)." error={errors.contact_role}>
          <input style={inp} value={data.contact_role} onChange={set("contact_role")} placeholder="Gerente de Operaciones" />
        </Field>
        <Field label="Correo electrónico *" hint="Para seguimiento del encargo." error={errors.contact_email}>
          <input style={inp} type="email" value={data.contact_email} onChange={set("contact_email")} placeholder="juan@empresa.co" />
        </Field>
        <Field label="Teléfono / WhatsApp *" hint="Canal rápido si Campo se traba." error={errors.contact_phone}>
          <input style={inp} value={data.contact_phone} onChange={set("contact_phone")} placeholder="+57 300 123 4567" />
        </Field>
      </Section>

      <Section
        title="El problema a diagnosticar"
        lead="Esto alimenta el naming (Fenómeno). Cuanto más concreto el proceso y el dolor, menos genérico sale el DX."
      >
        <Field
          label="Dominio / área a diagnosticar *"
          hint="Área funcional donde ocurre el síntoma (operaciones, comercial, calidad…)."
          error={errors.domain}
        >
          <select style={inp} value={data.domain} onChange={set("domain")}>
            <option value="">Seleccionar...</option>
            {AREAS.map(a => <option key={a} value={a}>{a}</option>)}
          </select>
        </Field>
        <Field
          label="¿Hace cuánto viene el problema? *"
          hint="Antigüedad del dolor. Ayuda a priorizar urgencia."
          error={errors.problem_since}
        >
          <input style={inp} value={data.problem_since} onChange={set("problem_since")} placeholder="Ej: 6 meses, 2 años" />
        </Field>
        <Field
          label="¿Cuál es el síntoma o problema principal? *"
          hint="Describí un proceso concreto + qué falla + con qué evidencia (tiempos, errores, plata). Evitá frases tipo «hay mala comunicación»."
          warn="Si queda flojo, el Fenómeno sale genérico y el motor no ancla."
          error={errors.symptom}
          span2
        >
          <textarea
            style={{ ...inp, minHeight: "96px", resize: "vertical" }}
            value={data.symptom}
            onChange={set("symptom")}
            placeholder="Ej: Las cotizaciones tardan 5–8 días porque compras no tiene kit por tipo de tienda y cada comercial arma el APU a mano."
          />
        </Field>
        <Field
          label="¿Cuántas áreas o sedes involucra?"
          hint="Alcance geográfico / organizacional del dolor."
          error={errors.areas_count}
        >
          <input style={inp} type="number" min="1" value={data.areas_count} onChange={set("areas_count")} placeholder="1" />
        </Field>
        <Field
          label="¿Qué han intentado antes?"
          hint="Consultorías, ERP, cambios de proceso. La epojé usa esto para refutar el diagnóstico falso del cliente."
          warn="Casi obligatorio: sin intentos previos, el naming inventa más de la cuenta."
          error={errors.previous_attempts}
        >
          <input
            style={inp}
            value={data.previous_attempts}
            onChange={set("previous_attempts")}
            placeholder="Ej: Consultoría 2023; cambio de ERP; tablero en Excel que nadie actualiza"
          />
        </Field>
        <Field
          label="¿Qué espera obtener con este diagnóstico? *"
          hint="Resultado que el sponsor quiere poder usar (plan, causa raíz, decisión)."
          warn="Si es vago («mejorar»), la Resolución y el Técnico se diluyen."
          error={errors.expected_outcome}
          span2
        >
          <textarea
            style={{ ...inp, minHeight: "72px", resize: "vertical" }}
            value={data.expected_outcome}
            onChange={set("expected_outcome")}
            placeholder="Ej: Tener causa raíz del retraso de cotización y un next step operable en 30 días."
          />
        </Field>
      </Section>

      <Section
        title="Alcance del caso"
        lead="Metadatos del encargo. No cambian el método; ordenan confidencialidad y plazos."
      >
        <Field
          label="ID de engagement (opcional)"
          hint="Código interno. Si lo dejás vacío, el sistema genera uno."
          error={errors.engagement_id}
        >
          <input style={inp} value={data.engagement_id} onChange={set("engagement_id")} placeholder="Ej: eng-2026-001" />
        </Field>
        <Field
          label="Fecha límite (opcional)"
          hint="Cuándo el sponsor espera el sello / paquete."
          error={errors.deadline}
        >
          <input style={inp} type="date" value={data.deadline} onChange={set("deadline")} />
        </Field>
        <Field
          label="Nivel de confidencialidad"
          hint="Quién puede ver el caso dentro de Sinergia / cliente."
          error={errors.confidentiality}
          span2
        >
          <select style={inp} value={data.confidentiality} onChange={set("confidentiality")}>
            <option value="Confidencial - Uso Estratégico">Confidencial — Uso Estratégico</option>
            <option value="Restringido - Solo Dirección">Restringido — Solo Dirección</option>
            <option value="Interno">Interno</option>
          </select>
        </Field>
      </Section>

      <div style={{ display: "flex", justifyContent: "flex-end", paddingTop: "8px" }}>
        <button onClick={onNext} style={{
          height: "38px", padding: "0 24px", background: "#171717", color: "#f4f1ea",
          border: "none", fontSize: "12px", fontFamily: "IBM Plex Mono, monospace", cursor: "pointer",
        }}>
          Siguiente →
        </button>
      </div>
    </div>
  );
}
