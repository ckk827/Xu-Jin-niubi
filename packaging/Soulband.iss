#define MyAppName "宿伴 Soulband"
#define MyAppVersion "0.8.2"
#define MyAppPublisher "宿伴 Soulband"
#define MyAppURL "https://github.com/ckk827/Xu-Jin-niubi"
#define MyAppExeName "Soulband.exe"

[Setup]
AppId={{9C2E6F41-5D3B-4B8E-A71F-82B4160F3D22}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
DefaultDirName={autopf}\Soulband
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\output
OutputBaseFilename=Soulband-Setup-v{#MyAppVersion}
SetupIconFile=..\soulband-demo\static\milk\brand.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
WizardStyle=modern
WizardImageFile=assets\wizard_sidebar.bmp
WizardSmallImageFile=assets\wizard_small.bmp
WizardImageStretch=no
InfoBeforeFile=使用说明.txt
Compression=lzma2/fast
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Default.isl,ChineseSimplified.isl"

[Messages]
WelcomeLabel1=欢迎使用 [name] 安装向导
WelcomeLabel2=即将把 [name/ver] 安装到您的电脑上。%n%n宿伴是一款为大学寝室打造的 AI 伴侣与桌面宠物，支持奶家伙伴养成、寝室公约定时广播、共同生活记账以及云端/局域网多端互通。%n%n建议先关闭正在运行的宿伴程序再继续安装。

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式（推荐）"; GroupDescription: "快捷方式与启动项:"
Name: "devshortcut"; Description: "同时创建「开发者版」快捷方式（含体验演示面板）"; GroupDescription: "快捷方式与启动项:"; Flags: unchecked
Name: "autostart"; Description: "开机自动启动 {#MyAppName}"; GroupDescription: "快捷方式与启动项:"; Flags: unchecked

[Files]
Source: "..\output\_staging\Soulband\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "assets\installed.marker"; DestDir: "{app}"; DestName: ".installed"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Comment: "启动 宿伴 Soulband（用户版）"
Name: "{group}\{#MyAppName} · 开发者版"; Filename: "{app}\{#MyAppExeName}"; Parameters: "--developer"; IconFilename: "{app}\{#MyAppExeName}"; Comment: "启动 宿伴 Soulband（开发者体验版）"
Name: "{group}\使用说明"; Filename: "{app}\使用说明.txt"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; Comment: "启动 宿伴 Soulband"
Name: "{autodesktop}\{#MyAppName} · 开发者版"; Filename: "{app}\{#MyAppExeName}"; Parameters: "--developer"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: devshortcut; Comment: "启动 宿伴 Soulband（开发者版）"

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "SoulbandDesktop"; ValueData: """{app}\{#MyAppExeName}"""; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "立即启动 {#MyAppName}"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: string;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{localappdata}\Soulband');
    if DirExists(DataDir) and (not UninstallSilent) then
    begin
      if MsgBox('是否同时删除本机保存的宿伴寝室数据与宠物存档？' + #13#10 + #13#10 +
                '目录：' + DataDir + #13#10 +
                '选择「否」将保留存档，方便下次重新安装后继续使用。',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        DelTree(DataDir, True, True, True);
      end;
    end;
  end;
end;
