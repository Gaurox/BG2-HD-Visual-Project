local original = EEex_UncapFPS_LuaHook_CheckKeyboardScroll
local layout, viewport, queue = nil, nil, {}
local failed = false

local function pointer(resource)
    return resource and EEex_UDToPtr(resource) or 0
end

local function resourceName(address)
    local name = address ~= 0 and EEex_Read64(address + 0x08) or 0
    return name ~= 0 and EEex_ReadString(name):upper() or ""
end

local function setName(address)
    -- CInfTileSet starts with the dry and wet CResTileSet pointers.
    return resourceName(address ~= 0 and EEex_Read64(address) or 0)
end

local function usesSameRainTiles(address)
    if address == 0 then return false end
    local dry, wet = EEex_Read64(address), EEex_Read64(address + 0x08)
    return dry ~= 0 and (wet == 0 or wet == dry)
end

local function exchange(sets, slot, first, second)
    sets:set(0, second)
    local ok, err = pcall(sets.set, sets, slot, first)
    if not ok then
        sets:set(0, first)
        error(err)
    end
end

local function clearQueue()
    viewport, queue = nil, {}
end

local function prepareReturn(data, world)
    local view, rect = world.m_ptOriginalView, world.m_rOriginalViewPort
    local x, y = view.x, view.y
    local w, h = rect.right - rect.left, rect.bottom - rect.top
    if w <= 0 or h <= 0 then return end
    if not viewport then
        viewport = {x, y, w, h}
    elseif x ~= viewport[1] or y ~= viewport[2] or w ~= viewport[3] or h ~= viewport[4] then
        viewport = {x, y, w, h}
        local seen = {}
        queue = {}
        for row = math.max(0, math.floor((y-h/2)/64)-1), math.min(data.h-1, math.floor((y+h/2)/64)+1) do
            for col = math.max(0, math.floor((x-w/2)/64)-1), math.min(data.w-1, math.floor((x+w/2)/64)+1) do
                local offset = (row * data.w + col) * 4 + 1
                local group = tonumber(data.grid:sub(offset, offset+3), 16)
                for _, page in ipairs(data.groups[group]) do
                    if not seen[page] then
                        seen[page] = true
                        queue[#queue+1] = page
                    end
                end
            end
        end
    end
    while #queue > 0 do
        local name = string.format("%s%02d", data.prefix, table.remove(queue))
        local pvr = EEex_Resource_Fetch(name, "PVRZ")
        if pointer(pvr) ~= 0 and EEex_Read32(pointer(pvr) + 0x58) <= 0 then
            pvr:Demand()
            return
        end
    end
end

local function tick()
    local area = EEex_Area_GetVisible()
    if not area then
        layout = nil
        clearQueue()
        return
    end
    local areaId, wedId = pointer(area), pointer(area.m_pResWED)
    if not layout or layout.area ~= areaId or layout.wed ~= wedId then
        local name = resourceName(wedId)
        local data = terrain[name]
        local hd = data and data.hd or name
        if data then data.prefix = hd:sub(1, 1) .. hd:sub(3) end
        layout = {area=areaId, wed=wedId, data=data, name=name, hd=hd}
        clearQueue()
    end
    local data = layout.data
    if not data then return end

    local infinity = area.m_cInfinity
    local chitin = EngineGlobals.g_pBaldurChitin
    local world, active = chitin.m_pEngineWorld, pointer(chitin.pActiveEngine)
    local onMap, onWorld = active == pointer(chitin.m_pEngineMap), active == pointer(world)
    local zoom = world.m_bAutoZooming
    local zooming = zoom == true or type(zoom) == "number" and zoom ~= 0
    -- A first map frame with no zoom gives no preparation window on return.
    local dry = infinity.nCurrentRainLevel == 0 and infinity.nNextRainLevel == 0
    local wasVanilla = layout.vanilla or false
    if not data.detached then
        local sets = infinity.pTileSets
        local first, second = sets:get(0), sets:get(data.slot)
        local a, b = pointer(first), pointer(second)
        if layout.first ~= a or layout.second ~= b then
            local aName, bName = setName(a), setName(b)
            wasVanilla = aName == data.alias and bName == layout.hd
            if not wasVanilla and (aName ~= layout.hd or bName ~= data.alias) then
                clearQueue()
                return
            end
        end
        local weatherCompatible = dry or data.rain and usesSameRainTiles(a) and usesSameRainTiles(b)
        local swap = weatherCompatible and
            ((onMap and (wasVanilla or zooming)) or (onWorld and wasVanilla and zooming))
        if wasVanilla ~= swap then
            exchange(sets, data.slot, first, second)
            a, b = b, a
        end
        layout.first, layout.second, layout.vanilla = a, b, swap
    else
        -- The renderer substitutes the receiver only inside the base tile draw.
        layout.vanilla = (dry or data.rain) and
            ((onMap and (wasVanilla or zooming)) or (onWorld and wasVanilla and zooming))
    end
    if not layout.vanilla then
        clearQueue()
        return
    end

    if not layout.preloadFailed then
        local ok, err = pcall(prepareReturn, data, world)
        if not ok then
            layout.preloadFailed = true
            clearQueue()
            print("[BG2HD map] HD preparation disabled for " .. layout.name .. ": " .. tostring(err))
        end
    end
end

function EEex_UncapFPS_LuaHook_CheckKeyboardScroll(...)
    if not failed then
        local ok, err = pcall(tick)
        if not ok then
            -- Restore only through the currently live slots and our exact pointer pair.
            pcall(function()
                local area = EEex_Area_GetVisible()
                if layout and layout.vanilla and not layout.data.detached and pointer(area) == layout.area
                    and pointer(area.m_pResWED) == layout.wed then
                    local sets = area.m_cInfinity.pTileSets
                    local first, second = sets:get(0), sets:get(layout.data.slot)
                    if pointer(first) == layout.first and pointer(second) == layout.second then
                        exchange(sets, layout.data.slot, first, second)
                    end
                end
            end)
            failed = true
            print("[BG2HD map] Terrain switch disabled: " .. tostring(err))
        end
    end
    return original(...)
end
