[CmdletBinding()]
param(
    [string]$MinHook,
    [string]$GameExecutable,
    [string]$Output = (Join-Path $PSScriptRoot '..\Scripts\SmartUtilities\Combat.dll')
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$commit = 'c3fcafdc10146beb5919319d0683e44e3c30d537'
$work = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) "SmartUtilities-$([guid]::NewGuid())")
if (!$MinHook) {
    $MinHook = Join-Path $work 'minhook'
    git clone --quiet --depth 1 --branch v1.3.4 https://github.com/TsudaKageyu/minhook.git $MinHook
}
$MinHook = (Resolve-Path -LiteralPath $MinHook).Path
if ((git -C $MinHook rev-parse HEAD) -ne $commit -or (git -C $MinHook status --porcelain)) {
    throw 'Expected an unmodified MinHook v1.3.4 checkout.'
}
$installer = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio\Installer'
$vs = & "$installer\vswhere.exe" -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw 'Install Visual Studio with Desktop development with C++.' }
$env:PATH = "$installer;$env:PATH"
& "$vs\Common7\Tools\Launch-VsDevShell.ps1" -Arch amd64 -HostArch amd64 -SkipAutomaticLocation | Out-Null
$tests = Join-Path $PSScriptRoot '..\tests\native'
$Output = [IO.Path]::GetFullPath($Output, $PWD.Path)
if ($GameExecutable) { $GameExecutable = (Resolve-Path -LiteralPath $GameExecutable).Path }
$lib = if ($env:SLIB_ROOT) { $env:SLIB_ROOT } else { Join-Path $PSScriptRoot '..\..\Palworld-SLib' }
$headers = (Resolve-Path -LiteralPath (Join-Path $lib 'native')).Path
Push-Location $work
try {
    $cpp = '/nologo', '/std:c++20', '/EHsc', '/MT', '/O2', '/W4', '/WX', "/I$PSScriptRoot", "/I$headers", "/I$MinHook\include"
    cl.exe /nologo /MT /O2 /c "$MinHook\src\buffer.c" "$MinHook\src\hook.c" "$MinHook\src\trampoline.c" "$MinHook\src\hde\hde64.c"
    $deps = 'buffer.obj', 'hook.obj', 'trampoline.obj', 'hde64.obj', 'bcrypt.lib'
    cl.exe @cpp "$tests\combat.cpp" /Fe:policy.exe
    & .\policy.exe
    cl.exe @cpp "$tests\host.cpp" @deps /Fe:host.exe
    if ($GameExecutable) { & .\host.exe $GameExecutable } else { & .\host.exe }
    cl.exe @cpp /LD "$PSScriptRoot\bridge.cpp" @deps /Fe:Combat.dll /link /Brepro
    Copy-Item -LiteralPath .\Combat.dll -Destination $Output -Force
    Copy-Item -LiteralPath "$MinHook\LICENSE.txt" -Destination (Join-Path (Split-Path $Output) 'MinHook-LICENSE.txt') -Force
} finally {
    Pop-Location
}
