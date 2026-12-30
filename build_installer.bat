@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "SKIP_BUILD=0"
if "%~1"=="--skip-build" set "SKIP_BUILD=1"

if "%SKIP_BUILD%"=="0" (
  call "%~dp0build.bat"
  if errorlevel 1 (
    echo ERROR: Application build failed. Installer was not created.
    exit /b 1
  )
)

if not exist "dist\Goldcut\Goldcut.exe" (
  echo ERROR: dist\Goldcut\Goldcut.exe not found. Run build.bat first.
  exit /b 1
)

set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
  echo Inno Setup 6 not found - trying to install it via winget ...
  where winget >nul 2>nul
  if errorlevel 1 (
    echo ERROR: winget not available. Install Inno Setup 6 manually from https://jrsoftware.org/isdl.php and run build_installer.bat again.
    exit /b 1
  )
  winget install --id JRSoftware.InnoSetup -e --silent --accept-package-agreements --accept-source-agreements --disable-interactivity
  set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
  if not exist "%ISCC%" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
  if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
)
if not exist "%ISCC%" (
  echo ERROR: ISCC.exe still not found. Install Inno Setup 6 from https://jrsoftware.org/isdl.php and re-run.
  exit /b 1
)

if not exist "release" mkdir "release"
set "TMPNAME=GoldcutSetup.build%RANDOM%"
set "TMPOUT=release\%TMPNAME%.exe"

echo Building installer release\GoldcutSetup.exe ...
"%ISCC%" /Qp /O"%CD%\release" /F%TMPNAME% "installer\Goldcut.iss"
if errorlevel 1 (
  if exist "%TMPOUT%" del /f /q "%TMPOUT%" >nul 2>nul
  echo ERROR: Inno Setup compilation failed.
  exit /b 1
)
if not exist "%TMPOUT%" (
  echo ERROR: Inno Setup output was not produced.
  exit /b 1
)

if exist "release\GoldcutSetup.exe" del /f /q "release\GoldcutSetup.exe" >nul 2>nul
if exist "release\GoldcutSetup.exe" (
  timeout /t 2 /nobreak >nul
  del /f /q "release\GoldcutSetup.exe" >nul 2>nul
)
if exist "release\GoldcutSetup.exe" (
  del /f /q "%TMPOUT%" >nul 2>nul
  echo ERROR: Cannot replace release\GoldcutSetup.exe. Close programs using it or exclude release\ from antivirus and re-run.
  exit /b 1
)
move /Y "%TMPOUT%" "release\GoldcutSetup.exe" >nul
if errorlevel 1 (
  echo ERROR: Cannot move installer to release\GoldcutSetup.exe.
  exit /b 1
)
echo.
echo Installer ready: release\GoldcutSetup.exe
