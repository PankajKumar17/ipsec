; Windows IPsec Agent Installer Script
; Using Inno Setup

#define MyAppName "Unified IPsec Agent"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Unified IPsec"
#define MyAppURL "https://github.com/unified-ipsec"
#define MyAppExeName "ipsec-agent.exe"

[Setup]
AppId={{8F4E7B3C-2A91-4D56-8B0E-1C5F9A2E3D7B}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\UnifiedIPsec
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
LicenseFile=..\..\..\..\LICENSE
OutputDir=output
OutputBaseFilename=UnifiedIPsecAgent-Setup-{#MyAppVersion}
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "installservice"; Description: "Install as Windows Service"; GroupDescription: "Service Options:"; Flags: checkedonce

[Files]
; Main executables
Source: "dist\ipsec-agent.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\ipsec-cli.exe"; DestDir: "{app}"; Flags: ignoreversion

; Python runtime (if bundled)
Source: "dist\python\*"; DestDir: "{app}\python"; Flags: ignoreversion recursesubdirs createallsubdirs

; Configuration
Source: "..\config\config.yaml"; DestDir: "{commonappdata}\UnifiedIPsec"; Flags: onlyifdoesntexist

; Certificates directory
Source: ""; DestDir: "{commonappdata}\UnifiedIPsec\certs"; Flags: ignoreversion createallsubdirs

; Templates
Source: "..\templates\*"; DestDir: "{app}\templates"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
Name: "{commonappdata}\UnifiedIPsec"
Name: "{commonappdata}\UnifiedIPsec\certs"
Name: "{commonappdata}\UnifiedIPsec\logs"
Name: "{commonappdata}\UnifiedIPsec\policies"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\IPsec CLI"; Filename: "{app}\ipsec-cli.exe"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
Root: HKLM; Subkey: "SOFTWARE\UnifiedIPsec"; ValueType: string; ValueName: "InstallPath"; ValueData: "{app}"
Root: HKLM; Subkey: "SOFTWARE\UnifiedIPsec"; ValueType: string; ValueName: "ConfigPath"; ValueData: "{commonappdata}\UnifiedIPsec\config.yaml"
Root: HKLM; Subkey: "SOFTWARE\UnifiedIPsec"; ValueType: string; ValueName: "Version"; ValueData: "{#MyAppVersion}"

[Run]
; Install and start service
Filename: "{app}\{#MyAppExeName}"; Parameters: "service install"; Tasks: installservice; StatusMsg: "Installing Windows Service..."; Flags: runhidden waituntilterminated
Filename: "{app}\{#MyAppExeName}"; Parameters: "service start"; Tasks: installservice; StatusMsg: "Starting Windows Service..."; Flags: runhidden waituntilterminated

; Open configuration on first run
Filename: "notepad.exe"; Parameters: "{commonappdata}\UnifiedIPsec\config.yaml"; Description: "Edit configuration"; Flags: nowait postinstall skipifsilent unchecked

[UninstallRun]
; Stop and remove service
Filename: "{app}\{#MyAppExeName}"; Parameters: "service stop"; Flags: runhidden waituntilterminated
Filename: "{app}\{#MyAppExeName}"; Parameters: "service remove"; Flags: runhidden waituntilterminated

[Code]
// Custom installation code

function InitializeSetup(): Boolean;
var
  ResultCode: Integer;
begin
  Result := True;
  
  // Check for .NET Framework (if needed)
  // Check for Visual C++ Redistributable
  // etc.
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    // Post-installation tasks
    // Create firewall rules
    // etc.
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  Result := '';
  
  // Stop existing service if running
  Exec('sc.exe', 'stop UnifiedIPsecAgent', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Sleep(2000);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    // Cleanup before uninstall
    // Remove firewall rules
    // etc.
  end;
end;
