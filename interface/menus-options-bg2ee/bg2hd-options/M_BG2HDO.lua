if not EEex_Menu_AddAfterMainFileLoadedListener then return end

EEex_OpenLuaBindings("BG2HDOptions")
local readConfig, saveConfig = BG2HDOptions_ReadConfig, BG2HDOptions_SaveConfig
local readInstallLog = BG2HDOptions_ReadInstallLog
local readContentRequest, queueCinematics = BG2HDOptions_ReadContentRequest, BG2HDOptions_QueueCinematics
local publishLocation = BG2HDOptions_PublishBetaLocation
if not readConfig or not saveConfig then
    print("[BG2HD Options] Configuration bindings unavailable")
end

BG2HDOptions = {}
local options = BG2HDOptions
local menuName = "BG2HD_OPTIONS"
local buttonTemplate = "BG2HD_OPTIONS_OPEN"
local locationMenus = {
    { "BG2HD_OPTIONS", "BG2 HD Options" }, { "EEex_Options", "EEex Options" },
    { "ESC_MENU", "Pause menu" }, { "WORLD_MAP", "World map" },
    { "MAP", "Area map" }, { "INVENTORY", "Inventory" },
    { "JOURNAL", "Journal" }, { "STORE", "Store" }, { "DIALOG", "Dialogue" },
    { "LOAD_GAME", "Load Game" }, { "SAVE_GAME", "Save Game" },
    { "START_OPTIONS", "Game Options" }, { "START", "Main menu" },
}

local function ensureLocationSampler()
    if publishLocation and not Infinity_IsMenuOnStack("BG2HD_BETA_CONTEXT") then
        Infinity_PushMenu("BG2HD_BETA_CONTEXT")
    end
end

if publishLocation then
    local lastTick = -1000
    local function sampleLocation()
        local tick = Infinity_GetClockTicks()
        if tick >= lastTick and tick - lastTick < 250 then return end
        lastTick = tick
        local ok, area = pcall(function()
            local visible = EEex_Area_GetVisible()
            return visible and visible.m_resref:get():upper()
        end)
        if not ok or not area or not area:match("^[%w_]+$") then area = "" end
        local screen = area ~= "" and "In game" or "Main menu"
        for _, entry in ipairs(locationMenus) do
            if Infinity_IsMenuOnStack(entry[1]) then screen = entry[2]; break end
        end
        publishLocation("Screen: " .. screen .. "\nArea: " .. (area ~= "" and area or "No active area"))
    end
    function options.sampleBetaLocation()
        sampleLocation()
        return false
    end
    pcall(publishLocation, "Screen: Game starting\nArea: No active area")
    if EEex_AIBase_AddScriptingObjectUpdatedListener then
        EEex_AIBase_AddScriptingObjectUpdatedListener(sampleLocation)
    end
    if EEex_GameState_AddInitializedListener then
        EEex_GameState_AddInitializedListener(ensureLocationSampler)
    end
    if EEex_GameState_AddDestroyedListener then
        EEex_GameState_AddDestroyedListener(function()
            publishLocation("Screen: Returning to menu\nArea: No active area")
        end)
    end
end
local pages = {
    { "sprites", "spriteInterpolation", "paperdolls", "decor", "effects", "ground", "itemDescriptions" },
    { "mainMenu", "selector", "hud", "atlases" },
    { "maps", "movies", "mapOpening" },
}
local tabNames = { "visuals", "interface", "installation", "animations" }
-- Interpolation reuses the creature sprite catalogue: it needs the HD sprites switch.
local requires = { spriteInterpolation = "sprites" }
local customAnimations = {} -- @BG2HD_CUSTOM_ANIMATIONS@
local animationByArea = {}
for _, choice in ipairs(customAnimations) do
    choice.flag = "EnableCustomAnimation" .. choice.area
    animationByArea[choice.area] = choice
