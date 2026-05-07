"use client";

import { useState } from "react";
import { useParams } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { apiPro } from "@/lib/api-pro";
import { formatDate } from "@/lib/utils";
import { Loader2, ChevronLeft, Check, X, Send } from "lucide-react";
import { ProFusionPipeline } from "@/components/features/pro/ProFusionPipeline";
import { ProResultsPanel, ProGovernancePanel, ProAutonometer, ProExecutionMetrics } from "@/components/features/pro/ProResultsPanel";

// ── helpers ───────────────────────────────────────────────────────────────────
const STATUS_COLOR: Record<string, string> = {
  draft: '#706f69', running: '#243c4f', review_ready: '#9b6d4d',
  approved: '#56624b', published: '#56624b', rejected: '#8b3a3a',
};
const STATUS_LABEL: Record<string, string> = {
  draft: 'Borrador', running: 'Ejecutando', review_ready: 'En revisión',
  approved: 'Aprobado', published: 'Publicado', rejected: 'Rechazado',
};

// ── page ──────────────────────────────────────────────────────────────────────
export default function ProCaseDetailPage() {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const [reviewComment, setReviewComment] = useState("");

  const { data: caseData, isLoading } = useQuery({
    queryKey: ["pro-case", id],
    queryFn: () => apiPro.get(`/pro/cases/${id}`).then(r => r.data),
    refetchInterval: (q: any) => q.state.data?.case_status === "running" ? 4000 : false,
  });

  const approvalMutation = useMutation({
    mutationFn: ({ action, comment }: { action: string; comment?: string }) =>
      apiPro.post(`/pro/cases/${id}/approval`, { action, comment }).then(r => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["pro-case", id] });
      qc.invalidateQueries({ queryKey: ["pro-cases"] });
      setReviewComment("");
    },
  });

  if (isLoading) return (
    <div style={{ display: "flex", justifyContent: "center", padding: "80px 0" }}>
      <Loader2 size={24} style={{ color: "#706f69", animation: "spin 1s linear infinite" }} />
    </div>
  );

  if (!caseData) return (
    <div style={{ padding: "48px 0", textAlign: "center", color: "#706f69", fontFamily: "IBM Plex Mono, monospace", fontSize: "13px" }}>
      Caso no encontrado.
    </div>
  );

  const c = caseData;
  const statusColor = STATUS_COLOR[c.case_status] ?? "#706f69";
  const isRunning   = c.case_status === "running";
  const canApprove  = c.case_status === "review_ready";
  const isDone      = ["review_ready", "approved", "published"].includes(c.case_status);

  return (
    <div style={{ fontFamily: "Manrope, sans-serif" }}>

      {/* Header */}
      <div style={{
        minHeight: "92px", display: "flex", alignItems: "flex-start",
        justifyContent: "space-between", gap: "24px",
        borderBottom: "1px solid rgba(23,23,23,0.14)", paddingBottom: "20px",
      }}>
        <div>
          <p style={{ margin: 0, color: "#56624b", fontSize: "12px", fontFamily: "IBM Plex Mono, monospace" }}>
            § caso · {c.case_id ?? id}
          </p>
          <h1 style={{ margin: "8px 0 0", fontFamily: "Cormorant Garamond, Georgia, serif", fontWeight: 500, fontSize: "48px", lineHeight: 0.96, color: "#171717" }}>
            {c.client_name}
          </h1>
          <div style={{ display: "flex", alignItems: "center", gap: "12px", marginTop: "10px", flexWrap: "wrap" }}>
            <span style={{
              display: "inline-flex", alignItems: "center", gap: "6px",
              padding: "3px 10px", fontSize: "11px",
              fontFamily: "IBM Plex Mono, monospace", fontWeight: 500,
              background: `${statusColor}18`, color: statusColor,
              border: `1px solid ${statusColor}40`,
            }}>
              {isRunning && <Loader2 size={10} style={{ animation: "spin 1s linear infinite" }} />}
              {STATUS_LABEL[c.case_status] ?? c.case_status}
            </span>
            <span style={{ fontSize: "12px", color: "#706f69" }}>{c.domain}</span>
            <span style={{ fontSize: "12px", color: "#706f69" }}>{formatDate(c.created_at)}</span>
          </div>
        </div>
        <Link href="/dashboard-pro" style={{
          display: "flex", alignItems: "center", gap: "6px", minHeight: "42px",
          border: "1px solid rgba(23,23,23,0.14)", padding: "9px 14px",
          background: "transparent", color: "#706f69",
          fontSize: "12px", fontFamily: "IBM Plex Mono, monospace", textDecoration: "none",
        }}>
          <ChevronLeft size={14} /> Casos
        </Link>
      </div>

      {/* Banners de estado */}
      {isRunning && (
        <div style={{
          marginTop: "20px", display: "flex", alignItems: "center", gap: "12px",
          padding: "16px 20px", border: "1px solid rgba(36,60,79,0.3)",
          borderLeft: "3px solid #243c4f", background: "rgba(36,60,79,0.05)",
        }}>
          <Loader2 size={16} style={{ color: "#243c4f", animation: "spin 1s linear infinite", flexShrink: 0 }} />
          <div>
            <p style={{ margin: 0, fontSize: "13px", fontWeight: 500, color: "#243c4f" }}>
              Ciclo de fusión en ejecución
            </p>
            <p style={{ margin: "4px 0 0", fontSize: "12px", color: "#706f69" }}>
              El agente está procesando las etapas gobernadas. Esta pantalla se actualiza automáticamente.
            </p>
          </div>
        </div>
      )}

      {canApprove && (
        <div style={{
          marginTop: "20px", padding: "16px 20px",
          border: "1px solid rgba(155,109,77,0.3)", borderLeft: "3px solid #9b6d4d",
          background: "rgba(155,109,77,0.05)", display: "flex", alignItems: "center", justifyContent: "space-between", gap: "16px",
        }}>
          <div>
            <p style={{ margin: 0, fontSize: "13px", fontWeight: 500, color: "#9b6d4d" }}>
              Esperando aprobación HIL
            </p>
            <p style={{ margin: "4px 0 0", fontSize: "12px", color: "#706f69" }}>
              El diagnóstico completó el ciclo de fusión y está listo para revisión humana.
            </p>
          </div>
        </div>
      )}

      {/* Layout principal: sidebar + contenido */}
      <div style={{ display: "flex", gap: "1px", marginTop: "28px", background: "rgba(23,23,23,0.14)", alignItems: "start" }}>

        {/* Sidebar izquierdo */}
        <div style={{ width: "280px", flexShrink: 0, display: "flex", flexDirection: "column", gap: "1px" }}>
          <ProGovernancePanel caseData={c} />
          <ProAutonometer />
          <ProExecutionMetrics caseData={c} />

          {/* HIL — Aprobación */}
          <div style={{ background: "#222522", padding: "20px" }}>
            <p style={{ margin: "0 0 16px", fontSize: "11px", fontFamily: "IBM Plex Mono, monospace", color: "rgba(244,241,234,0.5)", fontWeight: 500 }}>
              CONTROL HUMANO · HIL
            </p>
            {!canApprove ? (
              <p style={{ color: "rgba(244,241,234,0.4)", fontSize: "12px", fontFamily: "IBM Plex Mono, monospace" }}>
                {isRunning
                  ? "Disponible al terminar el ciclo."
                  : c.case_status === "approved" || c.case_status === "published"
                  ? "✓ Caso aprobado."
                  : c.case_status === "rejected"
                  ? "✗ Caso rechazado."
                  : "El caso debe estar en revisión."}
              </p>
            ) : (
              <div style={{ display: "grid", gap: "12px" }}>
                <textarea
                  value={reviewComment}
                  onChange={e => setReviewComment(e.target.value)}
                  placeholder="Comentario (opcional)..."
                  rows={3}
                  style={{
                    width: "100%", border: "1px solid rgba(244,241,234,0.16)", padding: "10px 12px",
                    background: "rgba(244,241,234,0.06)", color: "#f4f1ea",
                    fontFamily: "Manrope, sans-serif", fontSize: "12px", resize: "vertical",
                    outline: "none", boxSizing: "border-box",
                  }}
                />
                <div style={{ display: "grid", gap: "6px" }}>
                  {[
                    { action: "approve", label: "Aprobar",  icon: Check, color: "#56624b" },
                    { action: "publish", label: "Publicar", icon: Send,  color: "#243c4f" },
                    { action: "reject",  label: "Rechazar", icon: X,     color: "#8b3a3a" },
                  ].map(({ action, label, icon: Icon, color }) => (
                    <button
                      key={action}
                      onClick={() => approvalMutation.mutate({ action, comment: reviewComment })}
                      disabled={approvalMutation.isPending}
                      style={{
                        display: "flex", alignItems: "center", gap: "8px",
                        minHeight: "36px", border: `1px solid ${color}60`, padding: "8px 12px",
                        background: `${color}20`, color: "#f4f1ea",
                        fontSize: "12px", fontFamily: "IBM Plex Mono, monospace",
                        cursor: approvalMutation.isPending ? "not-allowed" : "pointer",
                        opacity: approvalMutation.isPending ? 0.5 : 1,
                        width: "100%",
                      }}
                    >
                      <Icon size={12} /> {label}
                    </button>
                  ))}
                </div>
                {approvalMutation.isError && (
                  <p style={{ margin: 0, color: "#f4a0a0", fontSize: "11px" }}>Error al procesar.</p>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Contenido principal */}
        <div style={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column", gap: "1px" }}>

          {/* Pipeline de fusión */}
          <ProFusionPipeline caseData={c} />

          {/* Resultados — solo cuando hay datos */}
          {isDone && (c.fusion_result || c.report_result) && (
            <ProResultsPanel caseData={c} caseId={id} />
          )}

          {/* Evidencia del caso */}
          {(c.evidence ?? []).length > 0 && (
            <div style={{ background: "rgba(244,241,234,0.96)", padding: "24px" }}>
              <p style={{ margin: "0 0 16px", fontSize: "11px", fontFamily: "IBM Plex Mono, monospace", color: "#706f69", fontWeight: 500 }}>
                EVIDENCIA GOBERNADA · {c.evidence.length} entradas
              </p>
              <div style={{ display: "grid", gap: "1px", background: "rgba(23,23,23,0.14)" }}>
                {c.evidence.map((e: any, i: number) => (
                  <div key={i} style={{ background: "#f4f1ea", padding: "12px 16px", display: "grid", gridTemplateColumns: "160px 1fr 100px 100px", gap: "12px", alignItems: "center" }}>
                    <span style={{ fontSize: "10px", fontFamily: "IBM Plex Mono, monospace", color: "#9b6d4d", fontWeight: 500 }}>
                      {e.event_type}
                    </span>
                    <span style={{ fontSize: "11px", fontFamily: "IBM Plex Mono, monospace", color: "#706f69", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {e.trace_id ?? "—"}
                    </span>
                    <span style={{ fontSize: "11px", fontFamily: "IBM Plex Mono, monospace", color: e.outcome === "PERMIT" ? "#56624b" : "#9b6d4d" }}>
                      {e.outcome ?? "—"}
                    </span>
                    <span style={{ fontSize: "11px", color: "#706f69" }}>{formatDate(e.created_at)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Estado vacío */}
          {!isRunning && !isDone && (
            <div style={{ background: "rgba(244,241,234,0.96)", padding: "48px 24px", textAlign: "center" }}>
              <p style={{ color: "#706f69", fontSize: "13px", fontFamily: "IBM Plex Mono, monospace" }}>
                {c.case_status === "rejected"
                  ? "Caso rechazado. Puedes resubmitirlo desde el panel HIL."
                  : "Sin datos de ejecución aún."}
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
