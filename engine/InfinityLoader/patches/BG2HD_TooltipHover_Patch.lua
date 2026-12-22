-- BG2EE 2.7.3.0 / EEex 1.2.0. Load in place of EEex's uiDrawMenuStack override.
-- Preserve the native menu drawing and defer ordinary tooltip display until
-- the same rendered tooltip has been under the pointer for the configured time.
(function()
    local base = EEex_GetImageBase()
    local draw = EEex_Label("Hook-uiDrawMenuStack()-FirstInstruction")
    local handle = EEex_TryLabel("uiHandleTooltip")
    local tooltip = EEex_TryLabel("tooltip")
    local fingerDown = EEex_TryLabel("fingerDown")
    local menuStack = EEex_TryLabel("menuStack")
    local menuCount = EEex_TryLabel("nextStackMenuIdx")

    local function matches(address, hex)
        for byte in hex:gmatch("%x%x") do
            if EEex_ReadU8(address) ~= tonumber(byte, 16) then return false end
            address = address + 1
        end
        return true
    end

    local probe = draw + 0x62
    local drawMenus = draw + 0xA6
    if draw ~= base + 0x3D8070 or handle ~= base + 0x3D8C60
        or tooltip ~= base + 0x717AF0 or fingerDown ~= base + 0x717B33
        or menuStack ~= base + 0x716E30 or menuCount ~= base + 0x717630
        or not matches(draw, "4883EC38803D")
        or not matches(probe, "448B801C7D00008B0539FA33008BD0FFC089052FFA3300413BD07628488B819010000083B81C7D0000637418E89D20040085C07408381D26FA33007407C605E2F9330001")
        or not matches(handle, "48895C2408574881EC90000000") then
        print("[BG2HD Tooltip] Unsupported native layout; using EEex's original hook")
        EEex_JITAt(draw, {"jmp #L(EEex::Override_uiDrawMenuStack)"})
        return
    end

    local hover
    local tabPressedAt
    local loggedShows = 0
    local clock = EEex.GetMicroseconds

    local function hideTooltip()
        EEex_WriteU8(tooltip + 0x08, 0)
        EEex_WritePtr(tooltip + 0x10, 0)
    end

    EEex_Key_AddPressedListener(function(key)
        if key == 9 then tabPressedAt = clock() end
    end)

    function BG2HD_TooltipHover_BeforeHandle()
        local now = clock()
        local chitin = EngineGlobals.g_pBaldurChitin
        local game = chitin and chitin.m_pObjectGame
        local delay = game and game.m_options.m_toolTips
        local textPointer = EEex_ReadPtr(tooltip + 0x10)
        local tab = EEex_Key_IsDown(9) or (tabPressedAt and now - tabPressedAt <= 100000)
        tabPressedAt = nil

        if not delay or delay == 99 or not textPointer or textPointer == 0 then
            hover = nil
            hideTooltip()
            return
        end

        if EEex_ReadU8(textPointer) == 0 then
            hover = nil
            hideTooltip()
            return
        end

        local count = EEex_Read32(menuCount)
        local topMenu = count > 0 and count <= 256 and EEex_ReadPtr(menuStack + (count - 1) * 8) or 0
        local x = EEex_Read32(tooltip + 0x18)
        local y = EEex_Read32(tooltip + 0x1C)
        local w = EEex_Read32(tooltip + 0x20)
        local h = EEex_Read32(tooltip + 0x24)

        if not hover or hover.x ~= x or hover.y ~= y
            or hover.w ~= w or hover.h ~= h or hover.topMenu ~= topMenu
            or hover.count ~= count or now - hover.lastAt > 250000 then
            hover = {x = x, y = y, w = w, h = h, topMenu = topMenu,
                count = count, since = now, lastAt = now, visible = false, forced = false}
        end
        hover.lastAt = now
        if tab then hover.forced = true end

        local elapsed = now - hover.since
        local target = delay * 1000000 / 30
        if not hover.forced and elapsed < target then
            hover.visible = false
            hideTooltip()
            return
        end

        if hover.visible then
            -- The same tooltip may be returned through a different string pointer.
            -- Keep the native one-shot tooltip sound stable for that hover.
            if EEex_ReadPtr(tooltip + 0x30) == hover.lastPointer then
                EEex_WritePtr(tooltip + 0x30, textPointer)
            end
        elseif loggedShows < 24 then
            loggedShows = loggedShows + 1
            print(string.format("[BG2HD Tooltip] shown: %.1f ms / %.1f ms, Tab=%s",
                elapsed / 1000, target / 1000, tostring(hover.forced)))
        end
        hover.visible = true
        hover.lastPointer = textPointer
        EEex_WriteU8(tooltip + 0x08, 1)
    end

    -- uiDrawMenuStack has already passed its hidden/wait-to-render checks at
    -- this point. Let native drawItem resolve the current tooltip every frame;
    -- uiHandleTooltip performs the ordinary tooltip draw only after our filter.
    -- RAX is the current CInfGame and RCX the CBaldurChitin at this instruction.
    EEex_JITNearAsLabel("BG2HD_TooltipHover_Probe", {[[
        mov r8d, dword ptr ds:[rax+7D1Ch]
        mov rax, #L(tooltip)
        mov byte ptr ds:[rax+8], 0
        mov qword ptr ds:[rax+10h], 0
        mov dword ptr ds:[rax+28h], -1
        cmp r8d, 63h
        je done
        cmp dword ptr ds:[rcx+1D4h], 0
        je enable
        mov rdx, #L(fingerDown)
        cmp byte ptr ds:[rdx], 0
        je done
        enable:
        mov byte ptr ds:[rax+8], 1
        done:
        jmp short ]], drawMenus, "#ENDL"})

    -- uiHandleTooltip also drains explicit tooltip requests. Only suppress the
    -- ordinary hovered text; retain that native function and its other work.
    EEex_HookBeforeRestoreWithLabels(handle, 0, 5, 5, {
        {"stack_mod", 8},
        {"hook_integrity_watchdog_ignore_registers", {
            EEex_HookIntegrityWatchdogRegister.RAX, EEex_HookIntegrityWatchdogRegister.RCX,
            EEex_HookIntegrityWatchdogRegister.RDX, EEex_HookIntegrityWatchdogRegister.R8,
            EEex_HookIntegrityWatchdogRegister.R9, EEex_HookIntegrityWatchdogRegister.R10,
            EEex_HookIntegrityWatchdogRegister.R11,
        }},
    }, EEex_FlattenTable({
        {[[
            #MAKE_SHADOW_SPACE(32)
        ]]},
        EEex_GenLuaCall("BG2HD_TooltipHover_BeforeHandle"),
        {[[
            jmp done
            call_error:
            mov rax, #L(tooltip)
            mov byte ptr ds:[rax+8], 0
            mov qword ptr ds:[rax+10h], 0
            done:
            #DESTROY_SHADOW_SPACE
        ]]},
    }))

    EEex_JITAt(probe, {[[
        jmp short #L(BG2HD_TooltipHover_Probe)
        nop
        nop
    ]]})
    print("[BG2HD Tooltip] native hover timer installed (30 Hz delay scale)")
end)()
