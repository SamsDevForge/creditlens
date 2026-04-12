@echo off
echo.
echo ============================================
echo   CreditLens - Starting Backend Server
echo ============================================
echo.

cd /d "%~dp0backend"

echo [1/2] Installing dependencies...
pip install -r requirements.txt --quiet

echo.
echo [2/2] Starting FastAPI server on http://localhost:8000
echo.
echo  Open frontend\index.html in your browser to use the app.
echo  Press Ctrl+C to stop the server.
echo.
uvicorn main:app --reload --port 8000
