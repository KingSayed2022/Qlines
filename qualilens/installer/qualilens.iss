[Setup]
AppId={{B1A21F78-4E10-4C1A-9D52-1A7B3D7C8210}
AppName=QualiLens
AppVersion=0.1.0
DefaultDirName=C:\drive\programs\QualiLens
DefaultGroupName=QualiLens
OutputBaseFilename=QualiLensSetup
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Dirs]
Name: "{localappdata}\QualiLens"

[Files]
Source: "..\dist\QualiLens.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\QualiLens Demo"; Filename: "{app}\QualiLens.exe"; WorkingDir: "{localappdata}\QualiLens"
Name: "{autodesktop}\QualiLens Demo"; Filename: "{app}\QualiLens.exe"; WorkingDir: "{localappdata}\QualiLens"

[Run]
Filename: "{app}\QualiLens.exe"; Description: "Run the QualiLens demo"; Flags: postinstall nowait skipifsilent