/**
 * Design tokens — paleta industrial ARHIAX
 * Usar estas constantes en vez de hardcodear colores/fonts.
 */

export const C = {
  ink:     "#171717",
  char:    "#222522",
  gray:    "#706f69",
  paper:   "#f4f1ea",
  moss:    "#56624b",
  clay:    "#9b6d4d",
  navy:    "#243c4f",
  red:     "#8b3a3a",
  border:  "rgba(23,23,23,0.14)",
  borderSm:"rgba(23,23,23,0.08)",
  cardBg:  "rgba(244,241,234,0.96)",
  glassBg: "rgba(255,255,255,0.72)",
} as const;

export const F = {
  mono:  "IBM Plex Mono, monospace",
  serif: "Cormorant Garamond, Georgia, serif",
  sans:  "Manrope, sans-serif",
} as const;

export const S = {
  xs:  "10px",
  sm:  "11px",
  md:  "13px",
  lg:  "16px",
} as const;

/** Badge de estado para casos Pro — máquina completa */
export const PRO_STATUS_COLOR: Record<string, string> = {
  draft:              C.gray,
  designing:          C.navy,
  design_recovering:  C.navy,
  design_failed:      C.red,
  naming:             C.navy,
  naming_failed:      C.red,
  survey_open:        C.clay,
  running:            C.navy,
  synthesis_failed:   C.red,
  review_pending:     C.clay,
  review_ready:       C.clay, // legacy alias
  approved:           C.moss,
  published:          C.moss,
  rejected:           C.red,
  error:              C.red,
};

export const PRO_STATUS_LABEL: Record<string, string> = {
  draft:              "Borrador",
  designing:          "Diseñando instrumento",
  design_recovering:  "Recuperando arquitectura",
  design_failed:      "Arquitectura detenida",
  naming:             "Nombrando fenómeno",
  naming_failed:      "Fenómeno detenido",
  survey_open:        "Campo abierto",
  running:            "Síntesis en curso",
  synthesis_failed:   "Síntesis detenida",
  review_pending:     "Listo para sellar",
  review_ready:       "Listo para sellar", // legacy alias
  approved:           "Sellado",
  published:          "Publicado",
  rejected:           "Rechazado",
  error:              "Error",
};

/** Aprobación humana (columna aparte de case_status) */
export const PRO_APPROVAL_LABEL: Record<string, string> = {
  draft:     "Sin sello",
  pending:   "Pendiente",
  approved:  "Sellado",
  published: "Publicado",
  rejected:  "Rechazado",
};
