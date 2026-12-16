[CmdletBinding()]
param(
    [string]$PalworldDir = "D:\SteamLibrary\steamapps\common\Palworld",
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$ModName = "SmartUtilities",
    [switch]$PreserveConfig,
    [switch]$Link,
    [switch]$PalSchema
)

$ErrorActionPreference = "Stop"
$PalworldDir = [IO.Path]::GetFullPath($PalworldDir, $PWD.Path)
$mods = Join-Path $PalworldDir "Mods\NativeMods\UE4SS\Mods"
if (-not (Test-Path -LiteralPath $mods -PathType Container)) { throw "Missing UE4SS Mods directory: $mods" }
$schemaDir = Join-Path $mods "PalSchema"
if ($ModName -ne "SmartUtility" -and (Test-Path -LiteralPath (Join-Path $mods "SmartUtility"))) {
    throw "Move the existing SmartUtility installation outside Mods before deploying SmartUtilities. See the README upgrade instructions for save data and settings."
}
if ($PalSchema -and (Test-Path -LiteralPath (Join-Path $schemaDir "mods/SmartUtility"))) {
    throw "Move the existing SmartUtility PalSchema pack outside PalSchema/mods before installing its replacement."
}
if ($PalSchema -and -not (Test-Path -LiteralPath $schemaDir -PathType Container)) {
    throw "Install PalSchema before deploying its companion."
}

$modules = @(
    'combat', 'darn_menu', 'defaults', 'grapple_hold', 'i18n',
    'inventory_ui', 'journal', 'json', 'log', 'menu_schema', 'mount_hud', 'pal_classifier',
    'palbox_input', 'palbox_picker', 'palbox_style', 'palbox_ui', 'resource_prompt', 'resource_scanner',
    'resource_selector', 'resource_target', 'resource_tracker', 'settings', 'slot_definitions',
    'slot_manager', 'smart_spheres', 'sphere_adapter', 'sphere_prompt',
    'sphere_selector', 'sphere_tracker', 'state_store',
    'tool_slots', 'tool_store', 'tools', 'travel_stats', 'ue4ss_adapter',
    'unlock_policy', 'view_model'
)
$runtime = @('main.lua', 'config.lua', 'SmartUtilities/Combat.dll', 'SmartUtilities/MinHook-LICENSE.txt')
$runtime += $modules | ForEach-Object { "SmartUtilities/$_.lua" }
$companion = @(
    'items/gear.json', 'raw/DT_ItemShop.json', 'translations/en/gear.json', 'translations/fr/gear.json',
    'resources/images/Ground.png', 'resources/images/Water.png', 'resources/images/Air.png', 'resources/images/Glider.png'
)

$lib = if ($env:SLIB_ROOT) { $env:SLIB_ROOT } else { Join-Path $PSScriptRoot "..\PalworldSLib" }
$slibDir = Join-Path $mods "SLib\Scripts\SLib"
$versionFile = Join-Path $slibDir "version.lua"
$versionText = if (Test-Path -LiteralPath $versionFile -PathType Leaf) {
    Get-Content -LiteralPath $versionFile -Raw
} else { "" }
$slibOk = (Test-Path -LiteralPath (Join-Path $slibDir "pal_ui.lua") -PathType Leaf) -and
    ($versionText -match 'major\s*=\s*(\d+)') -and ([int]$Matches[1] -eq 1) -and
    ($versionText -match 'minor\s*=\s*(\d+)') -and ([int]$Matches[1] -ge 6)
if (-not $slibOk) {
    throw 'Install SLib 1.6 or later (1.x) before deploying this mod.'
}
. (Join-Path $lib 'tools\Install-ModDirectory.ps1')
$options = @{ PalworldDir = $PalworldDir; ModName = $ModName; Link = $Link; PreserveConfig = $PreserveConfig }

$target = Join-Path $mods $ModName
New-Item -ItemType Directory -Force -Path $target | Out-Null
Install-ModDirectory (Join-Path $PSScriptRoot "Scripts") (Join-Path $target "Scripts") $runtime @options
New-Item -ItemType File -Path (Join-Path $target "enabled.txt") -Force | Out-Null
if ($PalSchema) {
    $packs = Join-Path $schemaDir "mods"
    New-Item -ItemType Directory -Force -Path $packs | Out-Null
    Install-ModDirectory (Join-Path $PSScriptRoot "PalSchema\SmartUtilities") (Join-Path $packs "SmartUtilities") $companion @options
}
