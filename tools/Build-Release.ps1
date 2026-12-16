[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[0-9A-Za-z._-]+$')][string]$Version,
    [string]$OutDir = "dist"
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$outPath = [IO.Path]::GetFullPath($OutDir, $PWD.Path)
$slibRoot = if ($env:SLIB_ROOT) { $env:SLIB_ROOT } else { Join-Path $repoRoot "..\PalworldSLib" }
$slibDeploy = Join-Path $slibRoot "Deploy-Mod.ps1"
if (-not (Test-Path -LiteralPath $slibDeploy -PathType Leaf)) {
    throw "Missing SLib deploy script: $slibDeploy"
}

$staging = Join-Path ([IO.Path]::GetTempPath()) ("SmartUtilities-release-" + [guid]::NewGuid().ToString("N"))
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem

function New-CleanZip {
    param(
        [string]$BaseDir,
        [string]$SourceDir,
        [string]$ZipPath
    )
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
    New-Item -ItemType Directory -Force -Path (Join-Path $ue4ssRoot "Mods\PalSchema\mods") | Out-Null

    & pwsh -NoProfile -File $slibDeploy -PalworldDir $staging
    if ($LASTEXITCODE -ne 0) { throw "SLib deployment into staging failed (exit $LASTEXITCODE)." }

    & pwsh -NoProfile -File (Join-Path $repoRoot "Deploy-Mod.ps1") -PalworldDir $staging -PalSchema
    if ($LASTEXITCODE -ne 0) { throw "SmartUtilities deployment into staging failed (exit $LASTEXITCODE)." }

    New-Item -ItemType Directory -Force -Path $outPath | Out-Null
    $mainZip = Join-Path $outPath "SmartUtilities-v$Version.zip"
    $companionZip = Join-Path $outPath "SmartUtilities-PalSchema-v$Version.zip"

    New-CleanZip -BaseDir $ue4ssRoot -SourceDir (Join-Path $ue4ssRoot "Mods\SmartUtilities") -ZipPath $mainZip
    New-CleanZip -BaseDir $ue4ssRoot -SourceDir (Join-Path $ue4ssRoot "Mods\PalSchema\mods\SmartUtilities") -ZipPath $companionZip

    $checksums = @($mainZip, $companionZip) | ForEach-Object {
        $hash = (Get-FileHash -LiteralPath $_ -Algorithm SHA256).Hash
        "$hash  $(Split-Path -Leaf $_)"
    }
    $sumsPath = Join-Path $outPath "SHA256SUMS.txt"
    [IO.File]::WriteAllText($sumsPath, ($checksums -join "`n") + "`n", [Text.UTF8Encoding]::new($false))
    $checksums | ForEach-Object { Write-Output $_ }
} finally {
    if (Test-Path -LiteralPath $staging) {
        Remove-Item -LiteralPath $staging -Recurse -Force -ErrorAction SilentlyContinue
    }
}
