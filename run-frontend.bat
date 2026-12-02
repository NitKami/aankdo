@echo off
REM Starts the Aankdo web app on http://localhost:5173 (needs Node.js 20+)
cd /d "%~dp0frontend"
if not exist node_modules call npm install
npm run dev
