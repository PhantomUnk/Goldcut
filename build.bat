@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if not defined APP_NAME set "APP_NAME=Goldcut"

echo [0/6] Checking no running %APP_NAME%.exe ...
"%SystemRoot%\System32\tasklist.exe" /FI "IMAGENAME eq %APP_NAME%.exe" | "%SystemRoot%\System32\findstr.exe" /I /C:"%APP_NAME%.exe" >nul
if not errorlevel 1 (
  echo ERROR: %APP_NAME%.exe is currently running. Close it via tray Exit and run build.bat again.
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo [1/6] Creating .venv virtual environment ...
  where py >nul 2>nul
  if not errorlevel 1 (
    py -3.13 -m venv .venv
  ) else (
    python -m venv .venv
  )
  if errorlevel 1 (
    echo ERROR: Could not create .venv. Install 64-bit Python 3.13 and make sure python is on PATH.
    exit /b 1
  )
) else (
  echo [1/6] Using existing .venv ...
)

set "PY=.venv\Scripts\python.exe"
echo [2/6] Verifying build dependencies in .venv ...
"%PY%" -c "import PyInstaller, webview, pystray, PIL, faster_whisper, ctranslate2, numpy, av, onnxruntime, fastapi, uvicorn, tokenizers, huggingface_hub, clr" >nul 2>nul
if errorlevel 1 (
  echo Installing requirements-dev.txt into .venv - first run can take several minutes ...
  "%PY%" -m pip install --upgrade pip
  if errorlevel 1 exit /b 1
  "%PY%" -m pip install -r requirements-dev.txt
  if errorlevel 1 (
    echo ERROR: pip install failed. Check internet connection and requirements-dev.txt.
    exit /b 1
  )
)
"%PY%" -c "import PyInstaller, webview, pystray, PIL, faster_whisper, ctranslate2, numpy, av, onnxruntime, fastapi, uvicorn, tokenizers, huggingface_hub, clr"
if errorlevel 1 (
  echo ERROR: Required packages are still missing after install. Refusing to build an incomplete exe.
  exit /b 1
)

echo [3/6] Ensuring bundled FFmpeg 7.1.1 in tools\ffmpeg\bin ...
if not exist "tools\ffmpeg\bin\ffmpeg.exe" (
  "%PY%" scripts\get_ffmpeg.py
  if errorlevel 1 (
    echo ERROR: Could not install FFmpeg into tools\ffmpeg\bin.
    exit /b 1
  )
)
if not exist "tools\ffmpeg\bin\ffprobe.exe" (
  "%PY%" scripts\get_ffmpeg.py --force
  if errorlevel 1 exit /b 1
)

echo [4/6] Preserving user data from dist\%APP_NAME% ...
set "PRESERVE=%TEMP%\goldcut_preserve_%APP_NAME%"
if exist "%PRESERVE%" rmdir /s /q "%PRESERVE%"
mkdir "%PRESERVE%"
if exist "dist\%APP_NAME%\data" xcopy /e /i /q /y "dist\%APP_NAME%\data" "%PRESERVE%\data" >nul
if exist "dist\%APP_NAME%\output" xcopy /e /i /q /y "dist\%APP_NAME%\output" "%PRESERVE%\output" >nul
if exist "dist\%APP_NAME%\.env" copy /y "dist\%APP_NAME%\.env" "%PRESERVE%\.env" >nul

echo [5/6] Building %APP_NAME%.exe via PyInstaller ...
set "APP_NAME=%APP_NAME%"
"%PY%" -m PyInstaller app.spec --noconfirm --clean
if errorlevel 1 (
  echo ERROR: PyInstaller failed. Preserved user data is in %PRESERVE% - restore it manually to dist\%APP_NAME%.
  exit /b 1
)

if exist "%PRESERVE%\data" xcopy /e /i /q /y "%PRESERVE%\data" "dist\%APP_NAME%\data" >nul
if exist "%PRESERVE%\output" xcopy /e /i /q /y "%PRESERVE%\output" "dist\%APP_NAME%\output" >nul
if exist "%PRESERVE%\.env" copy /y "%PRESERVE%\.env" "dist\%APP_NAME%\.env" >nul
rmdir /s /q "%PRESERVE%"

echo [6/6] Verifying built exe - imports webview, faster_whisper, ffmpeg, static files ...
"dist\%APP_NAME%\%APP_NAME%.exe" --verify-build --verify-out "%CD%\build\verify_%APP_NAME%.json"
if errorlevel 1 (
  echo ERROR: Built exe failed --verify-build. Report follows.
  if exist "build\verify_%APP_NAME%.json" type "build\verify_%APP_NAME%.json"
  exit /b 1
)
type "build\verify_%APP_NAME%.json"
echo.
echo Build verified successfully: dist\%APP_NAME%\%APP_NAME%.exe
