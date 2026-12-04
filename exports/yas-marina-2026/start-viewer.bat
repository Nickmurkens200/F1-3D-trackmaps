@echo off
cd /d "%~dp0"
echo Starting local viewer for Yas Marina 2026...
start "" http://localhost:8080/
where py >nul 2>nul && (py -m http.server 8080 & goto :eof)
where python >nul 2>nul && (python -m http.server 8080 & goto :eof)
where npx >nul 2>nul && (npx --yes serve -l 8080 . & goto :eof)
echo Please install Python or Node.js, or open index.html and select yas-marina-2026.glb.
pause
