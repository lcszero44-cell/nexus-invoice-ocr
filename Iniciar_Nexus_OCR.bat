@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
title Nexus Invoice OCR — Processamento e Auditoria Inteligente de Faturas

echo ============================================================================
echo   NEXUS INVOICE OCR — Inicializacao Local em 1 Clique
echo   Backend FastAPI + OCR Multimodal (Gemini / Ollama / Tesseract) + Auditoria
echo ============================================================================
echo.

cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERRO] Python 3 nao encontrado no PATH.
    echo Instale o Python 3.11+ em https://www.python.org/downloads/ marcando "Add to PATH".
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Criando ambiente virtual Python (.venv)...
    python -m venv .venv
    if !errorlevel! neq 0 (
        echo [ERRO] Falha ao criar ambiente virtual.
        pause
        exit /b 1
    )
) else (
    echo [1/4] Ambiente virtual .venv ja existe.
)

echo [2/4] Instalando dependencias (requirements.txt)...
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
".venv\Scripts\pip.exe" install -r requirements.txt --quiet
if %errorlevel% neq 0 (
    echo [AVISO] Alguma dependencia opcional pode ter falhado. Instalando nucleo principal...
    ".venv\Scripts\pip.exe" install fastapi uvicorn[standard] pydantic python-multipart python-dotenv httpx pypdf pillow google-genai openpyxl --quiet
)

if not exist ".env" (
    if exist ".env.example" (
        echo [3/4] Criando arquivo .env a partir de .env.example...
        copy ".env.example" ".env" >nul
    )
) else (
    echo [3/4] Arquivo .env detectado.
)

echo [4/4] Iniciando servidor Nexus Invoice OCR em http://127.0.0.1:8000 ...
echo       (Pressione CTRL+C nesta janela para encerrar o servidor)
echo.

start "" cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:8000"
".venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

pause
