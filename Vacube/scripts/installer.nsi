Unicode True
!include "LogicLib.nsh"
!include "StrFunc.nsh"
${StrStr}
${UnStrStr}
Name "Vacube"
!ifndef VERSION
    !error "Specify the Vacube version using /DVERSION=x.y.z"
!endif

OutFile "..\dist\Vacube-Setup-${VERSION}.exe"
InstallDir "$LOCALAPPDATA\Programs\Vacube"
RequestExecutionLevel user
Icon "..\assets\vacube.ico"
Function .onInit
    Call CheckVacubeRunning
FunctionEnd

Function CheckVacubeRunning
    nsExec::ExecToStack 'tasklist /FI "IMAGENAME eq Vacube.exe" /NH'
    Pop $0
    Pop $1

    ${If} $0 != 0
        MessageBox MB_OK|MB_ICONSTOP "Unable to verify whether Vacube is running."
        Abort
    ${EndIf}

    ${StrStr} $2 $1 "Vacube.exe"
    ${If} $2 != ""
        MessageBox MB_OK|MB_ICONSTOP "Vacube is running. Close it safely before installing."
        Abort
    ${EndIf}
FunctionEnd
Page directory
Page instfiles

Section "Install"
    Call CheckVacubeRunning
    SetShellVarContext current
    SetOutPath "$INSTDIR"

    File "..\dist\Vacube.exe"

    CreateDirectory "$SMPROGRAMS\Vacube"
    CreateShortcut "$SMPROGRAMS\Vacube\Vacube.lnk" "$INSTDIR\Vacube.exe"
    CreateShortcut "$DESKTOP\Vacube.lnk" "$INSTDIR\Vacube.exe"

    WriteUninstaller "$INSTDIR\Uninstall.exe"
SectionEnd

Function un.CheckVacubeRunning
    nsExec::ExecToStack 'tasklist /FI "IMAGENAME eq Vacube.exe" /NH'
    Pop $0
    Pop $1

    ${If} $0 != 0
        MessageBox MB_OK|MB_ICONSTOP "Unable to verify whether Vacube is running."
        Abort
    ${EndIf}

    ${UnStrStr} $2 $1 "Vacube.exe"
    ${If} $2 != ""
        MessageBox MB_OK|MB_ICONSTOP "Vacube is running. Close it safely before installing."
        Abort
    ${EndIf}
FunctionEnd

Section "Uninstall"
    Call un.CheckVacubeRunning
    SetShellVarContext current

    Delete "$DESKTOP\Vacube.lnk"
    Delete "$SMPROGRAMS\Vacube\Vacube.lnk"
    RMDir "$SMPROGRAMS\Vacube"

    Delete "$INSTDIR\Vacube.exe"
    Delete "$INSTDIR\Uninstall.exe"
    RMDir "$INSTDIR"
SectionEnd