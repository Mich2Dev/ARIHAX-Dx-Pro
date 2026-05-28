# Instrucciones de Contexto: Arquitectura, Seguridad y Gobernanza de ARHIAX Dx Pro

**Objetivo para la IA:** 
Actúa como un Arquitecto de Software y Experto en Ciberseguridad. Utiliza la siguiente información técnica sobre la plataforma "ARHIAX Dx Pro" (de Sinergia Consulting Group) para preparar un documento de sustentación (FAQ técnico, whitepaper o presentación de defensa). El objetivo es responder a preguntas exigentes de gerentes de TI, CISO (Chief Information Security Officers) o auditores sobre cómo funciona el sistema, dónde corre y cómo garantiza la seguridad de los datos empresariales.

---

## 1. ¿Dónde corre el sistema? (Despliegue)
ARHIAX Dx Pro no es un simple SaaS multitenant. Está diseñado bajo el principio de **"Boundary Product"** (Límite de Producto).
*   **Modelo Standalone:** Corre como un *Runtime Independiente* (Standalone Governed Diagnostic Runtime).
*   **Alojamiento Flexible:** Puede desplegarse directamente en la infraestructura controlada por el cliente (Client-hosted) o en un entorno aislado (Single-tenant) provisto por Sinergia. Esto asegura que los datos estratégicos del cliente nunca se mezclan con los de otras empresas.
*   **Componentes:** Funciona con contenedores (Docker), separando estrictamente la base de datos (PostgreSQL), la ejecución de agentes (Worker) y el motor de gobernanza (Puerto 8088).

## 2. ¿Cómo funciona bajo el capó? (Ejecución de IA)
En lugar de depender de un solo modelo de lenguaje (LLM) que puede "alucinar", ARHIAX Dx Pro utiliza un **Fusion Layer (Capa de Fusión)** con un pipeline orquestado de múltiples agentes especializados:
*   **Agentes Desacoplados:** Agentes individuales para tareas matemáticas (Síntesis Bayesiana), psicometría (Evaluación de fiabilidad IRR) y redacción ejecutiva.
*   **Aislamiento de Tareas:** Ningún agente tiene acceso a toda la información; cada uno recibe solo el contexto necesario para su tarea, minimizando el riesgo de fuga de contexto.
*   **HIL (Human-in-the-Loop):** La IA no toma decisiones finales. La IA propone una "Tesis Ejecutiva" y un "Paquete de Inteligencia", que deben pasar obligatoriamente por una revisión y aprobación humana (el consultor) antes de generar el reporte final.

## 3. ¿Cómo maneja la seguridad y la confianza? (Gobernanza Estricta)
Esta es la ventaja competitiva clave frente a cualquier otra IA del mercado. ARHIAX Dx Pro implementa el protocolo **PMEL/ATK**:
*   **PMEL (Policy, Method, Evidence, Logic):** *Antes* de que cualquier agente de IA ejecute una tarea (como analizar un dato o generar un texto), pasa por un motor de políticas (basado en **OPA - Open Policy Agent**). El motor verifica si la IA tiene el consentimiento (T1, T3) y el nivel de autonomía permitido. Si no lo tiene, la acción se bloquea.
*   **Ledger de Evidencia Inmutable:** ARHIAX mantiene un registro tipo blockchain (JSONL append-only). Cada decisión, permiso concedido y resultado matemático se guarda aquí.
*   **Firma Criptográfica (HMAC Chaining):** Cada bloque en el Ledger está enlazado criptográficamente con el anterior mediante HMAC-SHA256. Es matemáticamente imposible alterar un diagnóstico pasado sin romper la cadena.
*   **Certificados de Procedencia:** Al finalizar, el sistema emite un certificado digital. Si un auditor pregunta "¿De dónde salió este gráfico?", el certificado demuestra la traza criptográfica exacta desde la respuesta del empleado hasta la conclusión en el PDF.

## 4. Preguntas Frecuentes a Responder (Instrucción para la IA)
Con base en lo anterior, por favor genera respuestas detalladas y persuasivas (en lenguaje técnico pero gerencial) para las siguientes preguntas típicas de un cliente exigente:
1. *"Nuestra política prohíbe subir datos estratégicos a IAs públicas como ChatGPT. ¿Cómo garantizan que nuestros datos no entrenarán modelos de terceros?"*
2. *"Si la IA toma una decisión equivocada en el diagnóstico, ¿cómo sabemos qué pasó?"*
3. *"¿Qué pasa si alguien manipula las respuestas de la base de datos para que el reporte salga favorable?"*
4. *"¿Cómo garantizan la continuidad de negocio y el control de accesos durante el diagnóstico?"*

---
**Instrucción Final para la IA:** 
El tono debe ser de autoridad técnica, transmitiendo que Sinergia Consulting Group no usa "IA genérica", sino un motor de consultoría gobernado de grado militar/financiero (Governance-First AI).