end
local animationPageSize = 8
local animationPageCount = math.max(1, math.ceil(#customAnimations / animationPageSize))
local switches = {
    sprites = { component = 4200, flags = { "EnableCreatureSpriteUpscaleTest" } },
    spriteInterpolation = { component = 4200, flags = { "EnableCreatureSpriteInterpolation" } },
    paperdolls = { component = 4210, flags = { "EnablePaperdollQ3mTest" } },
    decor = { flags = { "EnableAreaAnimationX4" } },
    effects = { component = 4100, flags = { "EnableEffectAnimationX4" } },
    ground = { component = 4320, flags = { "EnableGroundItemIconX2" } },
    itemDescriptions = { component = 4310, flags = { "EnableItemDescriptionX4" } },
    mainMenu = { component = 100, flags = { "EnableMainMenuX4Test", "EnableBigLogoX4Test" } },
    selector = { component = 110, flags = { "EnableSelectorX4" } },
    hud = { component = 120, flags = { "EnableGameplayMenusX4" } },
}
local installOnly = { movies = 4300, atlases = 125, mapOpening = 6000 }
local legacySprites = "EnableCreatureSpriteX2Test"
local keys = { legacySprites }
for _, choice in ipairs(customAnimations) do keys[#keys + 1] = choice.flag end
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
    maps = "HD Maps", movies = "HD Cinematics", mapOpening = "Fast Local Map Opening",
    animations = "Custom Animations", animationHelp = "Toggle installed scenes. Changes take effect after restart.",
    animationOn = "Enabled", animationOff = "Disabled",
    back = "Back", previous = "Previous", next = "Next",
    mapsHelp = "HD maps cannot be disabled here.",
    mapsRemove = "Uninstall BG2 HD to remove them.",
    installed = "Installed", absent = "Not installed", unknown = "WeiDU status unavailable",
    zones = "Areas installed: %d",
    apply = "Apply", close = "Close",
    applyAfterExit = "Apply after exit",
    contentReady = "Applies after the game closes.",
    contentPending = "Queued. Close the game to apply.",
    contentError = "Change failed. See the content log.",
    ready = "Changes take effect when the game restarts.",
    saved = "Settings saved. Restart the game.",
    readError = "Could not read the BG2 HD configuration.",
    writeError = "Could not save the settings.",
    native = "English", automatic = "Automatic", uiLanguage = "Interface language",
    openOptions = "Open BG2 HD options",
    spriteInterpolation = "30 fps Creature Animation",
    spritesInfo = "Upscaled creatures, characters and monsters. Turning them off also turns off the 30 fps animation.",
    spriteInterpolationInfo = "Smooths HD creature animations with interpolated in-between frames. Requires HD creature sprites.",
    paperdollsInfo = "HD character figures shown in the inventory.",
    decorInfo = "Upscaled animated scenery: water, fire, smoke and more. Areas are chosen in the installer.",
    effectsInfo = "Upscaled spell, projectile and impact effects.",
    groundInfo = "Upscaled icons of items lying on the ground.",
    itemDescriptionsInfo = "Large item pictures shown in item descriptions.",
    mainMenuInfo = "Upscaled main menu background and logo.",
    selectorInfo = "Upscaled campaign selection screen.",
    hudInfo = "Upscaled in-game menus, buttons and HUD.",
    atlasesInfo = "Extra interface pictures installed with the HD interface. They follow the interface settings.",
    mapsInfo = "HD area maps. They cannot be turned off here: uninstall BG2 HD to remove them.",
    moviesInfo = "HD cinematics. The change is applied after the game closes.",
    mapOpeningInfo = "Opens the local area map faster. Managed by the installer.",
    visualsInfo = "Select an option to read its description. Changes take effect when the game restarts.",
    interfaceInfo = "Select an option to read its description. Changes take effect when the game restarts.",
    installationInfo = "Content installed by the installer. Cinematics can be added or removed after the game closes.",
    requiresSprites = "Requires HD creature sprites",
    toApply = "Not applied yet", switchOn = "On", switchOff = "Off",
}

local localeOrder = { "en_US" }
local localized = { en_US = labels }
-- BG2HD_LOCALES

local function iniValue(reader, section, key, fallback)
    if not reader then return fallback end
    local ok, value = pcall(reader, section, key, fallback)
    if ok and value ~= nil then return value end
    return fallback
end

local languageChoice = tonumber(iniValue(Infinity_GetINIValue, "BG2HD", "Options Language", 0)) or 0
if not localeOrder[languageChoice] then languageChoice = 0 end

local function currentLocale()
    local chosen = localeOrder[languageChoice]
    if chosen then return chosen end
    local gameLocale = iniValue(Infinity_GetINIString, "Language", "Text", "en_US")
    return localized[gameLocale] and gameLocale or "en_US"
end

local localeFonts = {
    zh_CN = "NOTOSANS", ko_KR = "NANUM",
    ru_RU = "PTSERIF", uk_UA = "PTSERIF",
}
local localizedFontFields = {}

local function rememberFont(item)
    if not item.text.text then return end
    local field = item.text.font
    local original = field:get()
    if original and original ~= "" then
        localizedFontFields[#localizedFontFields + 1] = {
            field = field, original = EEex_WriteStringCache(original),
        }
    end
end

local function refreshFonts()
    local font = localeFonts[currentLocale()]
    local address = font and EEex_WriteStringCache(font)
    for _, entry in ipairs(localizedFontFields) do
        entry.field:pointTo(address or entry.original)
    end
end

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
    for name, parent in pairs(requires) do settings[name] = settings[name] and settings[parent] end
    for _, choice in ipairs(customAnimations) do
        settings[choice.area] = values[choice.flag] ~= false
    end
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
local remembered = {}
local cinematicsChoice, contentRequest
local activeTab = 1
local animationPage = 1
BG2HDOptionsRows = pages[1]
BG2HDOptionsSelection = 0

function options.text(key)
    return localized[currentLocale()][key] or labels[key]
end

local function refreshLocalizedLabels()
    refreshFonts()
    if not uiStrings then return end
    uiStrings.BG2HD_Options_Title = options.text("title")
    uiStrings.BG2HD_Options_Description = options.text("openOptions")
end

function options.languageText()
    return options.text("uiLanguage") .. ": " ..
        (languageChoice == 0 and options.text("automatic") or options.text("native"))
end

function options.changeLanguage(step)
    local choice = (languageChoice + step) % (#localeOrder + 1)
    if Infinity_SetINIValue and pcall(Infinity_SetINIValue, "BG2HD", "Options Language", choice) then
        languageChoice = choice
        refreshLocalizedLabels()
    end
end

function options.status()
    if options.isTab(3) then
        if contentRequest == "on" or contentRequest == "off" then return options.text("contentPending") end
        return options.text(contentRequest == "error" and "contentError" or "contentReady")
    end
    return options.text(status or "ready")
end

function options.open()
    refreshLocalizedLabels()
    local data = readConfig and readConfig()
    installed = readInstallation(readInstallLog and readInstallLog())
    contentRequest = readContentRequest and readContentRequest()
    cinematicsChoice = installed and installed[4300] == true
    if contentRequest == "on" then cinematicsChoice = true end
    if contentRequest == "off" then cinematicsChoice = false end
    initial = data and readSettings(data)
    pending = initial and copySettings(initial)
    remembered = {}
    -- Sprites off: interpolation comes back on with them, as the installer sets both.
    for child, parent in pairs(requires) do
        remembered[child] = initial and (initial[child] or not initial[parent]) or false
    end
    status = initial and "ready" or "readError"
    options.selectTab(1)
    Infinity_PushMenu(menuName)
end

function options.close()
    Infinity_PopMenu(menuName)
end

function options.selectTab(tab)
    activeTab = tab
    if tab == 4 then
        animationPage = 1
        options.turnAnimationPage(0)
    else
        BG2HDOptionsRows = pages[tab]
        BG2HDOptionsSelection = 0
    end
end

function options.showAnimationCatalog()
    return activeTab == 3 and #customAnimations > 0
end

function options.canTurnAnimationPage(step)
    local nextPage = animationPage + step
    return nextPage >= 1 and nextPage <= animationPageCount
end

function options.turnAnimationPage(step)
    if not options.canTurnAnimationPage(step) then return end
    animationPage = animationPage + step
    BG2HDOptionsRows = {}
    local offset = (animationPage - 1) * animationPageSize
    for i = offset + 1, math.min(offset + animationPageSize, #customAnimations) do
        BG2HDOptionsRows[#BG2HDOptionsRows + 1] = customAnimations[i].area
    end
    BG2HDOptionsSelection = 0
end

function options.animationPageText()
    return ("%d / %d"):format(animationPage, animationPageCount)
end

function options.isTab(tab)
    return activeTab == tab
end

function options.tabFrame(tab)
    return (options.isTab(tab) or (tab == 3 and options.isTab(4))) and 2 or 0
end

local function isInstalled(name)
    if not installed then return false end
    if name == "decor" then return installed.decor > 0 end
    local animation = animationByArea[name]
    if animation then return installed[animation.component] == true end
    local setting = switches[name]
    return installed[setting and setting.component or installOnly[name]] == true
end

function options.installStatus(name)
    if not installed then return options.text("unknown") end
    if name == "movies" and (contentRequest == "on" or contentRequest == "off") then
        return options.text("contentPending")
    end
    if name == "maps" or name == "decor" then
        local count = installed[name]
        return options.text("zones"):format(count)
    end
    return options.text(isInstalled(name) and "installed" or "absent")
end

function options.rowText(index)
    local name = BG2HDOptionsRows[index]
    if not name then return "" end
    local animation = animationByArea[name]
    if animation then return animation.area .. " - " .. (options.text(animation.area) or animation.name) end
    local label = options.text(name)
    if switches[name] and installed and not isInstalled(name) then
        return label .. " (" .. options.text("absent") .. ")"
    end
    return label
end

function options.animationStatus(index)
    local area = BG2HDOptionsRows[index]
    if not area then return "" end
    if not pending or not isInstalled(area) then return options.installStatus(area) end
    return options.text(pending[area] and "animationOn" or "animationOff")
end

local function blocked(name)
    local parent = requires[name]
    return parent ~= nil and pending ~= nil and not pending[parent]
end

function options.isReadOnlyRow(index)
    local name = BG2HDOptionsRows[index]
    return name == "maps" or name == "mapOpening" or name == "atlases" or blocked(name)
end

function options.showCheck(index)
    local name = BG2HDOptionsRows[index]
    if name == "movies" then return installed ~= nil and queueCinematics ~= nil end
    return pending ~= nil and name ~= nil and (switches[name] or animationByArea[name]) ~= nil and isInstalled(name)
        and not blocked(name)
end

local function selectedName()
    return BG2HDOptionsRows[BG2HDOptionsSelection]
end

function options.infoTitle()
    return options.text(selectedName() or tabNames[activeTab])
end

function options.infoText()
    -- The game font has no middle dot or dash: keep separators to plain ASCII.
    if options.isTab(4) then return options.text("animationHelp") end
    local name = selectedName() or tabNames[activeTab]
    return options.text(name .. "Info") or ""
end

-- One line under the title: installation, then the pending state of the switch.
function options.infoState()
    local name = selectedName()
    if not name then return "" end
    if animationByArea[name] then return options.animationStatus(BG2HDOptionsSelection) end
    if not installed and name ~= "decor" then return options.text("unknown") end
    if name == "maps" or name == "mapOpening" or name == "atlases" then return options.installStatus(name) end
    if name == "movies" then
        if contentRequest == "on" or contentRequest == "off" then return options.text("contentPending") end
        local text = options.text(cinematicsChoice and "switchOn" or "switchOff")
        if cinematicsChoice ~= (installed[4300] == true) then text = text .. " - " .. options.text("toApply") end
        return text
    end
    if not switches[name] or not pending then return "" end
    if not isInstalled(name) then return options.text("absent") end
    if blocked(name) then return options.text("requiresSprites") end
    local text = options.text(pending[name] and "switchOn" or "switchOff")
    if name == "decor" then text = options.installStatus("decor") .. " - " .. text end
    if pending[name] ~= initial[name] then text = text .. " - " .. options.text("toApply") end
    return text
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
    for child, parent in pairs(requires) do
        if parent == name then
            -- Remember the dependent choice so re-enabling the parent restores it.
            if pending[name] then pending[child] = remembered[child] == true
            else remembered[child], pending[child] = pending[child], false end
        end
    end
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
        if (animationByArea[name] ~= nil) == options.isTab(4) and active ~= initial[name] then return true end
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
    local animationsTab = options.isTab(4)
    for name, active in pairs(pending) do
        local animation = animationByArea[name]
        if (animation ~= nil) == animationsTab and active ~= initial[name] then
            if animation then changes[animation.flag] = active
            else
                for _, flag in ipairs(switches[name].flags) do changes[flag] = active end
            end
        end
    end
    if not animationsTab and initial.sprites and not pending.sprites then changes[legacySprites] = false end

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
    local saved = readSettings(updated)
    for name in pairs(pending) do
        if (animationByArea[name] ~= nil) == animationsTab or pending[name] == initial[name] then
            pending[name] = saved[name]
        end
    end
    initial = saved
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
            menuName = tabMenu, font = localeFonts[currentLocale()] or style.font, point = style.point, color = 0xFFFFFF,
            text = options.text("openOptions"), action = options.open,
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
    rememberFont(button)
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

local function alignSelectorFooter()
    local menu = EEex_Menu_Find("START")
    if not menu then return end
    local positions = {
        GUIOSTUL = { from = {178, 714, 234, 46}, to = {175, 711, 237, 46} },
        GUIOSTUM = { from = {416, 714, 206, 44}, to = {417, 711, 203, 46} },
        GUIOSTUR = { from = {628, 714, 234, 42}, to = {625, 711, 236, 46} },
    }
    local buttons = {}
    local item = menu.items
    while item do
        if item.type == uiItemType.ITEM_BUTTON then
            local resource = EEex_Menu_GetItemVariant(item.bam.resref)
            local position = type(resource) == "string" and positions[resource:upper()]
            local area = item.area
            if position and area.x == position.from[1] and area.y == position.from[2]
                and area.w == position.from[3] and area.h == position.from[4] then
                resource = resource:upper()
                if buttons[resource] then return end
                buttons[resource] = item
            end
        end
        item = item.next
    end
    -- Apply the three offsets together when START still has its stock layout.
    for resource in pairs(positions) do
        if not buttons[resource] then return end
    end
    for resource, button in pairs(buttons) do
        local area = button.area
        local target = positions[resource].to
        area.x, area.y, area.w, area.h = target[1], target[2], target[3], target[4]
        button.bam.scaletoclip = 1
    end
end

EEex_Menu_AddAfterMainFileLoadedListener(function()
    uiStrings.BG2HD_Options_Tab = "BG2 HD"
    EEex_Menu_LoadFile("BG2HDOPT")
    localizedFontFields = {}
    local menu = EEex_Menu_Find(menuName)
    local item = menu and menu.items
    while item do
        if item.type == uiItemType.ITEM_LIST then
            -- In both option lists, only the first column contains text.
            local label = item.list.columns.items
            while label do
                rememberFont(label)
                label = label.next
            end
        else
            rememberFont(item)
        end
        item = item.next
    end
    addButton("START_OPTIONS", -24, false)
    addButton("ESC_MENU", 0, true)
    refreshLocalizedLabels()
    alignSelectorFooter()
end)
if EEex_Menu_AddAfterMainFileReloadedListener and publishLocation then
    EEex_Menu_AddAfterMainFileReloadedListener(ensureLocationSampler)
end
