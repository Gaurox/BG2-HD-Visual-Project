if not EEex_Menu_AddAfterMainFileLoadedListener then return end

EEex_OpenLuaBindings("BG2HDOptions")
local readConfig, saveConfig = BG2HDOptions_ReadConfig, BG2HDOptions_SaveConfig
local readInstallLog = BG2HDOptions_ReadInstallLog
local readContentRequest, queueCinematics = BG2HDOptions_ReadContentRequest, BG2HDOptions_QueueCinematics
if not readConfig or not saveConfig then
    print("[BG2HD Options] Configuration bindings unavailable")
end

BG2HDOptions = {}
local options = BG2HDOptions
local menuName = "BG2HD_OPTIONS"
local buttonTemplate = "BG2HD_OPTIONS_OPEN"
local pages = {
    { "sprites", "paperdolls", "decor", "effects", "ground", "itemDescriptions" },
    { "mainMenu", "selector", "hud" },
    { "maps", "movies" },
}
local switches = {
    sprites = { component = 4200, flags = { "EnableCreatureSpriteUpscaleTest" } },
    paperdolls = { component = 4210, flags = { "EnablePaperdollQ3mTest" } },
    decor = { flags = { "EnableAreaAnimationX4" } },
    effects = { component = 4100, flags = { "EnableEffectAnimationX4" } },
    ground = { component = 4320, flags = { "EnableGroundItemIconX2" } },
    itemDescriptions = { component = 4310, flags = { "EnableItemDescriptionX4" } },
    mainMenu = { component = 100, flags = { "EnableMainMenuX4Test", "EnableBigLogoX4Test" } },
    selector = { component = 110, flags = { "EnableSelectorX4" } },
    hud = { component = 120, flags = { "EnableGameplayMenusX4" } },
}
local installOnly = { movies = 4300, atlases = 125 }
local legacySprites = "EnableCreatureSpriteX2Test"
local keys = { legacySprites }
for _, tab in ipairs(pages) do
    for _, name in ipairs(tab) do
        local setting = switches[name]
        if setting then
            for _, flag in ipairs(setting.flags) do keys[#keys + 1] = flag end
        end
    end
end
local keyNames = {}
for _, flag in ipairs(keys) do keyNames[flag:lower()] = flag end

local labels = {
    title = "BG2 HD Options",
    visuals = "Visuals", interface = "Interface", installation = "Installation",
    sprites = "HD Creature Sprites", paperdolls = "HD Inventory Paperdolls",
    decor = "HD Area Animations", effects = "HD Spell Effects", ground = "HD Ground Item Icons",
    itemDescriptions = "HD Item Description Icons",
    mainMenu = "HD Main Menu", selector = "HD Campaign Selector", hud = "HD In-Game UI and HUD",
    atlases = "Additional UI Atlases", atlasHelp = "Follow the interface settings.",
    decorHelp = "Choose individual areas in the installer.",
    maps = "HD Maps", movies = "HD Cinematics",
    mapsHelp = "HD maps cannot be disabled here.",
    mapsRemove = "Uninstall BG2 HD to remove them.",
    installed = "Installed", absent = "Not installed", unknown = "WeiDU status unavailable",
    zone = "1 area installed", zones = "%d areas installed",
    apply = "Apply", close = "Close",
    applyAfterExit = "Apply after exit",
    contentReady = "Applies after the game closes.",
    contentPending = "Queued. Close the game to apply.",
    contentError = "Change failed. See the content log.",
    ready = "Changes take effect when the game restarts.",
    saved = "Settings saved. Restart the game.",
    readError = "Could not read the BG2 HD configuration.",
    writeError = "Could not save the settings.",
}

local boolean = {
    ["1"] = true, ["true"] = true, yes = true, on = true,
    ["0"] = false, ["false"] = false, no = false, off = false,
}

-- Preserve untouched bytes, including comments, line endings and other sections.
local function visitSettings(data, visit)
    local section
    return (data:gsub("([^\r\n]*)(\r?\n?)", function(line, ending)
        local header = line:match("^%s*%[%s*(.-)%s*%]%s*$")
        if header then section = header:lower() end
        if section == "shaders" then
            local prefix, name, value, suffix = line:match("^(%s*([%w_]+)%s*=%s*)(.-)(%s*)$")
            local key = name and keyNames[name:lower()]
            if key then
                local replacement = visit(key, value:lower())
                if replacement ~= nil then return prefix .. replacement .. suffix .. ending end
            end
        end
        return line .. ending
    end))
end

local function readSettings(data)
    local values = {}
    visitSettings(data, function(key, value)
        if boolean[value] ~= nil then values[key] = boolean[value] end
    end)
    local settings = {}
    for name, setting in pairs(switches) do
        local active = false
        for _, flag in ipairs(setting.flags) do active = active or values[flag] == true end
        settings[name] = active
    end
    settings.sprites = settings.sprites or values[legacySprites] == true
    return settings
end

local function updatedSettings(data, changes)
    local found = {}
    local updated = visitSettings(data, function(key)
        found[key] = true
        if changes[key] ~= nil then return tostring(changes[key]) end
    end)
    local missing = {}
    for _, key in ipairs(keys) do
        if changes[key] ~= nil and not found[key] then
            missing[#missing + 1] = key .. " = " .. tostring(changes[key])
        end
    end
    if #missing == 0 then return updated end
    local newline = data:find("\r\n", 1, true) and "\r\n" or "\n"
    return updated .. newline .. "[Shaders]" .. newline .. table.concat(missing, newline) .. newline
end

local function readInstallation(data)
    if not data then return nil end
    local state = { maps = 0, decor = 0 }
    for line in data:gmatch("[^\r\n]+") do
        local tp2, id = line:match("^~([^~]+)~%s+#%d+%s+#(%d+)")
        if tp2 and tp2:lower():gsub("\\", "/") == "bg2hd/bg2hd.tp2" then state[tonumber(id)] = true end
    end
    -- Component ranges from the alpha.19 manifest. 3000 is a decor component
    -- within the range of map IDs spaced at intervals of ten.
    for id in pairs(state) do
        if type(id) == "number" then
            if id == 3000 or (id > 3000 and id <= 3258 and id % 10 ~= 0) then
                state.decor = state.decor + 1
            elseif id % 10 == 0 and ((id >= 1000 and id <= 4080) or (id >= 5000 and id <= 5710)) then
                state.maps = state.maps + 1
            end
        end
    end
    return state
end

local function copySettings(settings)
    local copy = {}
    for name, active in pairs(settings) do copy[name] = active end
    return copy
end

local pending, initial, installed, status
local cinematicsChoice, contentRequest
local activeTab = 1
BG2HDOptionsRows = pages[1]
BG2HDOptionsSelection = 0

function options.text(key)
    return labels[key]
end

function options.status()
    if options.isTab(3) then
        if contentRequest == "on" or contentRequest == "off" then return options.text("contentPending") end
        return options.text(contentRequest == "error" and "contentError" or "contentReady")
    end
    return options.text(status or "ready")
end

function options.open()
    local data = readConfig and readConfig()
    installed = readInstallation(readInstallLog and readInstallLog())
    contentRequest = readContentRequest and readContentRequest()
    cinematicsChoice = installed and installed[4300] == true
    if contentRequest == "on" then cinematicsChoice = true end
    if contentRequest == "off" then cinematicsChoice = false end
    initial = data and readSettings(data)
    pending = initial and copySettings(initial)
    status = initial and "ready" or "readError"
    options.selectTab(1)
    Infinity_PushMenu(menuName)
end

function options.close()
    Infinity_PopMenu(menuName)
end

function options.selectTab(tab)
    activeTab = tab
    BG2HDOptionsRows = pages[tab]
    BG2HDOptionsSelection = 0
end

function options.isTab(tab)
    return activeTab == tab
end

function options.tabFrame(tab)
    return options.isTab(tab) and 2 or 0
end

local function isInstalled(name)
    if not installed then return false end
    if name == "decor" then return installed.decor > 0 end
    local setting = switches[name]
    return installed[setting and setting.component or installOnly[name]] == true
end

function options.installStatus(name)
    if not installed then return options.text("unknown") end
    if name == "movies" and (contentRequest == "on" or contentRequest == "off") then
        return contentRequest == "on" and "Pending: enable HD" or "Pending: disable HD"
    end
    if name == "maps" or name == "decor" then
        local count = installed[name]
        return count == 1 and options.text("zone") or options.text("zones"):format(count)
    end
    return options.text(isInstalled(name) and "installed" or "absent")
end

function options.rowText(index)
    local name = BG2HDOptionsRows[index]
    if not name then return "" end
    local label = options.text(name)
    if switches[name] and installed and not isInstalled(name) then
        return label .. " (" .. options.text("absent"):lower() .. ")"
    end
    return label
end

function options.isMapRow(index)
    return BG2HDOptionsRows[index] == "maps"
end

function options.showCheck(index)
    local name = BG2HDOptionsRows[index]
    if name == "movies" then return installed ~= nil and queueCinematics ~= nil end
    return pending ~= nil and name ~= nil and switches[name] ~= nil and isInstalled(name)
end

function options.frame(index)
    local name = BG2HDOptionsRows[index]
    if name == "movies" then return cinematicsChoice and 2 or 0 end
    return pending and pending[name] and 2 or 0
end

function options.toggleSelected()
    local index = BG2HDOptionsSelection
    if not options.showCheck(index) then return end
    local name = BG2HDOptionsRows[index]
    if name == "movies" then
        if contentRequest == "on" or contentRequest == "off" then return end
        cinematicsChoice = not cinematicsChoice
        Infinity_PlaySound("GAM_09")
        return
    end
    pending[name] = not pending[name]
    status = "ready"
    Infinity_PlaySound("GAM_09")
end

function options.changed()
    if options.isTab(3) then
        return installed ~= nil and queueCinematics ~= nil and contentRequest ~= "on" and contentRequest ~= "off"
            and cinematicsChoice ~= (installed[4300] == true)
    end
    if not pending then return false end
    for name, active in pairs(pending) do
        if active ~= initial[name] then return true end
    end
    return false
end

function options.applyLabel()
    return options.text(options.isTab(3) and "applyAfterExit" or "apply")
end

function options.apply()
    if not options.changed() then return end
    if options.isTab(3) then
        contentRequest = queueCinematics(cinematicsChoice) and (cinematicsChoice and "on" or "off") or "error"
        return
    end
    local changes = {}
    for name, active in pairs(pending) do
        if active ~= initial[name] then
            for _, flag in ipairs(switches[name].flags) do changes[flag] = active end
        end
    end
    if initial.sprites and not pending.sprites then changes[legacySprites] = false end

    local data = readConfig and readConfig()
    if not data then
        status = "readError"
        return
    end
    local updated = updatedSettings(data, changes)
    if not saveConfig or not saveConfig(data, updated) then
        status = "writeError"
        return
    end
    initial = readSettings(updated)
    pending = copySettings(initial)
    status = "saved"
end

local function addEEexTab()
    local layout = EEex_Options_Private_LayoutText
    if not (EEex_Options_AddTab and EEex_Options_Register and EEex_Options_Option
        and EEex_Options_DisplayEntry and EEex_Options_Widget and layout) then return end

    -- EEex 1.2 has a tab API but no action widget. Use its clickable text layout.
    local widget = setmetatable({}, { __index = EEex_Options_Widget })
    function widget:_buildLayout(_, tabMenu)
        local style = styles.EEex_Options_Button
        return layout.new({
            menuName = tabMenu, font = style.font, point = style.point, color = 0xFFFFFF,
            text = "Open BG2 HD Options", action = options.open,
        })
    end

    local id = "BG2HD.Options.Open"
    EEex_Options_Register(id, EEex_Options_Option.new({ default = 0 }))
    EEex_Options_AddTab("BG2HD_Options_Tab", function()
        return {{EEex_Options_DisplayEntry.new({
            optionID = id, label = "BG2HD_Options_Title", widget = widget,
            description = "BG2HD_Options_Description",
        })}}
    end)
end

local function itemText(item)
    local value = EEex_Menu_GetItemVariant(item.text.text)
    return type(value) == "function" and value() or value
end

local function menuLayout(menu, ignored, buttonPtr)
    local controls = {}
    local width, height = 0, 0
    local item = menu.items
    while item do
        local ptr = EEex_UDToLightUD(item)
        if ptr ~= buttonPtr then
            local area = item.area
            width = math.max(width, area.x + area.w)
            height = math.max(height, area.y + area.h)
            if not ignored[ptr] and (item.type == uiItemType.ITEM_BUTTON or item.type == uiItemType.ITEM_LIST) then
                controls[#controls + 1] = item
            end
        end
        item = item.next
    end

    -- onOpen can run before the engine measures the menu.
    local screenW, screenH = Infinity_GetScreenSize()
    local x, y = menu.offset.x, menu.offset.y
    if menu.ha == 1 then x = x + screenW - width end
    if menu.ha == 2 then x = x + (screenW - width) / 2 end
    if menu.va == 1 then y = y + screenH - height end
    if menu.va == 2 then y = y + (screenH - height) / 2 end
    return { x = -x, y = -y, w = screenW, h = screenH }, controls
end

local function hasRoom(rect, screen, controls)
    if rect.w <= 0 or rect.h <= 0 or rect.x < screen.x or rect.y < screen.y
        or rect.x + rect.w > screen.x + screen.w or rect.y + rect.h > screen.y + screen.h then return false end

    for _, item in ipairs(controls) do
        local other = item.area
        if other.w > 0 and other.h > 0 and rect.x < other.x + other.w and other.x < rect.x + rect.w
            and rect.y < other.y + other.h and other.y < rect.y + rect.h then
            -- The stock menu includes an Android-only button in this area.
            local enabled = EEex_Menu_GetItemFunction(item.reference_enabled)
            if not enabled then return false end
            local ok, isEnabled = pcall(enabled)
            if not ok or isEnabled then return false end
        end
    end
    return true
end

local function addButton(menuName, topOffset, moveReturn)
    local menu = EEex_Menu_Find(menuName)
    if not menu then return end
    local eeexButton, returnButton
    local returnText = getUiString("RETURN_GAME_BUTTON")
    local item = menu.items
    while item do
        local template = item.templateName:get()
        if template == buttonTemplate then return end
        if template == "EEex_Options_TEMPLATE_OpenButton" then eeexButton = item end
        if moveReturn and item.type == uiItemType.ITEM_BUTTON and itemText(item) == returnText then returnButton = item end
        item = item.next
    end
    if not eeexButton or (moveReturn and not returnButton) then return end

    local button = EEex_Menu_InjectTemplateInstance(menuName, buttonTemplate, 0, 0, 0)
    local buttonPtr = EEex_UDToLightUD(button)
    local ignored = { [EEex_UDToLightUD(eeexButton)] = true }
    if returnButton then ignored[EEex_UDToLightUD(returnButton)] = true end
    local area, anchor = button.area, eeexButton.area
    local returnArea = returnButton and returnButton.area
    local anchorY, returnY
    local visible = false
    local onOpen = EEex_Menu_GetItemFunction(menu.reference_onOpen)
    button.bam.resref = eeexButton.bam.resref
    button.bam.sequence = eeexButton.bam.sequence
    local pad, sourcePad = button.pad, eeexButton.pad
    pad.x, pad.y, pad.w, pad.h = sourcePad.x, sourcePad.y, sourcePad.w, sourcePad.h
    -- Template instances can share registry references. Give each menu its own enabled callback.
    button.reference_enabled.value = EEex_AddToLuaRegistry(function() return visible end)

    EEex_Menu_SetItemFunction(menu.reference_onOpen, function()
        visible = false
        if anchorY then anchor.y, anchorY = anchorY, nil end
        if returnY then returnArea.y, returnY = returnY, nil end
        if onOpen then onOpen() end
        -- Loading more menus can move the menu object after this hook is installed.
        local currentMenu = EEex_Menu_Find(menuName)
        if not currentMenu then return end

        local anchorRect = { x = anchor.x, y = anchor.y + topOffset, w = anchor.w, h = anchor.h }
        local direct = { x = anchor.x, y = anchorRect.y + anchor.h + 5, w = anchor.w, h = anchor.h }
        local back = returnArea and {
            x = returnArea.x, y = direct.y + direct.h + 5, w = returnArea.w, h = returnArea.h,
        }
        local screen, controls = menuLayout(currentMenu, ignored, buttonPtr)
        visible = hasRoom(direct, screen, controls)
            and (topOffset == 0 or hasRoom(anchorRect, screen, controls))
            and (not back or hasRoom(back, screen, controls))
        if not visible then return end
        anchorY, anchor.y = anchor.y, anchorRect.y
        area.x, area.y, area.w, area.h = direct.x, direct.y, direct.w, direct.h
        if back then returnY, returnArea.y = returnArea.y, back.y end
    end)
end

addEEexTab()

EEex_Menu_AddAfterMainFileLoadedListener(function()
    uiStrings.BG2HD_Options_Tab = "BG2 HD"
    uiStrings.BG2HD_Options_Title = labels.title
    uiStrings.BG2HD_Options_Description = "Open the BG2 HD settings panel."
    EEex_Menu_LoadFile("BG2HDOPT")
    addButton("START_OPTIONS", -24, false)
    addButton("ESC_MENU", 0, true)
end)
