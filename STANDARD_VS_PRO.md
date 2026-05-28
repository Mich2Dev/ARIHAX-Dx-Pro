# ARHIAX Dx: Comparativa Standard vs Pro

Este documento detalla las diferencias fundamentales entre las dos versiones de la plataforma ARHIAX Dx: **Standard** y **Pro**. 

La diferencia principal radica en el nivel de **gobernanza, seguridad, auditabilidad y profundidad analítica** del proceso de diagnóstico.

---

## 1. ARHIAX Dx (Standard)

Es la plataforma base diseñada para la gestión operativa fluida, ejecución de diagnósticos organizacionales y recolección de datos.

*   **Enfoque Principal:** Operación ágil, gestión de encuestas y recolección masiva de datos.
*   **Arquitectura Base:** Pipeline de 18 agentes de IA que procesan la información de manera secuencial (Next.js en el frontend, FastAPI en el backend, base de datos PostgreSQL).
*   **Funcionalidades Clave:**
    *   Gestión completa de ciclos de encuestas.
    *   Generación automatizada de reportes en formatos PDF y DOCX.
    *   Panel de administración intuitivo para consultores.
    *   Flujo estándar de revisión humana (Human-in-the-Loop o HIL).

## 2. ARHIAX Dx Pro

Es un **runtime de diagnóstico gobernado e independiente (standalone)**. Está diseñado específicamente para entornos corporativos o consultivos de alto nivel que exigen máxima integridad, pruebas irrefutables y un análisis predictivo avanzado.

*   **Enfoque Principal:** Gobernanza estricta, auditabilidad criptográfica y síntesis consultiva profunda.
*   **Gobernanza por Diseño (PMEL/ATK):** Cada decisión o acción tomada por la IA debe pasar por una cadena de evaluación de políticas (PMEL) y una agregación de resultados (ATK). Esto valida la autonomía del agente, el consentimiento y los límites de seguridad *antes* de que se ejecute cualquier acción.
*   **Evidencia Inmutable y Criptográfica:** Integra un **Ledger de Evidencia** (un registro similar a blockchain). Cada paso del diagnóstico se firma criptográficamente utilizando HMAC. Esto garantiza de forma matemática que el proceso y los resultados no han sido manipulados.
*   **Capacidades Avanzadas de IA (Fusion Layer):**
    *   **Síntesis Bayesiana:** Procesamiento avanzado para manejar la incertidumbre en los datos recolectados.
    *   **Psicometría Avanzada (IRR):** Evaluación de la calidad, coherencia y fiabilidad de las respuestas de los usuarios (Inter-Rater Reliability).
    *   **Banco de Preguntas Adaptativo:** Las encuestas cambian dinámicamente, adaptando las preguntas en tiempo real según las respuestas previas del usuario.
    *   **Certificados de Procedencia:** Emisión de certificados digitales que validan el origen, la cadena de custodia y la integridad de cada reporte final generado.
*   **Modelo de Despliegue:** Puede funcionar como un servicio totalmente independiente alojado en la infraestructura del cliente (client-hosted standalone) para maximizar la privacidad y el control de los datos.

---

## Tabla Comparativa Resumida

| Característica | ARHIAX Dx (Standard) | ARHIAX Dx Pro |
| :--- | :--- | :--- |
| **Objetivo Principal** | Gestión y ejecución ágil de diagnósticos | Auditoría corporativa y consultoría de precisión |
| **Agentes de IA** | Pipeline estándar de 18 agentes | Agentes especializados "Pro" (Bayesiano, Psicometría, Síntesis) |
| **Seguridad y Control** | Autenticación y roles estándar | Gobernanza PMEL + Agregación ATK |
| **Auditabilidad** | Logs de sistema tradicionales | Ledger de Evidencia inmutable (JSONL + HMAC) |
| **Integridad de Datos** | Confiabilidad de base de datos | Firmas criptográficas y Certificados de Procedencia |
| **Resultados Finales** | Reportes de diagnóstico estándar | Inteligencia Integrada y Tesis Ejecutiva de alto nivel |
| **Infraestructura** | Plataforma Web (SaaS / On-prem) | Runtime Gobernado Independiente (Standalone) |

## Conclusión

*   **ARHIAX Dx (Standard)** es la herramienta ideal para la gestión diaria y ejecución masiva de diagnósticos donde la agilidad es la prioridad.
*   **ARHIAX Dx Pro** es la solución definitiva cuando el resultado del diagnóstico debe ser **irrefutable, altamente auditable y de un nivel consultivo estratégico superior**, respaldado por procesos rigurosos de gobernanza y seguridad criptográfica.
