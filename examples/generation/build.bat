@echo off
setlocal EnableDelayedExpansion

for %%I in ("%~dp0..\..") do set "PROJECT_ROOT=%%~fI"
if defined RPC_PROJECT_ROOT for %%I in ("%RPC_PROJECT_ROOT%") do set "PROJECT_ROOT=%%~fI"
for %%I in ("%~dp0.") do set "BAT_DIR=%%~fI\"
set "TOOLCHAIN_ROOT=%PROJECT_ROOT%\toolchain"
set "CONFIG_FILE=%BAT_DIR%build.json"
set "BACKUP_DIR=%BAT_DIR%bak"
set "OUTPUT_ROOT="
set "OUTPUT_DIR="
set "ZIG_EXE="
set "ZIG_DIR="
set "SOURCE_FILE="
set "MODULE_NAME="
set "MODULE_ROOT="
set "BUILD_MODE="
set "DO_COMPILE=0"
set "DO_PACK=0"
set "PUSHED="
set "BUILD_EXIT_CODE="
set "BUILD_LOG_FILE="
set "OLD_CODEPAGE="
set /a SOURCE_COUNT=0

if defined RPC_BUILD_LOGGED goto logged_child

if not exist "%PROJECT_ROOT%\src\csharp\ModulePlatform.csproj" (
    echo [RPC-BUILD-ENV] Cannot locate the project root. Set RPC_PROJECT_ROOT or run setup.ps1.
    set "BUILD_EXIT_CODE=1"
    goto failed
)
if not exist "!CONFIG_FILE!" (
    echo [RPC-BUILD-CONFIG] build.json is required next to build.bat.
    set "BUILD_EXIT_CODE=1"
    goto failed
)

for /f "tokens=2 delims=:" %%A in ('chcp') do set "OLD_CODEPAGE=%%A"
chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"
for /f "usebackq delims=" %%A in (`uv run --quiet --project "%PROJECT_ROOT%" python -c "import json,sys,pathlib; p=pathlib.Path(sys.argv[1]); d=json.loads(p.read_text(encoding='utf-8-sig')); root=d.get('outputRoot'); assert isinstance(root,str) and root.strip(), '[RPC-BUILD-CONFIG] outputRoot is required'; assert pathlib.PurePath(root).is_absolute(), '[RPC-BUILD-CONFIG] outputRoot must be an absolute path: '+root; print(root.rstrip('/\\'))" "%CONFIG_FILE%"`) do set "OUTPUT_ROOT=%%A"
if defined OLD_CODEPAGE chcp %OLD_CODEPAGE% >nul
set "PYTHONIOENCODING="
if errorlevel 1 (
    echo [RPC-BUILD-CONFIG] Failed to read outputRoot from build.json. Check that uv is installed; run setup.ps1.
    set "BUILD_EXIT_CODE=1"
    goto failed
)
if not defined OUTPUT_ROOT (
    echo [RPC-BUILD-CONFIG] outputRoot was not resolved.
    set "BUILD_EXIT_CODE=1"
    goto failed
)

set "OUTPUT_DIR=%OUTPUT_ROOT%"

echo Python files in %BAT_DIR%:
for %%F in ("%BAT_DIR%*.py") do if exist "%%~fF" call :list_source "%%~fF"
if "%SOURCE_COUNT%"=="0" (
    echo No Python source files were found beside this batch file.
    set "BUILD_EXIT_CODE=1"
    goto failed
)

echo.
set /p "SOURCE_CHOICE=Select a Python file by number: "
if defined SOURCE_CHOICE for /f "tokens=1" %%A in ("%SOURCE_CHOICE%") do set "SOURCE_CHOICE=%%A"
set /a SELECTED_SOURCE=0
for %%F in ("%BAT_DIR%*.py") do if exist "%%~fF" call :select_source "%%~fF"
if not defined SOURCE_FILE (
    echo Invalid Python file selection.
    set "BUILD_EXIT_CODE=1"
    goto failed
)
for %%I in ("%SOURCE_FILE%") do set "MODULE_NAME=%%~nI"
set "MODULE_ROOT=%BAT_DIR%%MODULE_NAME%"

