-- QA-only EEex listener. Copy as M_QAEXP.lua into the isolated game's override.
-- Call BG2HDQA_Run(token, command) in the debug console; inspect InfinityLoader-startup.log.
local lastToken, nextPoll, pending = nil, 0, nil
local actionSerial = 0
local requested = nil
local q = EEex_Action_QueueResponseStringOnAIBase
local eval = EEex_Trigger_EvalConditionalStringAsAIBase
local function log(message)
    print("BG2HD_EXPRESS " .. message)
end
local function state()
    local a = EEex_Area_GetVisible()
    if not a then return nil end
    local p = EEex_Sprite_GetInPortrait(0)
    if not a or not p then return nil end
    return a.m_resref:get():upper(), p
end
local function report(area, p)
    local get = EEex_GameState_GetGlobalInt
    log(("state area=%s x=%d y=%d party=%d chapter=%d teleka=%d circus=%d"):format(area,
        p.m_pos.x, p.m_pos.y, EEex_Sprite_GetNumCharacters(), get("Chapter"), get("TELEKA"), get("CIRCUSENDED")))
end
local function travel(p, area, x, y)
    for i = 2, 6 do
        if EEex_Sprite_GetInPortrait(i-1) then
            q(('ActionOverride(Player%d,LeaveAreaLUA("%s","",[%d.%d],S))'):format(i, area, x+(i-1)*12, y), p)
        end
    end
    q(('LeaveAreaLUA("%s","",[%d.%d],S)'):format(area,x,y),p)
end
local function allArrived(area)
    for i=0,5 do
        local member=EEex_Sprite_GetInPortrait(i)
        if member and (not member.m_pArea or member.m_pArea.m_resref:get():upper() ~= area) then return false end
    end
    return true
end
local protectedHP = nil
local function equipmentAction(p, item, slot, equip)
    q(('XEquipItem("%s",Myself,%s,%s)'):format(item,slot,equip and "EQUIP" or "UNEQUIP"),p)
end
local function equipmentReport(p)
    local function equipped(item) return tostring(eval(('HasItemEquipedReal("%s",Myself)'):format(item),p)) end
    local bowReady=eval('HasItemSlot(Myself,SLOT_WEAPON2)',p) and eval('HasItem("BOW05",Myself)',p)
    log(("equipment selected=%d armor=%s cloak=%s staff=%s dagger=%s bow=%s bow_ready=%s katana=%s shield=%s arrows_used=%s"):format(
        p.m_equipment.m_selectedWeapon,equipped("LEAT01"),equipped("CLCK01"),equipped("STAF01"),equipped("DAGG01"),
        equipped("BOW05"),tostring(bowReady),equipped("SW1H51"),equipped("SHLD08"),tostring(eval('NumItemsLT("AROW04",Myself,20)',p))))
end
local function deflectionCharges(caster)
    local charges=nil
    EEex_Utility_IterateCPtrList(caster.m_timedEffectList,function(effect)
        if effect.m_effectId==201 and effect.m_sourceRes:get():upper()=="SPWI618" then
            charges=math.min(charges or effect.m_effectAmount,effect.m_effectAmount)
        end
    end)
    return charges or 0
end
local function protectionReport(caster)
    local hp=caster.m_baseStats.m_hitPoints
    log(("protection globe=%s deflection=%d charges=%d hp=%d no_drop=%s"):format(
        tostring(eval('ImmuneToSpellLevel(Myself,1)',caster)),EEex_Sprite_GetStat(caster,116),deflectionCharges(caster),hp,tostring(protectedHP==nil or hp>=protectedHP)))
