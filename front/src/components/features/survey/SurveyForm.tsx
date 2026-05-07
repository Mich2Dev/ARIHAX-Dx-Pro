"use client";

import { useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Spinner } from "@/components/ui/Spinner";
import { CheckCircle } from "lucide-react";

interface Question {
  id: string;
  dimension: string;
  text: string;
  type: "likert_5" | "open_text" | "multiple_choice";
  roles: string[];
}

// ── Robust question parser ────────────────────────────────────────────────────
function parseQuestions(questionsData: any): Question[] {
  if (!questionsData) return [];

  let data = questionsData;

  // If Gemini returned raw_output (truncated/unparsed JSON), try to parse it
  if (data.raw_output) {
    try {
      data = JSON.parse(data.raw_output);
    } catch {
      const match = data.raw_output.match(/\{[\s\S]*\}/);
      if (match) {
        try { data = JSON.parse(match[0]); } catch { return []; }
      } else {
        return [];
      }
    }
  }

  let questions: any[] = [];
  if (Array.isArray(data)) {
    questions = data;
  } else if (data.questions && Array.isArray(data.questions)) {
    questions = data.questions;
  } else {
    return [];
  }

  return questions.map((q: any, i: number) => ({
    id: q.id ?? `Q${i + 1}`,
    dimension: q.dimension ?? q.dim ?? "General",
    text: q.text ?? q.texto ?? q.question ?? q.pregunta ?? `Pregunta ${i + 1}`,
    type: normalizeType(q.type ?? q.tipo ?? q.escala ?? "likert_5"),
    roles: normalizeRoles(q.roles ?? q.rol_target ?? q.role ?? "all"),
  }));
}

function normalizeType(t: string): "likert_5" | "open_text" | "multiple_choice" {
  const s = String(t).toLowerCase();
  if (s.includes("open") || s.includes("text") || s.includes("abierta") || s.includes("libre")) return "open_text";
  if (s.includes("multiple") || s.includes("choice")) return "multiple_choice";
  return "likert_5";
}

function normalizeRoles(r: any): string[] {
  if (Array.isArray(r)) return r;
  const s = String(r).toLowerCase();
  if (s === "all" || s === "todos" || s === "all roles" || s === "all_roles") {
    return ["Estratégico", "Táctico", "Operativo"];
  }
  if (s.includes(",")) return s.split(",").map((x: string) => x.trim());
  if (s.includes("estrat")) return ["Estratégico"];
  if (s.includes("tact") || s.includes("táct")) return ["Táctico"];
  if (s.includes("operat")) return ["Operativo"];
  return ["Estratégico", "Táctico", "Operativo"];
}

function getQuestionsForRole(questions: Question[], branching: any, role: string): Question[] {
  // Try branching role_tracks first
  if (branching?.role_tracks?.[role]) {
    const track = branching.role_tracks[role];
    let ids: string[] = [];
    if (Array.isArray(track.question_ids)) {
      ids = track.question_ids;
    } else if (typeof track.question_ids === "string") {
      ids = track.question_ids.split(/[\s,]+/).filter(Boolean);
    }
    if (ids.length > 0) {
      const qMap = new Map(questions.map(q => [q.id, q]));
      const result = ids.map(id => qMap.get(id)).filter(Boolean) as Question[];
      if (result.length > 0) return result;
    }
  }
  // Fallback: filter by roles field
  const filtered = questions.filter(q => q.roles.includes(role));
  // If still nothing, return all questions (better than blank)
  return filtered.length > 0 ? filtered : questions;
}

