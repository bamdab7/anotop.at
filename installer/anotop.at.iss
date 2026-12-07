; Instalador de Anotop.at para Windows (Inno Setup 6, https://jrsoftware.org/isinfo.php).
;
; No lo compiles a mano: usa  .venv\Scripts\python.exe tools\build_installer.py
; (crea antes el .exe y le pasa la versión y las rutas). Resultado:
; dist\Anotop.at-Setup.exe.
;
; Qué hace:
; - Instala Anotop.at.exe solo para el usuario actual, en
;   %LOCALAPPDATA%\Programs\Anotop.at. No pide permisos de administrador.
; - Acceso en el menú Inicio y, si se elige, en el Escritorio.
; - Si se elige, registra la app para abrir los PDF con doble clic. Lo hace el propio
;   programa (Anotop.at.exe --registrar), con el mismo código que el botón
;   «Registrar en Windows», y el desinstalador lo deshace (--quitar-registro).
; - Aparece en Configuración > Aplicaciones instaladas, con su desinstalador.
;
; Dentro va el mismo Anotop.at.exe que se publica suelto: «Buscar actualizaciones»
; lo sustituye igual, sin volver a pasar por el instalador.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef ExeFile
  #define ExeFile "..\dist\Anotop.at.exe"
#endif
#ifndef IconFile
  #define IconFile "..\build\anotador.ico"
#endif
#ifndef OutputDir
  #define OutputDir "..\dist"
#endif

; NO cambies AppGuid: es lo que hace que una versión nueva sustituya a la anterior en vez
; de instalarse dos veces. Es el mismo que INSTALLER_APP_ID (core/windows_integration.py).
; La primera llave doble es como se escribe una llave en Inno Setup.
; «build_installer.py --prueba» cambia AppGuid, AppName y SetupName para crear un
; instalador de prueba que no toque la instalación real del equipo.
#ifndef AppGuid
  #define AppGuid "{{E5AD69A1-1234-4C82-BF91-80954F9BDB36}"
#endif
#ifndef AppName
  #define AppName "Anotop.at"
#endif
#ifndef SetupName
  #define SetupName "Anotop.at-Setup"
#endif
#define ExeName "Anotop.at.exe"
#define RepoUrl "https://github.com/bamdab7/anotop.at"

[Setup]
AppId={#AppGuid}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppName}
AppPublisherURL={#RepoUrl}
AppSupportURL={#RepoUrl}/issues
AppUpdatesURL={#RepoUrl}/releases
VersionInfoVersion={#AppVersion}
VersionInfoDescription=Instalador de {#AppName}

; Solo para este usuario: sin administrador; {autopf} es %LOCALAPPDATA%\Programs.
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
DisableReadyPage=yes

ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

OutputDir={#OutputDir}
OutputBaseFilename={#SetupName}
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\{#ExeName}
UninstallDisplayName={#AppName}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes

; Si la app está abierta, el instalador y el desinstalador piden cerrarla antes de
; seguir. La app crea esta marca al abrirse (APP_MUTEX en main.py). Sin ella, al
; desinstalar con la app abierta el programa se quedaba en la carpeta.
AppMutex=AnotadorPDF.App
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "pdf"; Description: "Abrir los archivos PDF con {#AppName} al hacer doble clic"
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#ExeFile}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; AppUserModelID: el mismo que usa la app (main.py), para que Windows agrupe la
; ventana con el acceso del menú Inicio en la barra de tareas.
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#ExeName}"; AppUserModelID: "AnotadorPDF.App"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#ExeName}"; AppUserModelID: "AnotadorPDF.App"; Tasks: desktopicon

[Run]
Filename: "{app}\{#ExeName}"; Parameters: "--registrar"; Tasks: pdf; Flags: runhidden waituntilterminated; StatusMsg: "Preparando el doble clic en los PDF..."
; Windows no deja que un programa se ponga solo como predeterminado: se abre la
; Configuración para que la persona lo elija (como hace el botón de la app).
Filename: "ms-settings:defaultapps?registeredAppUser={#AppName}"; Description: "Elegir {#AppName} como programa predeterminado para los PDF"; Tasks: pdf; Flags: postinstall shellexec skipifsilent nowait
Filename: "{app}\{#ExeName}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: postinstall skipifsilent nowait

[UninstallRun]
Filename: "{app}\{#ExeName}"; Parameters: "--quitar-registro"; Flags: runhidden waituntilterminated; RunOnceId: "QuitarRegistro"

[UninstallDelete]
; Restos de una actualización a medias (el actualizador aparta el .exe viejo como .old).
Type: files; Name: "{app}\{#ExeName}.old"