echo.
echo Select build mode:
echo   1 / refresh - regenerate sources, update Python files in %OUTPUT_DIR%, remove packaged exe
echo   2 / compile - refresh + rebuild the C# DLL
echo   3 / pack    - compile + package the Python backend with Nuitka/Zig
set /p "MODE_CHOICE=Select mode (1/2/3 or refresh/compile/pack): "
if defined MODE_CHOICE for /f "tokens=1" %%A in ("%MODE_CHOICE%") do set "MODE_CHOICE=%%A"
if /I "%MODE_CHOICE%"=="1" set "BUILD_MODE=refresh"
if /I "%MODE_CHOICE%"=="refresh" set "BUILD_MODE=refresh"
if /I "%MODE_CHOICE%"=="2" set "BUILD_MODE=compile"
if /I "%MODE_CHOICE%"=="compile" set "BUILD_MODE=compile"
if /I "%MODE_CHOICE%"=="3" set "BUILD_MODE=pack"
if /I "%MODE_CHOICE%"=="pack" set "BUILD_MODE=pack"
if not defined BUILD_MODE (
    echo Invalid build mode selection.
    set "BUILD_EXIT_CODE=1"
    goto failed
)
if /I "%BUILD_MODE%"=="compile" set "DO_COMPILE=1"
if /I "%BUILD_MODE%"=="pack" (
    set "DO_COMPILE=1"
    set "DO_PACK=1"
)

for /f "usebackq delims=" %%A in (`powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd"`) do set "LOG_DATE=%%A"
for /f "usebackq delims=" %%A in (`powershell -NoProfile -Command "Get-Date -Format HH_mm_ss"`) do set "LOG_TIME=%%A"
if not defined LOG_DATE (
    echo [RPC-BUILD-LOG] Unable to determine the log date.
    set "BUILD_EXIT_CODE=1"
    goto failed
)
if not defined LOG_TIME (
    echo [RPC-BUILD-LOG] Unable to determine the log time.
    set "BUILD_EXIT_CODE=1"
    goto failed
)
set "LOG_ROOT=%PROJECT_ROOT%\logs\build"
set "LOG_DIR=%LOG_ROOT%\%LOG_DATE%"
if not exist "!LOG_DIR!" mkdir "!LOG_DIR!"
if errorlevel 1 (
    echo [RPC-BUILD-LOG] Failed to create log directory: !LOG_DIR!
    set "BUILD_EXIT_CODE=1"
    goto failed
)
set "BUILD_LOG_FILE=%LOG_DIR%\build_%MODULE_NAME%_%LOG_TIME%.log"
set /a LOG_INDEX=1
:choose_build_log
if exist "!BUILD_LOG_FILE!" (
    set "BUILD_LOG_FILE=%LOG_DIR%\build_%MODULE_NAME%_%LOG_TIME%_!LOG_INDEX!.log"
    set /a LOG_INDEX+=1
    goto choose_build_log
)

set "RPC_BUILD_LOGGED=1"
set "RPC_BUILD_SOURCE_FILE=%SOURCE_FILE%"
set "RPC_BUILD_MODULE_NAME=%MODULE_NAME%"
set "RPC_BUILD_MODE_NAME=%BUILD_MODE%"
set "RPC_BUILD_OUTPUT_ROOT=%OUTPUT_ROOT%"
set "RPC_BUILD_OUTPUT_DIR=%OUTPUT_DIR%"
set "RPC_BUILD_LOG_FILE=%BUILD_LOG_FILE%"
set "RPC_BUILD_DO_COMPILE=%DO_COMPILE%"
set "RPC_BUILD_DO_PACK=%DO_PACK%"

