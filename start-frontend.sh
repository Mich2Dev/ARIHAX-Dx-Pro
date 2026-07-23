#!/bin/bash
# Cloud Run marca el contenedor listo cuando el PORT (3000) escucha.
# Si Next arranca antes que uvicorn :8000, /api/backend/* falla con ECONNREFUSED.
set -euo pipefail

echo "Waiting for pipeline API on 127.0.0.1:8000..."
for i in $(seq 1 120); do
  if curl -sf "http://127.0.0.1:8000/healthz" >/dev/null 2>&1; then
    echo "API ready after ${i}s — starting Next.js"
    exec node server.js
  fi
  sleep 1
done

echo "WARN: API not ready after 120s — starting Next.js anyway"
exec node server.js
