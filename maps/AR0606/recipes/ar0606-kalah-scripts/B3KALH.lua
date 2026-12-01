local renderLists = {
    "m_lVertSort", "m_lVertSortBack", "m_lVertSortFlight", "m_lVertSortUnder",
    "m_lVertSortAdd", "m_lVertSortBackAdd", "m_lVertSortFlightAdd", "m_lVertSortUnderAdd",
}

local requestedArrivals = {
    {336, 533}, {388, 493}, {441, 456}, {510, 444}, {572, 514}, {536, 555},
}
local plannedArrivals
local destination = "AR0607"

local function loadDestination(game)
    for i = 0, 11 do
        local area = game.m_gameAreas:get(i)
        if area and area.m_resref:get() == destination then return area end
    end
    if not BG2HDCircusLoadArea then
        -- BG2EE 2.7.3.0 CInfGame::LoadArea. Use the same non-visible
        -- arguments as the engine uses to access a remote container.
        local address = EEex_Label("CSearchBitmap::GetNearestOpenSquare") - 0x24CB00 + 0x27EBD0
        -- The renderer detours the entry. Validate the intact prologue tail.
        assert(EEex_Read32(address + 8) == 0x41564155 and EEex_Read16(address + 12) == 0x4857,
            "CInfGame::LoadArea signature differs")
        EEex_JITNearAsLuaFunction("BG2HDCircusLoadArea", {([[
            push rbx
            push rsi
            push rdi
            sub rsp, 0x30
            mov rbx, rcx
            mov edx, 1
            xor r8d, r8d
            call #L(Hardcoded_lua_tointegerx)
            mov rsi, rax
            mov rcx, rbx
            mov edx, 2
            xor r8d, r8d
            call #L(Hardcoded_lua_tointegerx)
            mov rcx, rsi
            mov rdx, rax
            mov r8d, 0xff
            xor r9d, r9d
            mov byte ptr [rsp + 0x20], 0
            mov rax, %s
            call rax
            mov rdx, rax
            mov rcx, rbx
            call #L(Hardcoded_lua_pushinteger)
            mov eax, 1
            add rsp, 0x30
            pop rdi
            pop rsi
            pop rbx
            ret
        ]]):format(EEex_ToHex(address))})
    end
    return EEex_RunWithStackManager({
        {name = "name", struct = "CString", constructor = {args = {destination}}, noDestruct = true},
    }, function(manager)
        local pointer = BG2HDCircusLoadArea(EEex_UDToPtr(game), EEex_UDToPtr(manager:getUD("name")))
        return pointer ~= 0 and EEex_PtrToUD(pointer, "CGameArea") or nil
    end)
end

local function nearestUnclaimed(area, x, y, claimed)
    for radius = 0, 8 do
        for dy = -radius, radius do
            for dx = -radius, radius do
                if math.max(math.abs(dx), math.abs(dy)) == radius then
                    local openX, openY = area:getNearestOpenPosition(x + dx * 16, y + dy * 12, false)
                    if openX >= 0 and openY >= 0 then
                        local key = openX .. "," .. openY
                        if not claimed[key] then
                            claimed[key] = true
                            return openX + 8, openY + 6
                        end
                    end
                end
            end
        end
    end
end

function BG2HDCircusPlan()
    local source = EEex_Area_GetVisible()
    if not source or source.m_resref:get() ~= "AR0606" then return end
    local game = EEex_EngineGlobal_CBaldurChitin.m_pObjectGame
    local ok, area = pcall(loadDestination, game)
    if not ok or not area then
        print("BG2HD circus destination planning fallback: " .. tostring(area))
        area = nil
    else
        print("BG2HD circus destination planning: native AR0607 navigation")
    end
    plannedArrivals = {}
    local claimed = {}
    for slot, point in ipairs(requestedArrivals) do
        local x, y = math.floor(point[1] / 16) * 16, math.floor(point[2] / 12) * 12
        local resolvedX, resolvedY
        if area and EEex_Sprite_GetInPortrait(slot - 1) then
            local found, px, py = pcall(nearestUnclaimed, area, x, y, claimed)
            if found then
                resolvedX, resolvedY = px, py
            else
                print("BG2HD circus destination slot fallback: " .. tostring(px))
            end
        end
        x, y = resolvedX or x + 8, resolvedY or y + 6
        plannedArrivals[slot] = {x, y}
        source:setVariableInt("HDKX" .. slot, x)
        source:setVariableInt("HDKY" .. slot, y)
    end
    local function plannedActor(name, destinationFlag)
        local id = source.m_namedCreatures:getInt(name)
        if (not area or area:getVariableInt(destinationFlag) == 0)
            and EEex_GameObject_IsSpriteID(id, false) then
            return id
        end
        return -1
    end
    source:setVariableInt("HDKQUAY", plannedActor("QUAYLEM", "Quaylem"))
    source:setVariableInt("HDKAER", plannedActor("AERIE", "Aerie"))
end

function BG2HDCircusTransfer()
    local actor = EEex_LuaAction_Object
    local queue = EEex_Action_QueueResponseStringOnAIBase
    for slot, point in ipairs(plannedArrivals or requestedArrivals) do
        local target = ('"%s","",[%d.%d],S'):format(destination, point[1], point[2])
        if slot == 1 then
            queue("LeaveAreaLUAPanic(" .. target .. ")", actor)
            queue("LeaveAreaLUA(" .. target .. ")", actor)
        else
            queue(("ActionOverride(Player%d,LeaveAreaLUA(%s))"):format(slot, target), actor)
        end
    end
    queue("MultiPlayerSync()", actor)
    queue('SetMasterArea("AR0700")', actor)
    queue('SetGlobal("teleka","GLOBAL",1)', actor)
    queue("EndCutSceneMode()", actor)
    plannedArrivals = nil
end

function BG2HDCircusVeil(expectedArea)
    local area = EEex_Area_GetVisible()
    if expectedArea ~= "AR0606" or not area or area.m_resref:get() ~= expectedArea then return end

    local transferred = {}
    for slot = 0, 5 do
        local id = EEex_Sprite_GetInPortraitID(slot)
        if id and id >= 0 then transferred[id] = true end
    end
    transferred[area.m_namedCreatures:getInt("KALAHILLUSION")] = true
    transferred[area:getVariableInt("HDKQUAY")] = true
    transferred[area:getVariableInt("HDKAER")] = true

    local sprites = {}
    for _, name in ipairs(renderLists) do
        local list = area[name]
        if list then
            EEex_Utility_IterateCPtrList(list, function(id)
                local object = EEex_GameObject_Get(id)
                if EEex_GameObject_IsSprite(object, true) then sprites[id] = object end
            end)
        end
    end
    for id, sprite in pairs(sprites) do
        -- Area effects survive the cutscene's creature changes.
        local resource = transferred[id] and "B3KVLOOP" or "B3KVDISS"
        local height = transferred[id] and 16 or 28
        local effect = area:createVisualEffect(resource, sprite.m_pos.x, sprite.m_pos.y, {height = height})
        if effect then
            area:setVariableInt("HDKV" .. id, effect.m_id)
        end
    end
end