end
local function tick()
    local now = Infinity_GetClockTicks()
    if now < nextPoll then return end
    nextPoll = now + 100
    local area, p = state()
    if not area then return end
    if pending then
        if pending.check and pending.check() then
            log("done "..pending.token); pending=nil
        elseif pending.global and EEex_GameState_GetGlobalInt(pending.global)>0 then
            log("done "..pending.token); pending=nil
        elseif pending.actor and eval(('Global("BG2HDQA_DONE","LOCALS",%d)'):format(pending.serial),pending.actor) then
            log("done "..pending.token); pending=nil
        elseif pending.area and area == pending.area and allArrived(area) then
            log("arrived "..pending.token.." "..area); report(area,p); pending=nil
        elseif now >= pending.deadline then
            log("timeout "..pending.token.." expected="..(pending.area or "action").." actual="..area); pending=nil
        else return end
    end
    if not requested then return end
    local token, command = requested.token, requested.command
    requested = nil
    if not token or token == lastToken then return end
    lastToken = token
    log("command "..token.." "..command.." area="..area)
    local destination, x, y
    local actor = p
    if command == "state" then report(area,p)
    elseif command == "docks" then destination,x,y="AR0300",4000,2850
    elseif command == "arena" then destination,x,y="AR1100",1900,1300
    elseif command == "arnise" then destination,x,y="AR1300",3350,2460
    elseif command == "oilroom" then destination,x,y="AR0413",975,1121
    elseif command == "traproom" then destination,x,y="AR1504",700,320
    elseif command == "carston" then destination,x,y="AR3017",3284,2036
    elseif command == "capsules" then destination,x,y="AR3021",420,1085 -- away from both capsules: a body in the way blocks OpenDoor
    elseif command == "circus" and EEex_GameState_GetGlobalInt("TELEKA") == 0 then destination,x,y="AR0606",440,520
    elseif command == "exit" and area == "AR0607" and EEex_Sprite_GetNumCharacters()==3 and EEex_GameState_GetGlobalInt("CIRCUSENDED")>0 then destination,x,y="AR0700",3000,1614
    elseif command == "night" and area == "AR0300" then q("DayNight(NIGHT)",p); q("Weather(RAIN)",p); q("MoveViewPoint([4328.3039],INSTANT)",p)
    elseif command == "day" and area == "AR0300" then q("Weather(NOWEATHER)",p); q("DayNight(NOON)",p)
    elseif command == "bridgeview" and area == "AR1300" then q("Explore()",p); q("MoveViewPoint([3104.2240],INSTANT)",p)
    elseif command == "bridgetoggle" and area == "AR1300" then
        local opened=eval('OpenState("Bridge01",TRUE)',p)
        log("bridge requested "..(opened and "close" or "open"))
        q(opened and 'CloseDoor("Bridge01")' or 'OpenDoor("Bridge01")',p)
    elseif command == "oilview" and area == "AR0413" then q("Explore()",p); q("MoveViewPoint([864.1000],INSTANT)",p)
    elseif command == "trapview" and area == "AR1504" then
        q("Explore()",p); q("MoveViewPoint([422.308],INSTANT)",p)
    elseif command == "trapfire" and area == "AR1504" then
        -- Expired native area timer triggers the stock wall cycle immediately.
        q('SetGlobal("CrushingTrap","AR1504",1)',p)
    elseif command == "glassview" and area == "AR3017" then
        q("Explore()",p); q("MoveViewPoint([3296.2080],INSTANT)",p)
    elseif command == "glassbreak" and area == "AR3017" then
        q('CloseDoor("Glass01")',p)
    elseif command == "capsuleview" and area == "AR3021" then
        q("Explore()",p); q("MoveViewPoint([512.928],INSTANT)",p)
    elseif command == "capsuleopen" and area == "AR3021" then
        q('Unlock("Egg01")',p); q('Unlock("Egg02")',p)
        q('OpenDoor("Egg01")',p); q('OpenDoor("Egg02")',p)
        -- Both doors do not always open on the same script pass.
        -- A passer-by blocks one for good: ask again for whichever is still closed.
        local again=now+2000
        pending={token=token,check=function()
            local closed={}
            for _, egg in ipairs({"Egg01","Egg02"}) do
                if not eval(('OpenState("%s",TRUE)'):format(egg),p) then closed[#closed+1]=egg end
            end
            local tick=Infinity_GetClockTicks()
            if #closed>0 and tick>=again then
                again=tick+2000; log("capsule retry "..table.concat(closed," "))
                for _, egg in ipairs(closed) do q(('OpenDoor("%s")'):format(egg),p) end
            end
            return #closed==0
        end,deadline=now+20000}
    elseif command == "capsulecheck" and area == "AR3021" then
        log("capsules first="..tostring(eval('OpenState("Egg01",TRUE)',p)).." second="..tostring(eval('OpenState("Egg02",TRUE)',p)))
    elseif command == "gear" and area == "AR1100" then
        for _, name in ipairs({"SW1H51","SHLD08","HELM01"}) do q(('CreateItem("%s",1,0,0)'):format(name),p) end
        q("MoveViewPoint([1930.1300],INSTANT)",p)
    elseif command == "ogre" and area == "AR1100" then
        q(('CreateCreature("OGRE01",[%d.%d],0)'):format(p.m_pos.x+100,p.m_pos.y),p)
    elseif command == "equip" and area == "AR1100" then
        -- Only for the empty weapon and shield slots of the dedicated two-member seed.
        q('FillSlot(SLOT_WEAPON)',p); q('FillSlot(SLOT_SHIELD)',p); q('SelectWeaponAbility(SLOT_WEAPON,0)',p)
        q('DropItem("HELM01",[-1.-1])',p)
    elseif command == "pickup" and area == "AR1100" then
        q('PickUpItem("HELM01")',p)
    elseif command == "gearcheck" and area == "AR1100" then
        log("gear weapon="..tostring(eval('HasItemEquipedReal("SW1H51",Myself)',p))
            .." shield="..tostring(eval('HasItemEquipedReal("SHLD08",Myself)',p))
            .." helmet="..tostring(eval('HasItem("HELM01",Myself)',p)))
    elseif command == "cast" and area == "AR1100" and eval("See([ENEMY])",p) then
        local caster = EEex_Sprite_GetInPortrait(1) or p
        actor = caster
        -- Tougher enemies flee: party AI would chase them and drop the queued commands of the next steps.
        for _,sprite in ipairs({p,caster}) do
            for _,level in ipairs({"OVERRIDE","CLASS","RACE","GENERAL","DEFAULT"}) do q(('ChangeAIScript("",%s)'):format(level),sprite) end
        end
        q('ForceSpellRES("SPWI408",Myself)',caster); q('ForceSpellRES("SPWI112",NearestEnemyOf(Myself))',caster)
    elseif command == "equipmentsetup" and area == "AR1100" then
        q('JumpToPoint([1900.1450])',p); q('MoveViewPoint([1930.1400],INSTANT)',p)
        for _, name in ipairs({"LEAT01","CLCK01","STAF01","DAGG01","BOW05"}) do q(('CreateItem("%s",1,0,0)'):format(name),p) end
        q('CreateItem("AROW04",20,0,0)',p)
        equipmentAction(p,"LEAT01","SLOT_ARMOR",true); equipmentAction(p,"CLCK01","SLOT_CLOAK",true)
    elseif command == "equipmentstaff" and area == "AR1100" then
        equipmentAction(p,"SHLD08","SLOT_SHIELD",false)
        equipmentAction(p,"STAF01","SLOT_WEAPON1",true); q('SelectWeaponAbility(SLOT_WEAPON1,0)',p)
    elseif command == "equipmentdual" and area == "AR1100" then
        q('SelectWeaponAbility(SLOT_WEAPON0,0)',p); equipmentAction(p,"DAGG01","SLOT_SHIELD",true)
    elseif command == "equipmentbow" and area == "AR1100" then
        equipmentAction(p,"DAGG01","SLOT_SHIELD",false)
        equipmentAction(p,"BOW05","SLOT_WEAPON2",true); equipmentAction(p,"AROW04","SLOT_AMMO0",true)
        q('SelectWeaponAbility(SLOT_WEAPON2,0)',p)
    elseif command == "equipmenttarget" and area == "AR1100" then
        q(('CreateCreature("RETHUG02",[%d.%d],0)'):format(p.m_pos.x+200,p.m_pos.y+100),p)
        q('ActionOverride("rethug02",ChangeEnemyAlly(Myself,NEUTRAL))',p)
    elseif command == "equipmentshot" and area == "AR1100" and eval('Exists("rethug02")',p) then
        q('AttackOneRound("rethug02")',p)
    elseif command == "equipmentcleanup" and area == "AR1100" then
        if EEex_GameState_GetGlobalInt("SPRITE_IS_DEADrethug02")==0 then
            q('ActionOverride("rethug02",Kill(Myself))',p)
        end
        pending={token=token,global="SPRITE_IS_DEADrethug02",deadline=now+20000}
    elseif command == "equipmentrestore" and area == "AR1100" then
        q('SelectWeaponAbility(SLOT_WEAPON0,0)',p); equipmentAction(p,"SHLD08","SLOT_SHIELD",true)
    elseif command == "equipmentcheck" and area == "AR1100" then equipmentReport(p)
    elseif command == "protectglobe" and area == "AR1100" then
        actor=EEex_Sprite_GetInPortrait(1); protectedHP=actor.m_baseStats.m_hitPoints
        q('ForceSpellRES("SPWI406",Myself)',actor)
        pending={token=token,check=function() return eval('ImmuneToSpellLevel(Myself,1)',actor) end,deadline=now+20000}
    elseif command == "protecthit" and area == "AR1100" then
        local target=EEex_Sprite_GetInPortrait(1)
        protectedHP=target.m_baseStats.m_hitPoints
        local before=deflectionCharges(target)
        q('ForceSpellRES("SPWI112",Player2)',p)
        if before>0 then
            log("protection incoming charges_before="..before)
            pending={token=token,check=function() return deflectionCharges(target)<before end,deadline=now+20000}
        end
    elseif command == "protectthrust" and area == "AR1100" then
        local target=EEex_Sprite_GetInPortrait(1)
        q('ForceSpellRES("SPWI321",Player2)',p)
        pending={token=token,check=function() return not eval('ImmuneToSpellLevel(Myself,1)',target) end,deadline=now+20000}
    elseif command == "protectdeflection" and area == "AR1100" then
        actor=EEex_Sprite_GetInPortrait(1); protectedHP=actor.m_baseStats.m_hitPoints
        q('ForceSpellRES("SPWI618",Myself)',actor)
        pending={token=token,check=function() return EEex_Sprite_GetStat(actor,116)>0 and deflectionCharges(actor)>0 end,deadline=now+20000}
    elseif command == "protectruby" and area == "AR1100" then
        local target=EEex_Sprite_GetInPortrait(1)
        q('ForceSpellRES("SPWI704",Player2)',p)
        pending={token=token,check=function() return EEex_Sprite_GetStat(target,116)==0 and deflectionCharges(target)==0 end,deadline=now+20000}
    elseif command == "protectcheck" and area == "AR1100" then protectionReport(EEex_Sprite_GetInPortrait(1))
    elseif command == "demon" and area == "AR1100" and EEex_GameState_GetGlobalInt("SPRITE_IS_DEADdembal01")==0 then
        q('ActionOverride(NearestEnemyOf(Myself),Kill(Myself))',p) -- a fleeing ogre keeps the caster busy
        q(('CreateCreature("DEMBAL02",[%d.%d],0)'):format(p.m_pos.x+120,p.m_pos.y+100),p)
        q('ActionOverride("dembal01",ChangeEnemyAlly(Myself,NEUTRAL))',p)
    elseif command == "demoncast" and area == "AR1100" and eval('Exists("dembal01")',p) then
        actor=EEex_Sprite_GetInPortrait(1) or p
        q('ForceSpellRES("SPWI211","dembal01")',actor)
        q('ForceSpellRES("SPWI304","dembal01")',actor)
    elseif command == "demonend" and area == "AR1100" and eval('Exists("dembal01")',p) then
        q('ActionOverride("dembal01",Kill(Myself))',p)
        pending={token=token,global="SPRITE_IS_DEADdembal01",deadline=now+20000}
    elseif command == "demoncheck" and area == "AR1100" then
        log("demon dead="..tostring(EEex_GameState_GetGlobalInt("SPRITE_IS_DEADdembal01")>0))
    elseif command == "defeat" and area == "AR0606" and eval('Exists("KalahIllusion")',p) then
        q('ActionOverride("KalahIllusion",Kill(Myself))',p)
        pending={token=token,area="AR0607",deadline=now+60000}
    else log("rejected "..token.." "..command); return end
    if destination then
        travel(p,destination,x,y)
        pending={token=token,area=destination,deadline=now+60000}
    elseif not pending and command ~= "state" and command ~= "gearcheck" and command ~= "demoncheck" and command ~= "equipmentcheck" and command ~= "protectcheck" and command ~= "capsulecheck" then
        actionSerial = actionSerial + 1
        -- Native queue marker: no guessed delay between queued actions.
        q(('SetGlobal("BG2HDQA_DONE","LOCALS",%d)'):format(actionSerial),actor)
        pending={token=token,actor=actor,serial=actionSerial,deadline=now+20000}
    end
    log("queued "..token.." "..command)
end
function BG2HDQA_Run(token, command)
    nextPoll=0
    tick()
    if requested or pending then log("busy "..token); return end
    requested = {token=token,command=command}
    nextPoll=0
    tick()
end
function BG2HDQA_Poll()
    nextPoll=0
    tick()
end
-- F11 steps through the compact route; F12 reports the current state.
local step, serial = 1, 0
local modules = {}
local route = {"docks", "night", "day", "arena", "gear", "equip", "pickup", "gearcheck", "ogre", "cast", "circus", "defeat"}
local function configureModules(names)
    modules={}
    for name in string.gmatch(names or "", "[^,]+") do modules[name]=true end
    route={"docks","night","day"}
    if modules.maps then
        for _, name in ipairs({"arnise","bridgeview","bridgetoggle","bridgetoggle","oilroom","oilview"}) do table.insert(route,name) end
    end
    if modules.events then
        for _, name in ipairs({"traproom","trapview","trapfire","carston","glassview","glassbreak","capsules","capsuleview","capsuleopen","capsulecheck"}) do table.insert(route,name) end
    end
    for _, name in ipairs({"arena","gear","equip","pickup","gearcheck","ogre","cast"}) do table.insert(route,name) end
    if modules.combat then
        for _, name in ipairs({"demon","demoncast","demonend","demoncheck"}) do table.insert(route,name) end
    end
    if modules.equipment then
        for _, name in ipairs({"equipmentsetup","equipmentstaff","equipmentcheck","equipmentdual","equipmentcheck","equipmentbow","equipmentcheck","equipmenttarget","equipmentshot","equipmentcheck","equipmentcleanup","equipmentrestore","equipmentcheck"}) do table.insert(route,name) end
    end
    if modules.protections then
        for _, name in ipairs({"protectglobe","protectcheck","protecthit","protectcheck","protectthrust","protectcheck","protectdeflection","protectcheck","protecthit","protectcheck","protectruby","protectcheck"}) do table.insert(route,name) end
    end
    table.insert(route,"circus"); table.insert(route,"defeat")
end
local advanceKey = EEex_Key_GetFromName("F11")
local statusKey = EEex_Key_GetFromName("F12")
function BG2HDQA_Reset()
    local area = state()
    if area ~= "AR0700" or EEex_GameState_GetGlobalInt("TELEKA") ~= 0 then
        log("reset rejected: checkpoint must be pre-Kalah AR0700"); return
    end
    step, serial, requested, pending, lastToken, nextPoll = 1, 0, nil, nil, nil, 0
    log("route reset")
end
EEex_Key_AddPressedListener(function(key)
    if key ~= advanceKey and key ~= statusKey then return end
    if requested or pending then log("busy hotkey"); return true end
    serial = serial + 1
    if key == statusKey then BG2HDQA_Run("key"..serial,"state")
    elseif route[step] then
        BG2HDQA_Run("key"..serial,route[step]); step = step + 1
    end
    return true
end)
EEex_AIBase_AddScriptingObjectUpdatedListener(function()
    local ok, err=pcall(tick)
    if not ok then log("error "..tostring(err)); nextPoll=math.huge end
end)
log("listener ready")

-- F10 is a QA-only UI pump. Native menu and dialogue APIs, one transition per press.
-- The host checks log acknowledgements instead of guessing menu load durations.
local uiTask, uiStep, saveName = "seed", 1, nil
local uiKey = EEex_Key_GetFromName("F10")
local seedKey = EEex_Key_GetFromName("F9")
local pollKey = EEex_Key_GetFromName("F8")
local titleKey = EEex_Key_GetFromName("F7")
local function menu(name) return Infinity_IsMenuOnStack(name) end
local function uiLog(message) log("ui "..message) end
local function loadNamed(name)
    if not gameSaves or not gameSaves.files then return end
    for _, file in ipairs(gameSaves.files) do
        local filename = file.fileName or ""
        if filename:sub(-#name-1) == "-"..name then
            uiLog("loading "..name)
            loadScreen:LoadGame(filename)
            return
        end
    end
    error("QA save missing: "..name)
end
function BG2HDQA_UI(task, name, selectedModules)
    uiTask, uiStep, saveName = task, 1, name or saveName
    if selectedModules ~= nil then
        configureModules(selectedModules)
        uiLog("modules "..(selectedModules ~= "" and selectedModules or "express"))
    end
    uiLog("task "..task)
end
local function dialogue(area)
    if not menu("WORLD_DIALOG") then return false end
    if not worldScreen:GetInControlOfDialog() then return true end
    local choices = {}
    -- Infinity UI++ puts an empty line first in the list.
    for _, choice in ipairs(worldPlayerDialogChoices or {}) do if choice ~= "" then choices[#choices+1] = choice end end
    if #choices == 0 then
        worldScreen:StepDialog()
    else
        local choice = 1
        if area == "AR0607" then
            if #choices == 4 then choice = 3
            elseif uiStep == 1 then choice=1; uiStep=2
            else choice=2 end
        elseif area == "AR0700" then choice=3 end
        if not choices[choice] then error("Unexpected dialogue choice count: "..#choices) end
        uiLog("dialog "..area.." choice="..choice.."/"..#choices)
        worldScreen:OnDialogReplyClick(choices[choice].marker)
        worldPlayerDialogSelection = 0
    end
    return true
end
local function uiTick()
    local area, p = state()
    -- The host sends Escape only on this report: on the title menu of Infinity UI++ it quits.
    if (uiTask == "seed" or uiTask == "title") and not p then
        local shown = false
        for _, name in ipairs({"START", "START_MAIN", "START_SP", "LOAD", "ESC_MENU"}) do shown = shown or menu(name) end
        if not shown then uiLog("intro") end
    end
    if uiTask == "seed" then
        if menu("LOAD") then loadNamed("Q-PROM-2"); uiTask="seed-wait"
        elseif menu("START_SP") then uiLog("seed-load-menu"); Infinity_PopMenu(); startEngine:OnLoadGameButtonClick()
        elseif menu("START_MAIN") then uiLog("seed-single-player"); startEngine:SetEngineState(1); Infinity_TransitionMenu("START_SP")
        elseif menu("START") and rgGetGameEngine then
            -- Infinity UI++ has one title menu, and Escape there quits: this event stops the intro skip.
            uiLog("seed-single-player"); startEngine:OnSoAButtonClick(true); Infinity_PopMenu(); startEngine:OnLoadGameButtonClick()
        elseif menu("START") then uiLog("seed-soa"); startEngine:OnSoAButtonClick(true); Infinity_PushMenu("START_MAIN")
        elseif menu("ESC_MENU") then
            -- The load list is filtered by campaign: a branch which entered Throne of Bhaal hides the seed.
            uiLog("seed-options"); startEngine:OnSoAButtonClick(false); optionsScreen:LoadGame()
        elseif area and p then uiLog("seed-world"); e:SelectEngine(optionsScreen) end
    elseif uiTask == "seed-wait" then
        -- Loading from an open conversation leaves its panel over the restored save.
        if menu("WORLD_DIALOG") and area == "AR0700" and EEex_Sprite_GetNumCharacters()==2 and EEex_GameState_GetGlobalInt("TELEKA")==0 then
            Infinity_PopMenu("WORLD_DIALOG"); Infinity_PushMenu("WORLD_ACTIONBAR"); uiLog("closed stale WORLD_DIALOG")
        end
        if menu("WORLD_ACTIONBAR") and area == "AR0700" and EEex_Sprite_GetNumCharacters()==2 and EEex_GameState_GetGlobalInt("TELEKA")==0 then
            -- The intro skip can leave a start overlay on the stack, even after the
            -- engine has loaded the save. Clear only these obsolete start menus.
            for _, name in ipairs({"START_MAIN", "START_SP", "START"}) do
                for _=1,3 do
                    if not menu(name) then break end
                    Infinity_PopMenu(name)
                    uiLog("closed stale "..name)
                end
            end
            BG2HDQA_Reset()
            uiLog("seed-ready"); uiTask="idle"
        end
    elseif uiTask == "title" then
        -- From a fresh launch: campaign choice, the three title pages, then character creation.
        -- LeUI numbers its campaign medallions differently (BIGLOGO, TITLE).
        local campaigns = {{"soa", eetState and 2 or 0, "OnSoAButtonClick"}, {"tob", eetState and 3 or 1, "OnToBButtonClick"},
                           {"bp", eetState and 4 or 2, "OnTBPButtonClick"}, {"soa", eetState and 2 or 0, "OnSoAButtonClick"}}
        local campaign = campaigns[math.floor((uiStep+1)/3)]
        if uiStep == 1 and menu("START") then uiLog("title-start"); uiStep=2
        elseif rgGetGameEngine and uiStep >= 2 and uiStep <= 9 then
            -- Infinity UI++ changes the campaign inside its only title menu.
            local pages = {{"soa", "OnSoAButtonClick"}, {"tob", "OnToBButtonClick"}, {"bp", "OnTBPButtonClick"}, {"soa", "OnSoAButtonClick"}}
            local page = pages[math.floor(uiStep/2)]
            if uiStep%2 == 0 then startEngine[page[2]](startEngine, false); uiStep=uiStep+1
            elseif uiStep < 9 then uiLog("title-"..page[1]); uiStep=uiStep+1
            else startEngine:SetEngineState(1); Infinity_TransitionMenu("START_SP"); uiStep=14 end
        elseif uiStep >= 2 and campaign and (uiStep+1)%3 == 0 then
            logoFrame = campaign[2]; startEngine[campaign[3]](startEngine, false); Infinity_PushMenu("START_MAIN"); uiStep=uiStep+1
        elseif uiStep >= 2 and campaign and (uiStep+1)%3 == 1 and menu("START_MAIN") then
            if uiStep == 12 then startEngine:SetEngineState(1); Infinity_TransitionMenu("START_SP"); uiStep=14
            else uiLog("title-"..campaign[1]); uiStep=uiStep+1 end
        elseif uiStep >= 2 and campaign and (uiStep+1)%3 == 2 then
            e:GetObjectGame():SetCampaign(""); startEngine:SetEngineState(3); Infinity_PopMenu(); uiStep=uiStep+1
        elseif uiStep == 14 and menu("START_SP") then uiLog("title-single"); uiStep=15
        elseif uiStep == 15 then Infinity_PopMenu(); startEngine:OnNewGameButtonClick(); uiStep=16
        elseif uiStep == 16 and menu("CHARGEN") then uiLog("title-chargen"); uiStep=17
        elseif uiStep == 17 then createCharScreen:OnMenuButtonClick(); uiStep=18
        elseif uiStep == 18 and (menu("CHARGEN_GENDER") or menu("CHARACTER_PORTRAIT")) then uiLog("title-gender"); uiStep=19
        elseif uiStep == 19 then uiLog("title-ready"); uiTask="idle" end
    elseif uiTask == "inspect" then
        if uiStep == 1 then e:SelectEngine(optionsScreen); uiStep=2
        elseif uiStep == 2 and menu("ESC_MENU") then BG2HDOptions.open(); uiStep=3
        elseif uiStep == 3 and menu("BG2HD_OPTIONS") then uiLog("options-ready"); uiStep=4
        elseif uiStep == 4 then BG2HDOptions.close(); uiStep=5
        elseif uiStep == 5 and menu("ESC_MENU") then e:GetActiveEngine():OnLeftPanelButtonClick(3); uiStep=6
        elseif uiStep == 6 and menu("INVENTORY") then uiLog("inventory-ready"); uiStep=7
        elseif uiStep == 7 then e:GetActiveEngine():OnLeftPanelButtonClick(1); uiStep=8
        elseif uiStep == 8 and menu("AREA_MAP") then uiLog("map-ready"); uiStep=9
        elseif uiStep == 9 then worldMapScreen:StartWorldMap(0); e:SelectEngine(worldMapScreen); uiStep=10
        elseif uiStep == 10 and menu("WORLD_MAP") then uiLog("worldmap-ready"); uiStep=11
        elseif uiStep == 11 then e:GetActiveEngine():OnLeftPanelButtonClick(0); uiStep=12
        elseif uiStep == 12 and menu("WORLD_ACTIONBAR") then
            if modules.ui then e:GetActiveEngine():OnLeftPanelButtonClick(4); uiStep=13
            else uiLog("inspect-ready"); uiTask="circus"; uiStep=1 end
        elseif uiStep == 13 and menu("CHARACTER") then uiLog("record-ready"); uiStep=14
        elseif uiStep == 14 then e:GetActiveEngine():OnLeftPanelButtonClick(0); uiStep=15
        elseif uiStep == 15 and menu("WORLD_ACTIONBAR") then
            local gameObject=EEex_EngineGlobal_CBaldurChitin.m_pObjectGame
            gameObject:UnselectAll(); gameObject:SelectCharacter(EEex_Sprite_GetInPortraitID(1),false); gameObject:SelectToolbar()
            e:GetActiveEngine():OnLeftPanelButtonClick(5); uiStep=16
        elseif uiStep == 16 and menu("MAGE") then uiLog("mage-ready"); uiStep=17
        elseif uiStep == 17 then e:GetActiveEngine():OnLeftPanelButtonClick(0); uiStep=18
        elseif uiStep == 18 and menu("WORLD_ACTIONBAR") then e:GetActiveEngine():OnLeftPanelButtonClick(2); uiStep=19
        elseif uiStep == 19 and menu("JOURNAL") then uiLog("journal-ready"); uiStep=20
        elseif uiStep == 20 then e:GetActiveEngine():OnLeftPanelButtonClick(2); uiStep=21
        elseif uiStep == 21 and not menu("JOURNAL") and menu("WORLD_ACTIONBAR") then
            game:SelectAll(); uiLog("inspect-ready"); uiTask="circus"; uiStep=1
        elseif uiStep == 21 and menu("JOURNAL") then e:GetActiveEngine():OnLeftPanelButtonClick(0)  -- Infinity UI++ has no toggle
        end
    elseif uiTask == "circus" then
        -- Arrival can precede the opening dialogue by several frames. Wait for it
        -- to actually open and close, otherwise the queued kill blocks in dialogue.
        if dialogue(area) then uiStep=2; return end
        if area == "AR0606" and uiStep==2 and not pending then
            BG2HDQA_Run("auto-defeat","defeat"); uiTask="defeat-wait"; uiStep=1
        end
    elseif uiTask == "defeat-wait" then
        -- Additional scripted exchanges can interrupt the queued spell/kill. Finish
        -- those before entering the video, then leave the movie undisturbed.
        if area == "AR0606" then dialogue(area)
        elseif area == "AR0607" then uiTask="recruit"; dialogue(area) end
    elseif uiTask == "recruit" then
        if dialogue(area) then return end
        if area == "AR0607" and EEex_Sprite_GetNumCharacters()==3 and EEex_GameState_GetGlobalInt("CIRCUSENDED")>0 then
            uiLog("recruit-ready"); uiTask="outside"; uiStep=1
        end
    elseif uiTask == "outside" then
        if area == "AR0607" and uiStep==1 and not pending and not menu("WORLD_DIALOG") then
            BG2HDQA_Run("auto-exit","exit"); uiStep=2
            return
        end
        if area == "AR0700" then
            BG2HDQA_Poll()
            -- The guard's dialogue starts after arrival, not on the same frame.
            if dialogue(area) then uiStep=3; return end
            if uiStep==3 and not pending and allArrived(area) and EEex_GameState_GetGlobalInt("CIRCUSENDED")>0 then
                uiLog("outside-ready"); uiTask="save"
            end
        end
    elseif uiTask == "save" then
        if dialogue(area) then return end
        if menu("SAVE") then
            if not gameSaves or not gameSaves.files then return end
            for _, file in ipairs(gameSaves.files) do
                if (file.fileName or ""):sub(-#saveName-1) == "-"..saveName then
                    error("QA save already exists: "..saveName)
                end
            end
            -- LeUI lists the new slot first: a slot number out of range closes the game.
            saveScreen:SaveGame(eetState and gameSaves.files[1].slotIndex or #gameSaves.files,saveName)
            uiTask="saved"
        elseif menu("ESC_MENU") then optionsScreen:SaveGame(0)
        elseif menu("WORLD_ACTIONBAR") then e:SelectEngine(optionsScreen) end
    elseif uiTask == "saved" then
        if dialogue(area) then return end
        if menu("WORLD_ACTIONBAR") and not menu("SAVE") then uiLog("save-ready"); uiTask="reload" end
    elseif uiTask == "reload" then
        if dialogue(area) then return end
        if menu("LOAD") then loadNamed(saveName); uiTask="reload-wait"
        elseif menu("ESC_MENU") then optionsScreen:LoadGame()
        elseif menu("WORLD_ACTIONBAR") then e:SelectEngine(optionsScreen) end
    elseif uiTask == "reload-wait" then
        if menu("WORLD_ACTIONBAR") and area == "AR0700" and EEex_Sprite_GetNumCharacters()==3 and EEex_GameState_GetGlobalInt("TELEKA")==1 then
            report(area,p); uiLog("reload-ready"); uiTask="idle"
        end
    end
end
EEex_Key_AddPressedListener(function(key)
    if key == pollKey then
        if menu("CHAPTER") and chapterScreen:IsDoneButtonClickable() then
            uiLog("chapter-skipped"); chapterScreen:OnDoneButtonClick()
        else BG2HDQA_Poll() end
        return true
    end
    if key == seedKey then BG2HDQA_UI("seed"); return true end
    if key == titleKey then BG2HDQA_UI("title"); return true end
    if key ~= uiKey then return end
    local ok, err=pcall(uiTick)
    if not ok then uiLog("error "..tostring(err)); uiTask="idle" end
    return true
end)

-- Shared primitives for M_QAEXT.lua (compat-branches-r3.lua).
BG2HDQA = {
    travel = travel, allArrived = allArrived, uiTick = uiTick,
    seed = function() requested, pending = nil, nil; BG2HDQA_UI("seed") end,
    seedReady = function() return uiTask == "idle" end,
}
