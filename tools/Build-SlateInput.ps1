[CmdletBinding()]
param(
    [Parameter(Mandatory)] [ValidatePattern('\A[0-9A-Fa-f]{32}\z')] [string]$TestWorld,
    [Parameter(Mandatory)] [string]$Output
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
if ($TestWorld -eq ('0' * 32)) { throw 'Expected a reserved solo copy.' }
$lib = if ($env:SLIB_ROOT) { $env:SLIB_ROOT } else { Join-Path $PSScriptRoot '../../Palworld-SLib' }
$headers = (Resolve-Path -LiteralPath (Join-Path $lib 'native')).Path
$dest = [IO.Path]::GetFullPath($Output, $PWD.Path)
if ([IO.Path]::GetExtension($dest) -ne '.dll' -or (Test-Path -LiteralPath $dest)) { throw 'Expected a new DLL path.' }
$installer = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio/Installer'
$vs = & "$installer/vswhere.exe" -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw 'Install Visual Studio with Desktop development with C++.' }
$env:PATH = "$installer;$env:PATH"
& "$vs/Common7/Tools/Launch-VsDevShell.ps1" -Arch amd64 -HostArch amd64 -SkipAutomaticLocation | Out-Null
$build = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) "SU-Slate-$([guid]::NewGuid())")
Push-Location $build
try {
    '#define TEST_WORLD L"' + $TestWorld.ToUpperInvariant() + '"' | Set-Content world.h -Encoding ascii
    cl.exe /nologo /std:c++20 /EHsc /MT /O2 /W4 /WX /wd4191 "/FI$build/world.h" "/I$headers" /LD "$PSScriptRoot/slate_input.cpp" user32.lib bcrypt.lib /Fe:slate.dll /link /Brepro
    [IO.File]::Copy("$build/slate.dll", $dest)
} finally {
    Pop-Location
}
