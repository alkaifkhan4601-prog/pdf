; Inno Setup script for PDF Viewer
; Pehle build_windows.bat chalayein, phir ise Inno Setup mein compile karein.

[Setup]
AppName=PDF Viewer
AppVersion=1.0
AppPublisher=PDF Viewer
DefaultDirName={autopf}\PDF Viewer
DefaultGroupName=PDF Viewer
OutputDir=Output
OutputBaseFilename=PDFViewer_Setup
Compression=lzma
SolidCompression=yes
UninstallDisplayIcon={app}\PDFViewer.exe
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Desktop shortcut banayein"; GroupDescription: "Shortcuts:"
Name: "pdfassoc"; Description: "PDF Viewer ko Open With list mein add karein"; GroupDescription: "File association:"; Flags: unchecked

[Files]
Source: "dist\PDFViewer\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\PDF Viewer"; Filename: "{app}\PDFViewer.exe"
Name: "{group}\Uninstall PDF Viewer"; Filename: "{uninstallexe}"
Name: "{autodesktop}\PDF Viewer"; Filename: "{app}\PDFViewer.exe"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\Applications\PDFViewer.exe\shell\open\command"; ValueType: string; ValueData: """{app}\PDFViewer.exe"" ""%1"""; Tasks: pdfassoc
Root: HKA; Subkey: "Software\Classes\.pdf\OpenWithList\PDFViewer.exe"; ValueType: none; Tasks: pdfassoc

[Run]
Filename: "{app}\PDFViewer.exe"; Description: "PDF Viewer abhi kholein"; Flags: nowait postinstall skipifsilent
