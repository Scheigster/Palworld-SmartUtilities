[CmdletBinding(DefaultParameterSetName='Build')]
param(
    [Parameter(Mandatory)] [string]$MinHook,
    [Parameter(Mandatory, ParameterSetName='Build')] [string]$GameExecutable,
    [Parameter(Mandatory, ParameterSetName='Build')] [string]$Output,
    [Parameter(Mandatory, ParameterSetName='Test')] [switch]$TestOnly,
    [ValidateSet('chest_trace', 'pouch_guard', 'pouch_owner', 'pouch_weight', 'pouch_capture', 'pouch_cycle', 'pouch_workshop', 'pouch_ingredient', 'pouch_gain', 'pouch_retire')]
    [string]$Probe = 'chest_trace',
    [ValidatePattern('^[0-9a-fA-F]{32}$')] [string]$TestWorld
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
if ($PSCmdlet.ParameterSetName -eq 'Test') {
    if (!$TestOnly -or $TestWorld) { throw 'Offline tests do not accept a world.' }
    $TestWorld = '0' * 32
} elseif ($Probe -ne 'chest_trace' -and (!$TestWorld -or $TestWorld -eq ('0' * 32))) {
    throw 'Provide the exact GUID of the isolated solo test world.'
}
$MinHook = (Resolve-Path -LiteralPath $MinHook).Path
if (!$TestOnly) {
    $GameExecutable = (Resolve-Path -LiteralPath $GameExecutable).Path
    $Output = [IO.Path]::GetFullPath($Output, $PWD.Path)
}
$commit = 'c3fcafdc10146beb5919319d0683e44e3c30d537'
$safeDirectory = 'safe.directory=' + $MinHook.Replace('\', '/')
if ((git -c $safeDirectory -C $MinHook rev-parse HEAD) -ne $commit -or
    (git -c $safeDirectory -C $MinHook status --porcelain)) {
    throw 'Expected an unmodified MinHook v1.3.4 checkout.'
}

$installer = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio\Installer'
$vs = & "$installer\vswhere.exe" -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw 'Install Visual Studio with Desktop development with C++.' }
if ($env:VSCMD_ARG_TGT_ARCH -ne 'x64' -or !(Get-Command cl.exe -ErrorAction SilentlyContinue)) {
    $env:PATH = "$installer;$env:PATH"
    & "$vs\Common7\Tools\Launch-VsDevShell.ps1" -Arch amd64 -HostArch amd64 -SkipAutomaticLocation | Out-Null
}
$work = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) "SmartUtility-ChestTrace-$([guid]::NewGuid())")
$root = Split-Path $PSScriptRoot

Push-Location $work
try {
    $cpp = '/nologo', '/std:c++20', '/EHsc', '/MT', '/O2', '/W4', '/WX', "/I$PSScriptRoot", "/I$root\native", "/I$MinHook\include"
    if ($TestWorld) { $cpp += "/DSU_TEST_WORLD=$($TestWorld.ToUpperInvariant())" }
    cl.exe /nologo /MT /O2 /c "$MinHook\src\buffer.c" "$MinHook\src\hook.c" "$MinHook\src\trampoline.c" "$MinHook\src\hde\hde64.c"
    $deps = 'buffer.obj', 'hook.obj', 'trampoline.obj', 'hde64.obj', 'bcrypt.lib'
    cl.exe @cpp "$root\tests\native\$Probe.cpp" @deps /Fe:probe-test.exe
    if ($TestOnly) {
        & .\probe-test.exe
        return
    }
    & .\probe-test.exe $GameExecutable
    cl.exe @cpp /LD "$PSScriptRoot\$Probe.cpp" @deps /Fe:trace.dll /link /Brepro
    Copy-Item -LiteralPath .\trace.dll -Destination $Output -Force
} finally {
    Pop-Location
}
