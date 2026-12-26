---@meta

-- Reflected members used by Smart Utilities. These declarations are not a full SDK.
---@class SU.Widget : UObject
---@field GetIsEnabled fun(self: SU.Widget): boolean
---@field IsVisible fun(self: SU.Widget): boolean
---@field GetOwningPlayer fun(self: SU.Widget): UObject

---@class SU.ChestLock : UObject
---@field UnlockWorkAssignDefineId FName

---@class SU.Chest : UObject
---@field TreasureBoxLock SU.ChestLock
---@field IsUnlockedElement boolean
---@field IsExistsAssignedAnyWorker fun(self: SU.Chest): boolean
---@field IsExistsWorkingAnyWorker fun(self: SU.Chest): boolean

---@class SU.InteractionRow : SU.Widget
---@field CachedActionInfo { bValid: boolean }

---@class SU.CharacterDatabase : UObject
---@field GetLocalizedCharacterName fun(self: SU.CharacterDatabase, id: FName, out: table)

---@class SU.TitleMenu : SU.Widget
---@field WBP_Title_MenuButton_StartLocalGame SU.Widget

---@class SU.DialogParameter : UObject
---@field SetParameters fun(self: SU.DialogParameter, body: FText, buttons: integer, negative: boolean, alignment: integer)

---@class SU.Dialog : SU.Widget
---@field Parameter SU.DialogParameter
---@field WBP_CommonPopupWindow SU.Popup
---@field WidgetTree {RootWidget: {GetChildAt: fun(self: table, index: integer): SU.Popup}}

---@class SU.Popup : SU.Widget
---@field SetVisibility fun(self: SU.Popup, visibility: integer)
---@field OverrideLeftButtonText fun(self: SU.Popup, text: FText)
---@field OverrideRightButtonText fun(self: SU.Popup, text: FText)

---@class SU.PalUtility : UObject
---@field GetHUDService fun(self: SU.PalUtility, pc: UObject): UObject
---@field DialogWithParameter fun(self: SU.PalUtility, pc: UObject, param: SU.DialogParameter)

---@class SU.Internationalization : UObject
---@field GetCurrentCulture fun(self: SU.Internationalization): FString

---@class SU.System : UObject
---@field LaunchURL fun(self: SU.System, url: string)
---@field LineTraceSingle fun(self: SU.System, world: UObject, start: table, finish: table, channel: integer, complex: boolean, ignore: table, draw: integer, hit: table, ignoreSelf: boolean, ...): boolean

---@class SU.Layout : UObject
---@field ProjectWorldLocationToWidgetPosition fun(self: SU.Layout, pc: UObject, point: table, position: table, relative: boolean): boolean

---@class SU.CharacterSlot : UObject
---@field Setup fun(self: SU.CharacterSlot, index: integer, container: table)
---@field bIsReplicateCharacterParameter boolean

---@class SU.ItemSlot : UObject
---@field SlotIndex integer
---@field ContainerId {ID: table<string, integer>}

---@class SU.Session : SLib.Session
---@field saved table
---@field pals boolean
---@field conflict? boolean
---@field recovery? boolean
---@field notice? string|false
---@field tools_pending? boolean
---@field box_id? integer|string
---@field inactive? boolean
---@field retry_tools? boolean
---@field check_recovery? boolean
---@field menu_open? boolean

---@class SU.WidgetFactory : UObject
---@field Create fun(self: SU.WidgetFactory, world: UObject, class: UObject, owner: UObject): SU.UserWidget

---@class SU.UserWidget : SU.Widget
---@field WidgetTree {RootWidget: UObject}
---@field SetVisibility fun(self: SU.UserWidget, visibility: integer)
---@field AddToViewport fun(self: SU.UserWidget, z: integer)

---@class SU.EmptyCell
---@field slot_index integer
---@field slot_address integer
---@field worker_container_id? integer

---@class SU.OccupiedCell : SLib.Pal
---@field slot_address integer
---@field worker_container_id? integer

---@class SU.ItemUseHandler : UObject
---@field GetStaticCharacterParameterComponentForIndividual fun(self: SU.ItemUseHandler, world: UObject, parameter: UObject): SU.StaticCharacterParameter

---@class SU.StaticCharacterParameter : UObject
---@field MovementType integer

---@class SU.ProfileEnum : UObject, UEnum

---@class SU.PartnerSkillTable : UDataTable
---@field FindRow fun(self: SU.PartnerSkillTable, id: string): SU.PartnerSkillRow?

---@class SU.PartnerSkillRow
---@field bIsRideable_ForUI boolean
---@field RestrictionItems {Key: FName}[]
