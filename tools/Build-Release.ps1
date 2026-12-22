[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)][ValidatePattern('^[0-9A-Za-z._-]+$')][string]$Version,
    [string]$OutDir = "dist",
    [switch]$IncludeSLib
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$outPath = [IO.Path]::GetFullPath($OutDir, $PWD.Path)
$slibRoot = if ($env:SLIB_ROOT) { $env:SLIB_ROOT } else { Join-Path $repoRoot "..\Palworld-SLib" }
$slibDeploy = Join-Path $slibRoot "Deploy-Mod.ps1"
if (-not (Test-Path -LiteralPath $slibDeploy -PathType Leaf)) {
    throw "Missing SLib deploy script: $slibDeploy"
}

if (-not $PSCmdlet.ShouldProcess($outPath, "Build release archives and checksums")) { return }

$staging = Join-Path ([IO.Path]::GetTempPath()) ("SmartUtilities-release-" + [guid]::NewGuid().ToString("N"))
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem

function New-CleanZip {
    [CmdletBinding(SupportsShouldProcess)]
    param(
        [string]$BaseDir,
        [string]$SourceDir,
        [string]$ZipPath
    )
    if (-not $PSCmdlet.ShouldProcess($ZipPath, "Create release archive")) { throw "Archive creation declined" }
    if (Test-Path -LiteralPath $ZipPath) { Remove-Item -LiteralPath $ZipPath -Force }
    $zip = [IO.Compression.ZipFile]::Open($ZipPath, [IO.Compression.ZipArchiveMode]::Create)
    try {
        $files = Get-ChildItem -LiteralPath $SourceDir -Recurse -File | Sort-Object FullName
        foreach ($file in $files) {
            $rel = [IO.Path]::GetRelativePath($BaseDir, $file.FullName).Replace('\', '/')
            [IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
                $zip, $file.FullName, $rel, [IO.Compression.CompressionLevel]::Optimal
            ) | Out-Null
        }
    } finally {
        $zip.Dispose()
    }
}

try {
    $ue4ssRoot = Join-Path $staging "Mods\NativeMods\UE4SS"
    New-Item -ItemType Directory -Force -Path (Join-Path $ue4ssRoot "Mods") | Out-Null

    & $slibDeploy -PalworldDir $staging

    & (Join-Path $repoRoot "Deploy-Mod.ps1") -PalworldDir $staging

    New-Item -ItemType Directory -Force -Path $outPath | Out-Null
    $mainZip = Join-Path $outPath "SmartUtilities-v$Version.zip"

    $mainDir = Join-Path $ue4ssRoot "Mods\SmartUtilities"
    Copy-Item -LiteralPath (Join-Path $repoRoot "LICENSE") -Destination $mainDir
    New-CleanZip -BaseDir $ue4ssRoot -SourceDir $mainDir -ZipPath $mainZip

    $archives = @($mainZip)
    if ($IncludeSLib) {
        $library = Join-Path $ue4ssRoot "Mods\SLib"
        Copy-Item -LiteralPath (Join-Path $slibRoot "LICENSE") -Destination $library
        $versionText = Get-Content -LiteralPath (Join-Path $library "Scripts\SLib\version.lua") -Raw
        if ($versionText -notmatch 'major\s*=\s*(\d+)\s*,\s*minor\s*=\s*(\d+)') {
            throw "Cannot determine the deployed SLib version."
        }
        $libZip = Join-Path $outPath "SLib-v$($Matches[1]).$($Matches[2]).zip"
        New-CleanZip -BaseDir $ue4ssRoot -SourceDir $library -ZipPath $libZip
        $archives += $libZip
    }

    $checksums = foreach ($archive in $archives) {
        $hash = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash
        "$hash  $(Split-Path -Leaf $archive)"
    }
    $sumsPath = Join-Path $outPath "SHA256SUMS.txt"
    [IO.File]::WriteAllText($sumsPath, ($checksums -join "`n") + "`n", [Text.UTF8Encoding]::new($false))
    Write-Output $checksums
} finally {
    if (Test-Path -LiteralPath $staging) {
        Remove-Item -LiteralPath $staging -Recurse -Force -ErrorAction SilentlyContinue
    }
}