uv run --quiet --project "%PROJECT_ROOT%" python -m python_csharp_rpc_bridge.build_tools.tee_log --log-file "%BUILD_LOG_FILE%" --project-root "%PROJECT_ROOT%" --config-file "%CONFIG_FILE%" --output-dir "%OUTPUT_DIR%" --source-file "%SOURCE_FILE%" --module-name "%MODULE_NAME%" --build-mode "%BUILD_MODE%" -- "%BAT_DIR%build.bat"
set "BUILD_EXIT_CODE=%ERRORLEVEL%"
set "RPC_BUILD_LOGGED="
if not "%BUILD_EXIT_CODE%"=="0" goto failed
echo.
echo Build log: %BUILD_LOG_FILE%
pause
exit /b 0

:logged_child
set "SOURCE_FILE=%RPC_BUILD_SOURCE_FILE%"
set "MODULE_NAME=%RPC_BUILD_MODULE_NAME%"
set "BUILD_MODE=%RPC_BUILD_MODE_NAME%"
set "OUTPUT_ROOT=%RPC_BUILD_OUTPUT_ROOT%"
set "OUTPUT_DIR=%RPC_BUILD_OUTPUT_DIR%"
set "BUILD_LOG_FILE=%RPC_BUILD_LOG_FILE%"
set "DO_COMPILE=%RPC_BUILD_DO_COMPILE%"
set "DO_PACK=%RPC_BUILD_DO_PACK%"
set "MODULE_ROOT=%BAT_DIR%%MODULE_NAME%"
set "OLD_CODEPAGE="
for /f "tokens=2 delims=:" %%A in ('chcp') do set "OLD_CODEPAGE=%%A"
chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"

if not exist "!MODULE_ROOT!" mkdir "!MODULE_ROOT!"
if errorlevel 1 goto failed
if not exist "!OUTPUT_DIR!" mkdir "!OUTPUT_DIR!"
if errorlevel 1 goto failed

if "%DO_COMPILE%"=="1" (
    call :backup_source
    if errorlevel 1 goto failed
)

pushd "%PROJECT_ROOT%"
if errorlevel 1 goto failed
set "PUSHED=1"

set "SOURCE_DATE_EPOCH=0"

rem Remove any executable packaged by a previous run from the output directory.
echo [%BUILD_MODE%] Removing stale packaged executable...
if exist "!OUTPUT_DIR!\!MODULE_NAME!_rpc.exe" del /Q "!OUTPUT_DIR!\!MODULE_NAME!_rpc.exe"

rem Wipe the entire generated tree so stale dependencies and facades cannot survive.
if exist "!MODULE_ROOT!\generated" (
    echo [%BUILD_MODE%] Cleaning generated directory...
    rmdir /S /Q "!MODULE_ROOT!\generated"
    if errorlevel 1 goto failed
)

rem Every mode refreshes the generated sources first.
echo.
echo [%BUILD_MODE%] Refreshing generated sources for %MODULE_NAME%...
if "%DO_PACK%"=="1" (
    call :configure_zig
    if errorlevel 1 goto failed
    uv run --with nuitka python -m python_csharp_rpc_bridge.build_tools.build --source-file "!SOURCE_FILE!" --output-root "!MODULE_ROOT!" --nuitka --nuitka-zig
) else (
    uv run python -m python_csharp_rpc_bridge.build_tools.build --source-file "!SOURCE_FILE!" --output-root "!MODULE_ROOT!"
)
if errorlevel 1 goto failed

rem Copy the freshly generated Python sources into the output folder.
echo [%BUILD_MODE%] Updating Python source files in %OUTPUT_DIR%...
xcopy /Y /I /S "!MODULE_ROOT!\generated\python\*.py" "!OUTPUT_DIR!\" >nul
if errorlevel 1 goto failed

if "%DO_COMPILE%"=="1" (
    echo [!BUILD_MODE!] Building .NET Framework 4.8 DLL: !MODULE_NAME!.dll
    dotnet build src\csharp\ModulePlatform.csproj -c Release -o "!OUTPUT_DIR!" -p:PyfModuleName="!MODULE_NAME!" -p:PyfGeneratedDir="!MODULE_ROOT!\generated\csharp" -p:PyfBackendDir="!OUTPUT_DIR!"
    if errorlevel 1 goto failed
)

