$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$installer = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio\Installer'
$vs = & "$installer\vswhere.exe" -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw 'Install Visual Studio with Desktop development with C++.' }
$env:PATH = "$installer;$env:PATH"
& "$vs\Common7\Tools\Launch-VsDevShell.ps1" -Arch amd64 -HostArch amd64 -SkipAutomaticLocation | Out-Null
$work = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) "SmartUtilities-$([guid]::NewGuid())")
Push-Location $work
try {
    cl.exe /nologo /std:c++20 /EHsc /MT /O2 /W4 /WX /LD "$PSScriptRoot\peer.cpp" ws2_32.lib bcrypt.lib /Fe:Peer.dll /link /Brepro
    Copy-Item -LiteralPath Peer.dll -Destination "$PSScriptRoot\..\Scripts\SmartUtilities\Peer.dll" -Force
} finally {
    Pop-Location
}
