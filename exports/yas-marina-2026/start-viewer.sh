#!/usr/bin/env bash
cd "$(dirname "$0")"
echo "Serving Yas Marina 2026 standalone viewer at http://localhost:8080/"
(sleep 1 && (open http://localhost:8080/ 2>/dev/null || xdg-open http://localhost:8080/ 2>/dev/null || true)) &
if command -v python3 >/dev/null 2>&1; then
  python3 -m http.server 8080
elif command -v python >/dev/null 2>&1; then
  python -m http.server 8080
elif command -v npx >/dev/null 2>&1; then
  npx --yes serve -l 8080 .
else
  echo "Python or Node.js not found. Open index.html in your browser and select yas-marina-2026.glb."
fi
