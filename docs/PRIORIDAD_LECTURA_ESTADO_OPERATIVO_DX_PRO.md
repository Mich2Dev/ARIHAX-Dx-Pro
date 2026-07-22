# PRIORIDAD DE LECTURA — Estado operativo Dx Pro

**Leer este documento primero** al clonar el repositorio o incorporarse al equipo.

| Campo | Valor |
|-------|-------|
| **Rama activa** | `dev` (sincronizada con `main`) |
| **Commit de referencia** | `68b00f1` — prioridad de lectura alineada al estado real (Documentos 1·2·3 + fallbacks G01/G03/G06/G12/G13) |
| **Fecha de corte** | 22 de julio de 2026 |
| **Repositorios** | Canónico: [Mich2Dev/ARHIAX-Dx-Pro](https://github.com/Mich2Dev/ARHIAX-Dx-Pro) · Espejo: [Marcelo7225/ARHIAX-Dx-Pro](https://github.com/Marcelo7225/ARHIAX-Dx-Pro) |
| **Caso piloto de referencia** | **CD Global** — construcción / climatización retail |
| **Producción** | https://arhiax-dx-pro-187668243215.southamerica-east1.run.app/ |

---

## 1. Qué es Dx Pro (en una frase)

**Dx Pro** nombra el fenómeno, resuelve la contradicción (motor), prueba en Campo y entrega un **paquete de 3 roles** — no un PDF monstruo:

1. **DX** — fenómeno + motor (equipo / método)  
2. **Ejecutivo** — decisión para sponsor / junta (PDF / DOCX / MD)  
3. **Técnico** — implementación anclada al motor (DOCX / MD)  

Después **Dx se retira**; la implementación es otro equipo.

Referencia metodológica interna: carpeta `caso_ivania_Ray_miller_jefe/` (método Governex / Siete Puntas, formulario de descubrimiento, TRs).

---

## 2. En qué punto estamos AHORA (julio 2026)

Fase: **paquete de entrega claro + pipeline que se recupera solo** cuando Gemini falla JSON o se desvía del síntoma.

| Estado | Descripción |
|--------|-------------|
| **Hecho** | Wizard con hints por campo · Documentos 1·DX / 2·Ejecutivo / 3·Técnico (MD+DOCX) · motor P01–P07 · coherencia G03/G04/G06/G12/G13 · fallbacks G01/G03/G06/G12/G13 · auto-reconcile de casos sellados corruptos · auditoría de etapas en UI |
| **En prueba local** | Casos guiados en `localhost:3001` — arquitectura a veces lenta o huérfana si se reinicia la API a mitad de G05+ |
| **Comportamiento correcto** | Compuertas `credit` / `vacation` / `hr_onboarding` siguen fail-closed si el LLM inventa dominio ajeno |
| **Pendiente inmediato** | Desplegar `dev` a Cloud Run · endurecer reanudación si el API se reinicia mid-pipeline · unificar contenido PDF/DOCX/MD del ejecutivo |

---

## 3. Mapa del producto (UI ↔ backend)

### 3.1 Wizard — `front/src/components/features/pro/wizard/`

| Paso UI | Componente | Qué captura |
|---------|------------|-------------|
| **Cliente / dolor** | `ProStep1Client.tsx` | Identidad, contacto, síntoma, intentos previos, `expected_outcome` (+ hints) |
| **Alcance** | `ProStep2Scope.tsx` | `survey_mode`, roles, dimensiones, **paquete hipótesis DDF** |
| **Revisión** | `ProStep3Review.tsx` | Checklist + consentimientos T1/T3 |

### 3.2 Workspace del caso — `CaseWorkspace.tsx`

| Vista | Rol |
|-------|-----|
| Encargo → Fenómeno → Resolución | Núcleo Dx (naming + motor) |
| Campo → Síntesis → Sello | Evidencia y firma |
| Mapa · Documentos | Auditoría y paquete 1·2·3 |

### 3.3 Descargas

| Pieza | Rutas |
|-------|--------|
| **1 · DX** | `GET .../download/phenomenon-internal` · `.../phenomenon-internal/docx` |
| **2 · Ejecutivo** | `GET .../download/{pdf\|docx\|markdown}` (post-sello) |
| **3 · Técnico** | `GET .../download/technical` · `.../technical/docx` |

### 3.4 Encuesta pública

- URL: `/survey/pro/{token}`
- Submit: `POST /pro/survey/{token}/submit` (sin auth)

---

## 4. Pipeline de agentes (G01–G14 + P01–P07)

### 4.1 Fases del caso (`ProCase.case_status`)

```
draft → designing → survey_open → running → review_pending → approved → published
                 ↘ design_failed / naming_failed → recover
                                                      ↘ error
```

### 4.2 Cuándo corre cada bloque

| Fase UI | Agentes | Orquestación |
|---------|---------|--------------|
| **Arquitectura** (al crear / recover) | G01–G08 + G09a/b/c | `pro.py` → `_generate_survey_background` |
| **Recolección** | — | Encuesta |
| **Fusión IA** | G10a–G14 | `pro.py` → `_run_diagnostic_background` |
| **Fenómeno** | P01–P07 | `phenomenon_engine.py` → `POST .../analyze` |

Listas: `back-api/src/api/pipeline/pro_pipeline_tools.py`

### 4.3 Resiliencia (no tumbar el caso)

| Etapa | Si Gemini falla / se desvía |
|-------|------------------------------|
| G01 | Fallback mandato anclado al intake (`pro_g01_fallback.py`) |
| G03 | Reintento + fallback cienciometría anclada (`pro_g03_fallback.py`) |
| G06 | Reintento + AS-IS anclado (`pro_g06_fallback.py`) |
| G12 / G13 | Fallbacks desde caso / G12 (`pro_g12_fallback.py`, `pro_g13_fallback.py`) |

La coherencia (`pro_coherence.py`) **sigue midiendo anclaje**; los fallbacks están hechos para **pasar el gate con el síntoma del caso**, no para inventar dominio ajeno.

### 4.4 Lo que NO está implementado (roadmap)

| Componente | Estado |
|------------|--------|
| Índice vectorial por `case_id` | No existe |
| Retrieval real Semantic Scholar / OpenAlex | No integrado |
| C09 INTERP Bridge | No cableado |

G03/G04 siguen siendo **prompts a Gemini** (literatura/benchmarks simulados), con gate de coherencia en código.

---

## 5. Problema histórico (prioridad ya mitigada)

### 5.1 Síntoma que motivó las compuertas

```text
g12_hallazgos: coherencia con el caso: contenido ajeno al caso (credit)
```

### 5.2 Reglas de drift (`pro_coherence.py`)

| ID | Temas bloqueados si no están en el intake |
|----|------------------------------------------|
| `credit` | solicitudes / aprobación de crédito |
| `vacation` | vacaciones / permisos genéricos |
| `hr_onboarding` | onboarding / nuevo ingreso |

### 5.3 Operación hoy

- Fail-closed para **contenido ajeno**.  
- Fail-recover para **JSON inválido** o **poca relación con el síntoma** en G01/G03 (reintento + fallback anclado).  
- Si la API se reinicia a mitad de arquitectura, una etapa puede quedar `running` huérfana → **Recuperar arquitectura**.

---

## 6. Qué hay en el código reciente (referencia `68b00f1` / `7d1949d`)

| Área | Archivos clave |
|------|----------------|
| Documentos 1·2·3 | `CaseWorkspace.tsx` (DocsHub), `pro_phenomenon_documents.py`, `pro_pack_docx.py`, rutas en `pro.py` |
| Wizard instructivo | `ProStep1Client.tsx`, `ProStep2Scope.tsx`, `ProStep3Review.tsx` |
| Fallbacks G01/G03 | `pro_g01_fallback.py`, `pro_g03_fallback.py`, `_run_g01_*` / `_run_g03_*` en `pro_pipeline_tools.py` |
| Coherencia | `pro_coherence.py` |
| Auto-reconcile sellado | `_reconcile_corrupt_case_status` en `pro.py` |

### Pendiente

| Ítem | Prioridad |
|------|-----------|
| Deploy Cloud Run de `dev` | Alta |
| Reanudar pipeline si el proceso API muere mid-stage | Alta |
| Mismo contenido en PDF / DOCX / MD del ejecutivo | Media |
| Índice de literatura por caso | Roadmap |

---

## 7. Caso piloto de referencia: CD Global

| Campo | Valor orientativo |
|-------|-------------------|
| Cliente | CD Global |
| Sector | Construcción |
| Dominio | Operaciones y producción |
| Síntoma | Lentitud cotización / requisición / liquidación / mantenimiento |
| Fenómeno (histórico local) | Saber operacional disperso / no sedimentado |

---

## 8. Desarrollo local

```bash
git clone https://github.com/Mich2Dev/ARHIAX-Dx-Pro.git
cd ARHIAX-Dx-Pro
git checkout dev
docker compose up -d --build
```

| URL | Uso |
|-----|-----|
| http://localhost:3001 | Front (imagen Docker — requiere rebuild tras cambios UI) |
| http://localhost:8000 | API (código montado en volumen) |

Login seed: `admin@arhiax.com` / ver `.env` (`SEED_*`).

```bash
docker compose restart api          # cambios back-api
docker compose build frontend && docker compose up -d frontend   # cambios front
```

### Sincronizar remotes

```bash
git push origin HEAD:dev && git push origin HEAD:main
git push marcelo HEAD:dev && git push marcelo HEAD:main
```

---

## 9. Archivos que DEBES conocer

| Prioridad | Ruta | Para qué |
|-----------|------|----------|
| ★★★ | `docs/PRIORIDAD_LECTURA_ESTADO_OPERATIVO_DX_PRO.md` | Este documento |
| ★★★ | `front/.../case-workspace/CaseWorkspace.tsx` | Workspace + Documentos |
| ★★★ | `back-api/src/api/pipeline/pro_coherence.py` | Compuertas |
| ★★★ | `back-api/src/api/pipeline/pro_pipeline_tools.py` | Orquestación + fallbacks |
| ★★ | `back-api/src/api/routers/pro.py` | API casos / recover / downloads |
| ★★ | `back-api/src/api/pipeline/phenomenon_engine.py` | Motor P01–P07 |
| ★★ | `docs/DX_PHENOMENON_ENGINE.md` | Spec fenómeno |

---

## 10. Glosario rápido

| Término | Significado |
|---------|-------------|
| **DX / Ejecutivo / Técnico** | Paquete de 3 roles en Documentos |
| **DDF** | Hipótesis con incidente vivido |
| **Fail-closed** | No entregar basura al cliente |
| **Fail-recover** | Reintento / fallback anclado sin inventar dominio |
| **HIL** | Sello humano antes del ejecutivo |
| **Motor** | Resolución TRIZ del fenómeno |

---

*Documento del equipo Dx Pro. Actualizar al desplegar a Cloud Run o al cambiar el paquete de entrega.*
