-- Prototype prive mesure sur AR0700 et AR1000, avec un WED possedant un second terrain en position 2.
local original = EEex_UncapFPS_LuaHook_CheckKeyboardScroll
local lastArea, mapBank, failed, sampled = nil, false, false, nil
local events = 0
local function log(message)
    events = events + 1
    if not io or not io.open then
        Infinity_SetINIValue('TerrainBankAudit', 'Event'..events, tostring(EEex_Utility_GetMicroseconds())..' '..message)
        return
    end
    local f = assert(io.open("audit-map-bank.log", "a"))
    f:write(tostring(EEex_Utility_GetMicroseconds()), " ", message, "\n")
    f:close()
end
local function toggle()
    local area = EEex_Area_GetVisible()
    if not area then return end
    local ref = area.m_resref:get()
    if ref ~= "AR0700" and ref ~= "AR1000" then return end
    local chitin = EngineGlobals.g_pBaldurChitin
    local isMap = EEex_UDToPtr(chitin.pActiveEngine) == EEex_UDToPtr(chitin.m_pEngineMap)
    local zoom = chitin.m_pEngineWorld.m_bAutoZooming
    local inZoom = zoom == true or type(zoom) == "number" and zoom ~= 0
    local state = tostring(isMap).."/"..tostring(zoom)
    local sets = area.m_cInfinity.pTileSets
    local areaID = EEex_UDToPtr(area)
    if areaID ~= lastArea then
        lastArea, mapBank = areaID, false
        log(ref.." init "..tostring(sets:get(0)).." "..tostring(sets:get(2)))
    end
    if sampled ~= state then log(ref.." state "..state) sampled = state end
    local desired = isMap or (mapBank and inZoom)
    if desired == mapBank then return end
    local a,b = sets:get(0),sets:get(2)
    if a == nil or b == nil then error("Empty bank slot") end
    sets:set(0,b)
    sets:set(2,a)
    assert(EEex_UDToPtr(sets:get(0))==EEex_UDToPtr(b) and EEex_UDToPtr(sets:get(2))==EEex_UDToPtr(a))
    mapBank = desired
    log(ref..(desired and " vanilla" or " HD").." "..state)
end
function EEex_UncapFPS_LuaHook_CheckKeyboardScroll(...)
    if not failed then
        local ok,msg=pcall(toggle)
        if not ok then failed=true log("ERROR "..tostring(msg)) end
    end
    return original(...)
end
