#define MyAppName "Goldcut"
#define MyAppVersion "1.0.0"
#define MyAppExeName "Goldcut.exe"

[Setup]
AppId={{C4D81E2F-7A53-4B6E-9F10-3E8A2B5C6D74}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher=Goldcut
DefaultDirName={localappdata}\Programs\Goldcut
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
MinVersion=10.0.17763
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupIconFile=..\app\static\icon.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
DiskSpanning=no
OutputDir=..\release
OutputBaseFilename=GoldcutSetup

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Messages]
english.WelcomeLabel2=Goldcut {#MyAppVersion} will be installed into your user profile (no administrator rights needed) together with all Python libraries, CUDA support and FFmpeg. WebView2 Runtime will be installed automatically if missing. Only the Whisper speech model (~1.6 GB) downloads once automatically on the first transcription.
russian.WelcomeLabel2=Goldcut {#MyAppVersion} будет установлен в профиль пользователя (без прав администратора) вместе со всеми библиотеками Python, поддержкой CUDA и FFmpeg. WebView2 Runtime установится автоматически при отсутствии. Только модель речи Whisper (~1.6 ГБ) скачивается один раз сама при первой расшифровке.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\Goldcut\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: ".env,.env.*,data,output,data\*,output\*"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
function IsWebView2Installed: Boolean;
var
  pv: String;
begin
  Result := False;
  if RegQueryStringValue(HKLM32, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', pv) and (pv <> '') and (pv <> '0.0.0.0') then
    Result := True
  else if RegQueryStringValue(HKLM64, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', pv) and (pv <> '') and (pv <> '0.0.0.0') then
    Result := True
  else if RegQueryStringValue(HKCU, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', pv) and (pv <> '') and (pv <> '0.0.0.0') then
    Result := True;
end;

function TryInstallWebView2: Boolean;
var
  Bootstrapper: String;
  RC: Integer;
begin
  Result := True;
  try
    DownloadTemporaryFile('https://go.microsoft.com/fwlink/p/?LinkId=2124703', 'MicrosoftEdgeWebview2Setup.exe', '', nil);
    Bootstrapper := ExpandConstant('{tmp}\MicrosoftEdgeWebview2Setup.exe');
    if not FileExists(Bootstrapper) then
      RaiseException('WebView2 bootstrapper download failed');
    if not Exec(Bootstrapper, '/silent /install', '', SW_SHOWNORMAL, ewWaitUntilTerminated, RC) then
      RaiseException('WebView2 installer failed to start');
    if not IsWebView2Installed then
      Result := False;
  except
    Result := False;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    if not IsWebView2Installed then
      TryInstallWebView2();
    if not IsWebView2Installed then
      MsgBox('WebView2 Runtime could not be installed automatically (maybe offline). Please install Microsoft Edge WebView2 Runtime and then run Goldcut.' + #13#10 +
             'WebView2 Runtime не удалось установить автоматически. Установите Microsoft Edge WebView2 Runtime вручную, затем запустите Goldcut.' + #13#10 +
             'https://go.microsoft.com/fwlink/p/?LinkId=2124703', mbInformation, MB_OK);
  end;
end;