if "%DO_PACK%"=="1" (
    echo [!BUILD_MODE!] Copying Zig/Nuitka packaged executable to !OUTPUT_DIR!...
    copy /Y "!MODULE_ROOT!\generated\python\!MODULE_NAME!_rpc.exe" "!OUTPUT_DIR!\" >nul
    if errorlevel 1 goto failed
)

echo.
echo Build completed successfully (%BUILD_MODE%).
echo Generated sources: %MODULE_ROOT%\generated\
echo Build output:      %OUTPUT_DIR%
if "%DO_COMPILE%"=="1" echo Source backup:     !BACKUP_DIR!\
if defined PUSHED popd
if defined OLD_CODEPAGE chcp %OLD_CODEPAGE% >nul
exit /b 0

:list_source
set /a SOURCE_COUNT+=1
echo   %SOURCE_COUNT%. %~nx1
exit /b 0

:select_source
set /a SELECTED_SOURCE+=1
if "%SELECTED_SOURCE%"=="%SOURCE_CHOICE%" set "SOURCE_FILE=%~1"
exit /b 0

:backup_source
if not exist "%BACKUP_DIR%" mkdir "%BACKUP_DIR%"
if errorlevel 1 exit /b 1
for /f "tokens=1-3 delims=-/: " %%A in ('echo %DATE%') do set "BACKUP_DATE=%%A%%B%%C"
for /f "tokens=1-3 delims=:. " %%A in ('echo %TIME%') do set "BACKUP_TIME=%%A%%B%%C"
set "BACKUP_STAMP=%BACKUP_DATE%_%BACKUP_TIME%"
set "BACKUP_FILE=%BACKUP_DIR%\%MODULE_NAME%_%BACKUP_STAMP%.py"
copy /Y "!SOURCE_FILE!" "!BACKUP_FILE!" >nul
if errorlevel 1 (
    echo [RPC-BUILD-BACKUP] Failed to back up !SOURCE_FILE!.
    exit /b 1
)
echo [!BUILD_MODE!] Backed up source to !BACKUP_FILE!
exit /b 0

:configure_zig
set "ZIG_COUNT=0"
for /d %%D in ("%TOOLCHAIN_ROOT%\zig-*") do if exist "%%~fD\zig.exe" call :record_zig "%%~fD\zig.exe"
if "%ZIG_COUNT%"=="0" (
    echo No Zig compiler was found under !TOOLCHAIN_ROOT!\zig-*.
    echo Expected a path such as toolchain\zig-x86_64-windows-version\zig.exe.
    exit /b 1
)
if not "%ZIG_COUNT%"=="1" (
    echo Found %ZIG_COUNT% Zig compilers. Keep only one version under !TOOLCHAIN_ROOT!.
    exit /b 1
)
for %%I in ("%ZIG_EXE%") do set "ZIG_DIR=%%~dpI"
set "PATH=%ZIG_DIR%;%PATH%"
where zig.exe >nul 2>nul
if errorlevel 1 (
    echo Zig was not available on PATH after configuration.
    exit /b 1
)
exit /b 0

:record_zig
set /a ZIG_COUNT+=1
set "ZIG_EXE=%~1"
exit /b 0

:failed
if not defined BUILD_EXIT_CODE set "BUILD_EXIT_CODE=%errorlevel%"
if "%BUILD_EXIT_CODE%"=="0" set "BUILD_EXIT_CODE=1"
echo.
echo Build failed. Review the error messages above.
if defined PUSHED popd
if defined RPC_BUILD_LOGGED if defined OLD_CODEPAGE chcp %OLD_CODEPAGE% >nul
if not defined RPC_BUILD_LOGGED pause
exit /b %BUILD_EXIT_CODE%

