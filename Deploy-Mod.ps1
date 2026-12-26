[CmdletBinding()]
param(
    [string]$PalworldDir = "D:\SteamLibrary\steamapps\common\Palworld",
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$ModName = "SmartUtilities",
    [switch]$PreserveConfig,
    [switch]$Link
)

$ErrorActionPreference = "Stop"
$PalworldDir = [IO.Path]::GetFullPath($PalworldDir, $PWD.Path)
$mods = Join-Path $PalworldDir "Mods\NativeMods\UE4SS\Mods"
if (-not (Test-Path -LiteralPath $mods -PathType Container)) { throw "Missing UE4SS Mods directory: $mods" }
if ($ModName -ne "SmartUtility" -and (Test-Path -LiteralPath (Join-Path $mods "SmartUtility"))) {
    throw "Move the existing SmartUtility installation outside Mods before deploying SmartUtilities. See the README upgrade instructions for save data and settings."
}

$modules = @(
    'chest_adapter', 'chest_suggestion', 'combat', 'darn_menu', 'defaults', 'dependency', 'dependency_dialog', 'deployed_hud', 'direct_tools', 'game_text', 'gamepad', 'gamepad_ui', 'grapple_adapter', 'grapple_hold', 'i18n',
    'inventory_ui', 'loadout_adapter', 'locale', 'log', 'menu_schema', 'mount_adapter', 'mount_hud', 'mount_profile_adapter', 'mounts', 'native_dialog', 'pal_classifier',
    'palbox_input', 'palbox_navigation', 'palbox_picker', 'palbox_style', 'palbox_ui', 'repair_ui', 'resource_adapter', 'resource_prompt', 'resource_scanner',
    'resource_target', 'settings', 'slot_definitions',
    'slot_manager', 'smart_spheres', 'sphere_adapter', 'sphere_prompt',
    'sphere_selector', 'state_store', 'storage',
    'tool_slots', 'tool_store', 'tool_suggestion', 'tools', 'travel_stats', 'ue4ss_adapter',
    'unlock_policy', 'view_model'
)
$locales = @('de', 'en', 'es', 'es-MX', 'fr', 'id', 'it', 'ja', 'ko', 'pl', 'pt-BR', 'ru', 'th', 'tr', 'vi', 'zh-Hans', 'zh-Hant')
$runtime = @('main.lua', 'config.lua', 'SmartUtilities/Combat.dll', 'SmartUtilities/MinHook-LICENSE.txt')
$runtime += $modules | ForEach-Object { "SmartUtilities/$_.lua" }
$runtime += $locales | ForEach-Object { "SmartUtilities/locales/$_.lua" }

$lib = if ($env:SLIB_ROOT) { $env:SLIB_ROOT } else { Join-Path $PSScriptRoot "..\Palworld-SLib" }
$slibDir = Join-Path $mods "SLib\Scripts\SLib"
$versionFile = Join-Path $slibDir "version.lua"
$versionText = if (Test-Path -LiteralPath $versionFile -PathType Leaf) {
    Get-Content -LiteralPath $versionFile -Raw
} else { "" }
$slibOk = (Test-Path -LiteralPath (Join-Path $slibDir "pal_ui.lua") -PathType Leaf) -and
    (Test-Path -LiteralPath (Join-Path $slibDir "inventory_view.lua") -PathType Leaf) -and
    (Test-Path -LiteralPath (Join-Path $slibDir "input.lua") -PathType Leaf) -and
    (Test-Path -LiteralPath (Join-Path $slibDir "gestures.lua") -PathType Leaf) -and
    ($versionText -match 'major\s*=\s*(\d+)') -and ([int]$Matches[1] -eq 1) -and
    ($versionText -match 'minor\s*=\s*(\d+)') -and ([int]$Matches[1] -ge 13)
if (-not $slibOk) {
    throw 'Install SLib 1.13 or later (1.x) before deploying this mod.'
}
. (Join-Path $lib 'tools\Install-ModDirectory.ps1')
$options = @{ PalworldDir = $PalworldDir; ModName = $ModName; Link = $Link; PreserveConfig = $PreserveConfig }

$target = Join-Path $mods $ModName
New-Item -ItemType Directory -Force -Path $target | Out-Null
Install-ModDirectory (Join-Path $PSScriptRoot "Scripts") (Join-Path $target "Scripts") $runtime @options
New-Item -ItemType File -Path (Join-Path $target "enabled.txt") -Force | Out-Null
