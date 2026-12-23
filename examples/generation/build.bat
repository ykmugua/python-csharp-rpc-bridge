@echo off
setlocal EnableExtensions

for %%I in ("%~dp0..\..") do set "PROJECT_ROOT=%%~fI"
if defined RPC_PROJECT_ROOT for %%I in ("%RPC_PROJECT_ROOT%") do set "PROJECT_ROOT=%%~fI"
for %%I in ("%~dp0.") do set "GENERATION_DIR=%%~fI"

set "UV_CMD=uv"
where uv >nul 2>nul
if errorlevel 1 (
    if exist "%USERPROFILE%\.local\bin\uv.exe" (
        set "UV_CMD=%USERPROFILE%\.local\bin\uv.exe"
    ) else (
        echo [RPC-BUILD-ENV] uv was not found. Run setup.ps1 first or install uv on PATH.
        pause
        exit /b 9009
    )
)

set "OLD_CODEPAGE="
for /f "tokens=2 delims=:" %%A in ('chcp') do set "OLD_CODEPAGE=%%A"
chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"

set "BUILD_LOG_POINTER=%TEMP%\rpc_build_log_%RANDOM%_%RANDOM%.txt"
if exist "%BUILD_LOG_POINTER%" del /Q "%BUILD_LOG_POINTER%" >nul 2>nul

"%UV_CMD%" run --project "%PROJECT_ROOT%" python -m python_csharp_rpc_bridge.build.cli --project-root "%PROJECT_ROOT%" --generation-dir "%GENERATION_DIR%" --log-pointer "%BUILD_LOG_POINTER%"
set "BUILD_EXIT_CODE=%ERRORLEVEL%"

set "BUILD_LOG_FILE="
if exist "%BUILD_LOG_POINTER%" for /f "usebackq delims=" %%L in ("%BUILD_LOG_POINTER%") do set "BUILD_LOG_FILE=%%L"
if exist "%BUILD_LOG_POINTER%" del /Q "%BUILD_LOG_POINTER%" >nul 2>nul

if not defined RPC_BUILD_ECHO_LOG set "RPC_BUILD_ECHO_LOG=1"
call :echo_build_log

if defined OLD_CODEPAGE chcp %OLD_CODEPAGE% >nul
pause
exit /b %BUILD_EXIT_CODE%

:echo_build_log
if "%RPC_BUILD_ECHO_LOG%"=="0" if "%BUILD_EXIT_CODE%"=="0" exit /b 0
if not defined BUILD_LOG_FILE exit /b 0
if not exist "%BUILD_LOG_FILE%" exit /b 0
echo.
echo ===== Build log =====
type "%BUILD_LOG_FILE%"
echo ===== End build log =====
exit /b 0