export function SurveyForm({ token }: { token: string }) {
  const [step, setStep] = useState<"role" | "questions" | "completed">("role");
  const [role, setRole] = useState<string>("");
  const [currentQ, setCurrentQ] = useState(0);
  const [answers, setAnswers] = useState<Record<string, any>>({});
  const [openAnswers, setOpenAnswers] = useState<Record<string, string>>({});

  const { data: survey, isLoading, error } = useQuery({
    queryKey: ["survey", token],
    queryFn: () => api.get(`/survey/${token}`).then((r) => r.data),
    retry: false,
  });

  const submitMutation = useMutation({
    mutationFn: (payload: any) =>
      api.post(`/survey/${token}/submit`, payload).then((r) => r.data),
    onSuccess: () => setStep("completed"),
  });

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <Spinner className="w-8 h-8" />
      </div>
    );
  }

  if (error || !survey) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50 p-4">
        <div className="bg-white rounded-2xl border border-gray-200 shadow-sm p-8 max-w-md text-center">
          <h1 className="text-xl font-bold text-gray-900 mb-2">Encuesta no encontrada</h1>
          <p className="text-sm text-gray-500">Esta encuesta no existe o ha sido cerrada.</p>
        </div>
      </div>
    );
  }

  const allQuestions = parseQuestions(survey.questions);
  const questionsForRole = role
    ? getQuestionsForRole(allQuestions, survey.branching, role)
    : [];

  const currentQuestion = questionsForRole[currentQ];
  const progress = questionsForRole.length > 0
    ? ((currentQ + 1) / questionsForRole.length) * 100
    : 0;

  // ── Step 1: Role Selection ────────────────────────────────────────────────
  if (step === "role") {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-brand-50 to-gray-50 p-4">
        <div className="bg-white rounded-2xl border border-gray-200 shadow-lg p-8 max-w-lg w-full">
          <div className="text-center mb-6">
            <h1 className="text-2xl font-bold text-gray-900 mb-2">Diagnóstico Organizacional</h1>
            <p className="text-lg font-semibold text-brand-600">{survey.organization_name}</p>
          </div>

          <div className="bg-gray-50 rounded-xl p-4 mb-6">
            <p className="text-sm text-gray-700 leading-relaxed">
              Estamos realizando un diagnóstico para mejorar nuestros procesos.
              Tus respuestas son <strong>anónimas y confidenciales</strong>.
            </p>
            <p className="text-xs text-gray-500 mt-2">
              Tiempo estimado: {survey.estimated_minutes} minutos
            </p>
          </div>

          <div className="space-y-3 mb-6">
            <p className="text-sm font-semibold text-gray-700 mb-2">Selecciona tu rol:</p>
            {["Estratégico", "Táctico", "Operativo"].map((r) => (
              <button
                key={r}
                onClick={() => setRole(r)}
                className={`w-full text-left p-4 rounded-xl border-2 transition-all ${
                  role === r
                    ? "border-brand-500 bg-brand-50"
                    : "border-gray-200 hover:border-brand-300 bg-white"
                }`}
              >
                <div className="flex items-center gap-3">
                  <div className={`w-5 h-5 rounded-full border-2 flex items-center justify-center ${
                    role === r ? "border-brand-500 bg-brand-500" : "border-gray-300"
                  }`}>
                    {role === r && <div className="w-2 h-2 rounded-full bg-white" />}
                  </div>
                  <div>
                    <p className="font-semibold text-gray-900">{r}</p>
                    <p className="text-xs text-gray-500">
                      {r === "Estratégico" && "Director, C-suite, Gerente General"}
                      {r === "Táctico" && "Gerente, Coordinador, Jefe de área"}
                      {r === "Operativo" && "Analista, Operador, Técnico"}
                    </p>
                  </div>
                </div>
              </button>
            ))}
          </div>

          <button
            onClick={() => setStep("questions")}
            disabled={!role}
            className="w-full bg-brand-500 hover:bg-brand-600 disabled:bg-gray-300 text-white font-semibold py-3 rounded-xl transition-colors"
          >
            {role
              ? `Comenzar (${getQuestionsForRole(allQuestions, survey.branching, role).length} preguntas)`
              : "Selecciona un rol para continuar"}
          </button>
        </div>
      </div>
    );
  }

  // ── Step 2: Questions ──────────────────────────────────────────────────────
  if (step === "questions") {
    if (questionsForRole.length === 0) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-gray-50 p-4">
          <div className="bg-white rounded-2xl border border-gray-200 shadow-sm p-8 max-w-md text-center">
            <h1 className="text-xl font-bold text-gray-900 mb-2">Sin preguntas disponibles</h1>
            <p className="text-sm text-gray-500 mb-4">
              No hay preguntas para el rol <strong>{role}</strong>.
            </p>
            <button onClick={() => setStep("role")} className="text-brand-500 hover:underline text-sm">
              ← Volver
            </button>
          </div>
        </div>
      );
    }

    if (!currentQuestion) {
      submitMutation.mutate({ role, answers, open_answers: openAnswers });
      return <div className="min-h-screen flex items-center justify-center bg-gray-50"><Spinner className="w-8 h-8" /></div>;
    }

    const handleNext = () => {
      if (currentQ < questionsForRole.length - 1) {
        setCurrentQ(currentQ + 1);
      } else {
        submitMutation.mutate({ role, answers, open_answers: openAnswers });
      }
    };

    const isAnswered = currentQuestion.type === "open_text"
      ? !!openAnswers[currentQuestion.id]?.trim()
      : answers[currentQuestion.id] !== undefined;

    return (
      <div className="min-h-screen bg-gray-50 py-8 px-4">
        <div className="max-w-2xl mx-auto">
          <div className="bg-white rounded-2xl border border-gray-200 shadow-sm p-6 mb-4">
            <div className="flex items-center justify-between mb-2">
              <p className="text-sm font-semibold text-gray-700">
                Pregunta {currentQ + 1} de {questionsForRole.length}
              </p>
              <p className="text-xs text-gray-500">{Math.round(progress)}%</p>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-2">
              <div className="bg-brand-500 h-2 rounded-full transition-all" style={{ width: `${progress}%` }} />
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-gray-200 shadow-sm p-8">
            <p className="text-xs font-semibold text-brand-600 mb-2">{currentQuestion.dimension}</p>
            <h2 className="text-lg font-semibold text-gray-900 mb-6">{currentQuestion.text}</h2>

            {currentQuestion.type === "likert_5" && (
              <div className="space-y-3">
                {[
                  { value: 1, label: "Nunca / Totalmente en desacuerdo" },
                  { value: 2, label: "Rara vez / En desacuerdo" },
                  { value: 3, label: "A veces / Neutral" },
                  { value: 4, label: "Frecuentemente / De acuerdo" },
                  { value: 5, label: "Siempre / Totalmente de acuerdo" },
                ].map((option) => (
                  <button
                    key={option.value}
                    onClick={() => setAnswers({ ...answers, [currentQuestion.id]: option.value })}
                    className={`w-full text-left p-4 rounded-xl border-2 transition-all ${
                      answers[currentQuestion.id] === option.value
                        ? "border-brand-500 bg-brand-50"
                        : "border-gray-200 hover:border-brand-300"
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      <div className={`w-5 h-5 rounded-full border-2 flex items-center justify-center ${
                        answers[currentQuestion.id] === option.value
                          ? "border-brand-500 bg-brand-500" : "border-gray-300"
                      }`}>
                        {answers[currentQuestion.id] === option.value && (
                          <div className="w-2 h-2 rounded-full bg-white" />
                        )}
                      </div>
                      <span className="font-medium text-gray-700">{option.value}. {option.label}</span>
                    </div>
                  </button>
                ))}
              </div>
            )}

            {currentQuestion.type === "open_text" && (
              <textarea
                value={openAnswers[currentQuestion.id] || ""}
                onChange={(e) => setOpenAnswers({ ...openAnswers, [currentQuestion.id]: e.target.value })}
                placeholder="Escribe tu respuesta aquí..."
                className="w-full h-32 p-4 border-2 border-gray-200 rounded-xl focus:border-brand-500 focus:outline-none resize-none"
              />
            )}

            <div className="flex gap-3 mt-8">
              <button
                onClick={() => currentQ > 0 ? setCurrentQ(currentQ - 1) : setStep("role")}
                className="px-6 py-3 border-2 border-gray-200 rounded-xl font-semibold text-gray-700 hover:border-gray-300 transition-colors"
              >
                ← Anterior
              </button>
              <button
                onClick={handleNext}
                disabled={!isAnswered || submitMutation.isPending}
                className="flex-1 bg-brand-500 hover:bg-brand-600 disabled:bg-gray-300 text-white font-semibold py-3 rounded-xl transition-colors flex items-center justify-center gap-2"
              >
                {submitMutation.isPending ? (
                  <><Spinner className="w-4 h-4 border-white border-t-brand-200" />Enviando...</>
                ) : currentQ === questionsForRole.length - 1 ? "Enviar Respuestas ✓" : "Siguiente →"}
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // ── Step 3: Completed ──────────────────────────────────────────────────────
  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-green-50 to-gray-50 p-4">
      <div className="bg-white rounded-2xl border border-gray-200 shadow-lg p-8 max-w-md text-center">
        <div className="w-16 h-16 bg-green-100 rounded-full flex items-center justify-center mx-auto mb-4">
          <CheckCircle size={32} className="text-green-600" />
        </div>
        <h1 className="text-2xl font-bold text-gray-900 mb-2">¡Encuesta Completada!</h1>
        <p className="text-sm text-gray-600 leading-relaxed mb-6">
          Gracias por tu participación. Tus respuestas ayudarán a mejorar nuestros procesos.
        </p>
        <p className="text-xs text-gray-400">Tus respuestas han sido guardadas de forma anónima.</p>
      </div>
    </div>
  );
}
