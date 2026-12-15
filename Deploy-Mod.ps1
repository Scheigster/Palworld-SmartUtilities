[CmdletBinding()]
param(
    [string]$PalworldDir = "D:\SteamLibrary\steamapps\common\Palworld",
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$ModName = "SmartUtility",
    [switch]$PreserveConfig,
    [switch]$Link,
    [switch]$PalSchema
)

$ErrorActionPreference = "Stop"
$PalworldDir = [IO.Path]::GetFullPath($PalworldDir, $PWD.Path)
$mods = Join-Path $PalworldDir "Mods\NativeMods\UE4SS\Mods"
if (-not (Test-Path -LiteralPath $mods -PathType Container)) { throw "Missing UE4SS Mods directory: $mods" }
$schemaDir = Join-Path $mods "PalSchema"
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
$runtime = @('main.lua', 'config.lua', 'SmartUtility/Combat.dll', 'SmartUtility/MinHook-LICENSE.txt')
$runtime += $modules | ForEach-Object { "SmartUtility/$_.lua" }
$companion = @(
    'items/gear.json', 'raw/DT_ItemShop.json', 'translations/en/gear.json', 'translations/fr/gear.json',
    'resources/images/Ground.png', 'resources/images/Water.png', 'resources/images/Air.png', 'resources/images/Glider.png'
)

$lib = if ($env:SLIB_ROOT) { $env:SLIB_ROOT } else { Join-Path $PSScriptRoot "..\PalworldSLib" }
foreach ($file in 'version.lua', 'pal_ui.lua') {
    if (!(Test-Path -LiteralPath (Join-Path $mods "SLib\Scripts\SLib\$file") -PathType Leaf)) {
        throw 'Install SLib 1.1 or later (1.x) before deploying this mod.'
    }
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
    Install-ModDirectory (Join-Path $PSScriptRoot "PalSchema\SmartUtility") (Join-Path $packs "SmartUtility") $companion @options
}
