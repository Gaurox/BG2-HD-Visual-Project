-- QA-only destructive branches. Copy as M_QAEXT.lua beside M_QAEXP.lua in the isolated game.
-- Every branch reloads the seed, then runs a flat list of steps. F6 pumps, F5 confirms a
-- renderer marker requested by a `media` step or the end of a capture. No step advances on elapsed time alone.
local Q = EEex_Action_QueueResponseStringOnAIBase
local eval = EEex_Trigger_EvalConditionalStringAsAIBase
local global = EEex_GameState_GetGlobalInt
local function log(message) print("BG2HD_BRANCH " .. message) end
local function menu(name) return Infinity_IsMenuOnStack(name) end
local function chitin() return EEex_EngineGlobal_CBaldurChitin end
local function player(index) return EEex_Sprite_GetInPortrait((index or 1) - 1) end
local function area()
    local visible = EEex_Area_GetVisible()
    return visible and visible.m_resref:get():upper() or nil
end
local function cond(text, actor)
    actor = actor or player(1)
    return actor ~= nil and eval(text, actor)
end
-- The HUD is back, nobody talks and no cutscene owns the party.
local function calm()
    return area() ~= nil and menu("WORLD_ACTIONBAR") and not menu("WORLD_DIALOG")
        and chitin().m_pObjectGame.m_gameSave.m_cutScene == 0
end

BG2HDQA_Branches = BG2HDQA_Branches or {}
local S = {}
BG2HDQA_Steps = S

-- Steps --------------------------------------------------------------------
function S.wait(label, done, limit) return {label=label, done=done, limit=limit or 20} end
function S.calm(limit) return S.wait("calm", calm, limit or 40) end
function S.var(name, scope, value, limit)
    return S.wait(name.."="..value, function() return cond(('Global("%s","%s",%d)'):format(name,scope,value)) end, limit)
end
function S.check(label, test)
    return {label="check "..label, limit=1, start=function()
        local ok, detail = test()
        log("check "..label.." "..(ok and "OK" or "BAD")..(detail and " "..detail or ""))
        if not ok then error("check "..label..(detail and " "..detail or "")) end
    end}
end
-- Fire actions without waiting: for actions which start a dialogue, cutscene or transition.
function S.fire(label, actions, index)
    return {label=label, start=function()
        for _, action in ipairs(actions) do Q(action, player(index)) end
    end}
end
-- Fire actions and wait until the engine has consumed the whole queue.
local marker = 0
function S.act(label, actions, index)
    local serial
    return {label=label, limit=20, start=function()
        marker = marker + 1; serial = marker
        for _, action in ipairs(actions) do Q(action, player(index)) end
        Q(('SetGlobal("BG2HDQA_BRANCH","LOCALS",%d)'):format(serial), player(index))
    end, done=function() return cond(('Global("BG2HDQA_BRANCH","LOCALS",%d)'):format(serial), player(index)) end}
end
-- End a fight: a party held by the reinforced ambush of SCS ignores every queued travel.
function S.clear(x, y)
    local tries = 0
    return {label="clear", limit=30, done=function()
        tries = tries + 1
        local foes = EEex_Area_GetAllOfTypeStringInRange(EEex_Area_GetVisible(), x, y, "[ENEMY]", 1200, false, nil, nil)
        for _, foe in ipairs(foes) do
            Q("Kill(Myself)", foe)
            -- Some mod scripts clear their own queue: then kill by effect (opcode 13).
            if tries > 60 then EEex_GameObject_ApplyEffect(foe, {effectID=13, dwFlags=4, durationType=1, sourceID=foe.m_id, sourceTarget=foe.m_id}) end
        end
        for i = 1, 6 do
            local p = player(i)
            if p then EEex_GameObject_ApplyEffect(p, {effectID=162, durationType=1, sourceID=p.m_id, sourceTarget=p.m_id}) end
        end
        return #foes == 0
    end}
end
function S.view(x, y) return S.act("view", {"Explore()", ("MoveViewPoint([%d.%d],INSTANT)"):format(x,y)}) end
-- Local move of the whole party. LeaveAreaLUA to the current area resets the camera.
function S.jump(x, y)
    return {label="jump", limit=10, start=function()
        for i = 1, 6 do if player(i) then Q(("JumpToPoint([%d.%d])"):format(x+(i-1)*24, y), player(i)) end end
    end, done=function()
        local p = player(1); return math.abs(p.m_pos.x-x) < 120 and math.abs(p.m_pos.y-y) < 120
    end}
end
function S.travel(destination, x, y)
    return {label="travel "..destination, limit=45, start=function()
        BG2HDQA.travel(player(1), destination, x, y)
    end, done=function() return area() == destination and BG2HDQA.allArrived(destination) end}
end
function S.arrive(destination, limit)
    return S.wait("arrive "..destination, function() return area() == destination and BG2HDQA.allArrived(destination) end, limit or 45)
end
-- The scene is held until the host has taken (or skipped) the capture.
function S.shot(name)
    return {label="shot "..name, limit=10, start=function()
        BG2HDQA_MediaSeen=false; log("shot "..name)
    end, done=function() return BG2HDQA_MediaSeen end}
end
function S.center() return S.act("center", {"MoveViewObject(Myself,INSTANT)"}) end
-- The host watches the renderer log from the beginning of the step list segment `since`.
function S.mark() return {label="mark", start=function() log("mark") end} end
function S.media(text, limit)
    return {label="media "..text, media=true, limit=limit or 25, start=function()
        BG2HDQA_MediaSeen=false; log("media "..text)
    end, done=function() return BG2HDQA_MediaSeen end}
end

-- Native chapter text shown, then closed by the pump.
function S.chapter(limit)
    return S.wait("chapter text", function() return BG2HDQA_Chapters() > 0 and not menu("CHAPTER") end, limit)
end

-- World map: native travel mode, target chosen by ARE name in the active WMP.
-- CWorldMapArea entries keep the 0xF0-byte WMP layout, the ARE resref first.
local function mapIndex(destination, count)
    local map = chitin().m_pObjectGame.m_cWorldMap
    local lists = EEex_ReadPtr(EEex_UDToPtr(map) + getmetatable(map)[".offsetof"].m_ppAreas)
    local areas = EEex_ReadPtr(lists)
    for index = 0, count - 1 do
        if EEex_ReadLString(areas + index * 0xF0, 8):upper() == destination then return index end
    end
end
function S.worldmap(destination)
    return {label="worldmap "..destination, limit=30, start=function(step)
        step.phase = 1
    end, done=function(step)
        local screen = chitin().m_pEngineWorldMap
        if step.phase == 1 then
            worldMapScreen:StartWorldMap(1); e:SelectEngine(worldMapScreen); step.phase = 2
        elseif step.phase == 2 and menu("WORLD_MAP") then
            if step.shown then
                screen.m_bInControl = 1
                local index = mapIndex(destination, screen.m_aAreaRect.m_nSize)
                if not index then error("no world map entry for "..destination) end
                local rect = screen.m_aAreaRect.m_pData:getReference(index)
                local x = math.floor((rect.left+rect.right)/2) - screen.m_ptMapView.x
                local y = math.floor((rect.top+rect.bottom)/2) - screen.m_ptMapView.y
                worldMapScreen:OnMapMouseDown(x,y); worldMapScreen:OnMapMouseUp(x,y)
                if screen.m_nSelectedArea ~= index or not worldMapScreen:IsTravelButtonClickable() then
                    error(destination.." is not selectable on the world map")
                end
                worldMapScreen:TravelToSelected(); step.phase = 3
            elseif not step.asked then
                step.asked, BG2HDQA_MediaSeen = true, false; log("shot worldmap-"..destination)
            else step.shown = BG2HDQA_MediaSeen end
        end
        return step.phase == 3 and area() == destination and not menu("WORLD_MAP") and BG2HDQA.allArrived(destination)
    end}
end

-- Local map of the current area, captured once drawn, then back to the world screen.
function S.localmap(name)
    return {label="localmap "..name, limit=20, start=function(step)
        step.phase = 1
    end, done=function(step)
        if step.phase == 1 then
            e:GetActiveEngine():OnLeftPanelButtonClick(1); step.phase = 2
        elseif step.phase == 2 and menu("AREA_MAP") then
            BG2HDQA_MediaSeen = false; log("shot "..name); step.phase = 3
        elseif step.phase == 3 and BG2HDQA_MediaSeen then
            e:GetActiveEngine():OnLeftPanelButtonClick(0); step.phase = 4
        end
        return step.phase == 4 and menu("WORLD_ACTIONBAR")
    end}
end

-- Runner -------------------------------------------------------------------
local queue, current, steps, index, started, state = {}, nil, nil, 0, 0, "idle"
local replies, chapters = 0, 0
function BG2HDQA_Chapters() return chapters end
local function finish(status, reason)
    log(("end %s %s%s"):format(current, status, reason and " "..reason or ""))
    current, steps, state = nil, nil, "next"
end
local function dialogue()
    if not menu("WORLD_DIALOG") then return false end
    if not worldScreen:GetInControlOfDialog() then return true end
    local choices = {}
    -- Infinity UI++ puts an empty line first in the list.
    for _, choice in ipairs(worldPlayerDialogChoices or {}) do if choice ~= "" then choices[#choices+1] = choice end end
    if #choices == 0 then worldScreen:StepDialog(); return true end
    replies = replies + 1
    if replies > 60 then error("dialogue loop") end
    -- Accept first, then leave question hubs by their last answer, then rotate out of loops.
    local pick = steps.reply and steps.reply(#choices, area(), replies)
        or (replies <= 6 and 1) or (replies <= 16 and #choices) or (replies % #choices + 1)
    if pick == "hold" then return true end
    if not choices[pick] then pick = 1 end
    log(("dialog %s choice=%d/%d"):format(tostring(area()), pick, #choices))
    worldScreen:OnDialogReplyClick(choices[pick].marker)
    worldPlayerDialogSelection = 0
    return true
end
-- The projector has no Lua global: any active engine that is not a known screen is the projector.
local movieAsked = 0
local function projectorActive()
    local active = tostring(e:GetActiveEngine())
    for _, screen in ipairs({worldScreen, worldMapScreen, chapterScreen, optionsScreen, mapScreen, inventoryScreen, journalScreen}) do
        if tostring(screen) == active then return false end
    end
    return true
end
local function pump()
    if state == "idle" then return end
    if state == "next" then
        current = table.remove(queue, 1)
        if not current then state = "idle"; log("all done"); return end
        log("begin "..current); state = "seed"; started = Infinity_GetClockTicks()
        BG2HDQA.seed(); return
    end
    local now = Infinity_GetClockTicks()
    if state == "seed" then
        if BG2HDQA.seedReady() then
            steps = BG2HDQA_Branches[current](S); index, replies, chapters, state = 0, 0, 0, "run"
            log("seeded "..current)
        elseif now - started > 40000 then finish("FAILED", "seed")
        else BG2HDQA.uiTick() end
        return
    end
    -- Full-screen movies run in the projector engine. The host answers with Escape. Ground
    -- videos of BG2 HD are drawn in the world engine and therefore always play in full.
    if projectorActive() then
        if now - movieAsked > 700 then movieAsked = now; log("movie "..tostring(area())) end
        started = now; return
    end
    if menu("CHAPTER") and chapterScreen:IsDoneButtonClickable() then
        chapters = chapters + 1; log("chapter skipped"); chapterScreen:OnDoneButtonClick(); return
    end
    local active = steps[index]
    -- Scenes declared breakable by the game scripts are skipped by the same Escape, except
    -- while a `media` step still waits for the HD sequence they contain.
    if chitin().m_pObjectGame.m_gameSave.m_cutScene ~= 0 and global("BD_CUTSCENE_BREAKABLE") > 0
        and not (active and active.media) and now - movieAsked > 700 then
        movieAsked = now; log("movie scene-"..tostring(area()))
    end
    if dialogue() and not (active and active.during) then
        -- Dialogue time is not charged to the current step.
        started = now; return
    end
    if active and active.done and not active.done(active) then
        if now - started > (active.limit or 20) * 1000 then
            finish("FAILED", ("timeout step=%d %s area=%s"):format(index, active.label, tostring(area())))
        end
        return
    end
    if active then log(("step %s %d %s ms=%d"):format(current, index, active.label, now - started)) end
    index = index + 1
    active = steps[index]
    if not active then finish("OK"); return end
    started = now
    if active.start then active.start(active) end
end
local pumpKey, mediaKey = EEex_Key_GetFromName("F6"), EEex_Key_GetFromName("F5")
EEex_Key_AddPressedListener(function(key)
    if key == mediaKey then BG2HDQA_MediaSeen = true; return true end
    if key ~= pumpKey then return end
    local ok, err = pcall(pump)
    if not ok then
        if current then finish("FAILED", tostring(err)) else log("error "..tostring(err)); state = "idle" end
    end
    return true
end)
function BG2HDQA_RunBranches(names)
    queue = {}
    for name in names:gmatch("[^,]+") do
        if not BG2HDQA_Branches[name] then log("unknown "..name); return end
        queue[#queue+1] = name
    end
    state = "next"; log("queued "..names)
end

-- Branches -----------------------------------------------------------------
local B = BG2HDQA_Branches

-- Suldanessellar: native chapter, Elhan and his departure, then the GATE02 door.
function B.gate(s)
    return {
        s.travel("AR2800", 4330, 3060), s.calm(60), s.var("TalkedToElhan","AR2800",2), s.calm(),
        s.jump(2560, 1420), s.view(2420, 1240), s.mark(),
        s.act("close", {'CloseDoor("Gate02")'}), s.shot("closed"), s.mark(),
        s.act("open", {'Unlock("Gate02")','OpenDoor("Gate02")'}),
        s.media("AR2800 bridge transition began: opening"), s.shot("opening"),
        s.wait("opened", function() return not cond('OpenState("Gate02",FALSE)') end), s.shot("opened"),
        s.check("gate open", function() return cond('OpenState("Gate02",TRUE)') end),
    }
end
-- Native trips through the world map. Gaelan's arrival dialogue leads the party to his house.
function B.worldmap(s)
    return {
        s.worldmap("AR0400"), s.shot("arrived"), s.arrive("AR0311"),
        -- Shadow Thieves scene: it starts after the talk and clears every queued action.
        s.var("Movie01","AR0311",4,40), s.calm(), s.center(), s.shot("house"),
        s.travel("AR0400", 2500, 1500), s.calm(), s.worldmap("AR0700"), s.calm(), s.center(), s.shot("returned"),
    }
end
-- Pool draining, Adalon's transformation and the shipwreck, each to its last HD frame.
function B.basin(s)
    return {
        s.travel("AR2804", 1400, 900), s.calm(), s.mark(),
        s.fire("drain", {'SetGlobal("StopWaterfall","GLOBAL",2)'}),
        s.media("AR2804 basin final video frame presented", 40), s.arrive("AR2805"), s.calm(), s.shot("arrived"),
    }
end
function B.adalon(s)
    return {
        s.travel("AR2102", 1250, 1560), s.calm(60), s.mark(),
        s.fire("eggs", {'CreateItem("MISC9T",1,0,0)','ActionOverride("udsilver",SetNumTimesTalkedTo(1))','ActionOverride("udsilver",StartDialogNoSet(Player1))'}),
        s.media("AR2102 Adalon final video frame presented", 40), s.arrive("AR2402"), s.calm(60), s.shot("arrived"),
    }
end
function B.shipwreck(s)
    return {
        s.act("arm", {'SetGlobal("AsylumPlot","GLOBAL",201)'}),
        s.travel("AR1607", 620, 1500), s.mark(),
        s.fire("wreck", {'SetGlobal("sah","AR1607",1)','SetGlobalTimer("GithTimer1","GLOBAL",1)'}),
        s.media("AR1607 shipwreck final video frame presented", 45), s.arrive("AR2300"), s.chapter(), s.shot("arrived"),
        -- The sahuagin talks which follow are 25 s of scenes without HD content.,
    }
end
-- Native door scripts with an HD sequence: lake bridge, sealed pit, branches and parasites, eyes.
function B.lakebridge(s)
    return {
        s.travel("AR0204", 2365, 900), s.calm(), s.view(3450, 2400), s.mark(),
        s.act("bridge", {'SetGlobal("BridgeOpen","AR0204",1)'}),
        s.media("AR0204 bridge transition began"), s.shot("moving"),
        s.wait("state", function() return cond('OpenState("Bridge01",FALSE)') end), s.calm(),
    }
end
function B.pit(s)
    return {
        s.travel("AR2100", 3207, 420), s.calm(60),
        s.fire("balor", {'ActionOverride("udbalor",Kill(Myself))','SetGlobal("SPRITE_IS_DEADudbalor","GLOBAL",1)'}), s.mark(),
        s.fire("seal", {'SetGlobal("EarQ1","GLOBAL",1)'}),
        s.media("AR2100 bridge transition began"), s.shot("sealing"), s.var("EarQ1","GLOBAL",2), s.calm(),
    }
end
-- VINE 3 has its own native tile deferral; the other three share one path and would each
-- wait 12 s for the previous clip.
function B.vines(s)
    local list = {s.travel("AR2806", 3736, 308), s.calm(), s.view(670, 2310), s.mark(),
        s.act("vine3", {'SetGlobal("Vine3Open","GLOBAL",1)'}),
        s.media("AR2806 VINE 3 video playback"), s.shot("vine3")}
    for i, point in ipairs({{1373,235},{1190,1332},{3766,1917}}) do
        for _, step in ipairs({s.view(point[1],point[2]), s.mark(),
            s.act("parasite"..i, {('SetGlobal("Parasite%d","GLOBAL",3)'):format(i)}),
            s.media("AR2806 CREAT "..i.." death rendering"), s.shot("parasite"..i)}) do list[#list+1] = step end
    end
    return list
end
function B.eyes(s)
    local list = {s.travel("AR2900", 2016, 900), s.var("PlayerIntro","AR2900",1), s.calm(60), s.view(2010, 330),
        -- The renderer only queues a closure for an eye already drawn open: EYE03 is at y=117,
        -- so the view must reach the top of the area.
        s.wait("eyes open", function()
            for i = 1, 5 do if not cond(('OpenState("Eye0%d",TRUE)'):format(i)) then return false end end
            return true
        end),
        -- The arrival scene can take the camera back: frame again once it is over.
        s.calm(60), s.view(2010, 330), s.calm()}
    -- EYE05 never emitted a renderer trace, including in the asset QA: not asserted here.
    for i = 1, 5 do
        for _, step in ipairs({s.mark(),
            s.act("eye"..i, {('SetGlobal("TearEye%d","GLOBAL",1)'):format(i), ('CloseDoor("Eye0%d")'):format(i)}),
            s.media("AR2900 EYE0"..i.." playing closure"), s.shot("eye"..i)}) do list[#list+1] = step end
    end
    return list
end
-- Quest scenes. Carston's release, then Bodhi's hunt through the crushing wall.
function B.carston(s)
    return {
        s.travel("AR3017", 3284, 2036), s.calm(), s.mark(), s.fire("bell", {'SetGlobal("BellJar","GLOBAL",1)'}),
        s.media("AR3017 GLASS01 native broken tiles released"), s.shot("broken"),
        s.var("GorCarFreed","AR3017",1), s.calm(60), s.shot("freed"),
    }
end
function B.spellhold(s)
    return {
        s.act("plot", {'SetGlobal("AsylumPlot","GLOBAL",40)'}), s.travel("AR1514", 1950, 1330),
        s.fire("bodhi", {'ActionOverride("ppbodhi4",StartDialogNoSet(Player1))'}),
        s.var("AsylumPlot","GLOBAL",41,40), s.calm(),
        s.travel("AR1504", 700, 320), s.view(422, 308), s.mark(),
        s.act("trap", {'SetGlobal("CrushingTrap","AR1504",1)'}),
        s.media("AR1504 bridge transition began: closing"), s.shot("closing"),
        s.media("AR1504 bridge transition began: opening"), s.shot("opening"),
        s.act("hunt", {'SetGlobalTimer("BodhiHunts","GLOBAL",1)'}),
        -- Unfinished Business (Cat and Mouse) splits the hunt into three fights: the first one is enough.
        s.wait("hunted", function() return cond('Global("AsylumPlot","GLOBAL",42)') or cond('Global("J#BodhiHunts","GLOBAL",1)') end, 40),
        s.calm(), s.shot("hunt"),
    }
end
-- Irenicus' dungeon: real fight, then the exit script (TELE0700 body without its autosave).
function B.dungeon(s)
    local hp
    local function health() return player(1).m_baseStats.m_hitPoints + (player(2) and player(2).m_baseStats.m_hitPoints or 0) end
    return {
        s.travel("AR0602", 1780, 560), s.calm(),
        s.wait("fight", function() hp = hp or health(); return cond("See([ENEMY])") and health() ~= hp end, 30), s.shot("fight"),
        s.clear(1780, 560),
        s.travel("AR0603", 3400, 1500), s.calm(), s.mark(),
        s.fire("exit", {'FadeToColor([1.0],0)','StartCutSceneMode()','StartCutSceneEx("cut01",FALSE)'}),
        s.arrive("AR0700"), s.media("AR0700 collapse returned to native terrain", 90), s.shot("collapse"),
        s.calm(120), s.shot("free"),
        s.check("imoen taken", function() return EEex_Sprite_GetNumCharacters() == 1, "party="..EEex_Sprite_GetNumCharacters() end),
    }
end
-- Throne of Bhaal from the same party: Illasera's native cutscene and fight, then the pocket plane.
function B.tob(s)
    local kills = {}
    for _, name in ipairs({"Illasera","zilfgt01","zilfgt02","zilarc01"}) do kills[#kills+1] = ('ActionOverride("%s",Kill(Myself))'):format(name) end
    return {
        s.fire("expansion", {"MoveToExpansion()"}), s.arrive("AR4000", 60), s.var("EnteredAR4000","AR4000",1,40), s.calm(60), s.shot("grove"),
        s.act("summon", {'SetGlobalTimer("IllaseraSpawnTimer","GLOBAL",1)'}),
        s.wait("illasera", function() return cond('Exists("illasera")') end), s.calm(60),
        s.wait("hostile", function() return cond("See([ENEMY])") end), s.shot("fight"),
        s.fire("kill", kills), s.var("SetSolarDreamTimer","AR4000",1),
        -- The area script arms a three-minute timer once Illasera is dead.
        s.act("dream", {'SetGlobalTimer("DreamSolarTimer","GLOBAL",1)'}), s.arrive("AR4500", 60), s.calm(90), s.shot("plane"),
    }
end
-- Fighter-only equipment on a joined companion.
local function equipped(item, index) return cond(('HasItemEquipedReal("%s",Myself)'):format(item), player(index)) end
local function wears(s, label, items)
    return s.wait("wears "..label, function()
        for _, item in ipairs(items) do if not equipped(item, 3) then return false end end
        return true
    end, 10)
end
function B.warrior(s)
    local function put(item, slot) return ('XEquipItem("%s",Myself,%s,EQUIP)'):format(item, slot) end
    local function drop(item, slot) return ('XEquipItem("%s",Myself,%s,UNEQUIP)'):format(item, slot) end
    local passive = {}
    for _, level in ipairs({"OVERRIDE","CLASS","RACE","GENERAL","DEFAULT"}) do passive[#passive+1] = ('ChangeAIScript("",%s)'):format(level) end
    return {
        s.travel("AR1100", 1900, 1300), s.calm(),
        s.act("create", {'CreateCreature("MINSC12",[1940.1340],0)'}), s.fire("join", {'ActionOverride("Minsc",JoinPartyOverride())'}),
        s.wait("joined", function() return EEex_Sprite_GetNumCharacters() == 3 end), s.calm(),
        s.act("items", {"DestroyAllEquipment()",'CreateItem("PLAT01",1,0,0)','CreateItem("HELM01",1,0,0)','CreateItem("SW2H01",1,0,0)','CreateItem("SW1H01",1,0,0)','CreateItem("SHLD01",1,0,0)','CreateItem("XBOW01",1,0,0)','CreateItem("BOLT03",20,0,0)'}, 3),
        s.act("plate", {put("PLAT01","SLOT_ARMOR"), put("HELM01","SLOT_HELMET"), put("SW2H01","SLOT_WEAPON0"), "SelectWeaponAbility(SLOT_WEAPON0,0)"}, 3),
        wears(s, "plate and two-hander", {"PLAT01","HELM01","SW2H01"}), s.shot("two-hander"),
        -- Party AI would let Imoen wound the ogre first, and Minsc's own script interrupts every
        -- swing with StartDialogNoSet: nobody keeps a script.
        s.fire("clear", {"ClearActions(Myself)"}, 1), s.fire("clear", {"ClearActions(Myself)"}, 2),
        s.act("idle1", passive, 1), s.act("idle2", passive, 2), s.act("idle3", passive, 3),
        s.act("target", {'CreateCreature("OGRE01",[1990.1360],0)'}),
        -- An attack action ends after its swings: queue it again when idle.
        {label="hit", limit=30, start=function(step)
            step.foe = EEex_Area_GetAllOfTypeStringInRange(EEex_Area_GetVisible(), 1990, 1360, "[ENEMY]", 600, false, nil, nil)[1]
            step.hp = step.foe.m_baseStats.m_hitPoints
        end, done=function(step)
            if step.foe.m_baseStats.m_hitPoints < step.hp then return true end
            if player(3).m_curAction.m_actionID == 0 then Q("AttackReevaluate(NearestEnemyOf(Myself),150)", player(3)) end
        end}, s.shot("hit"),
        -- ClearActions also drops what is queued behind it, the marker included: own step.
        s.fire("stop", {'ActionOverride("Minsc",ClearActions(Myself))','ActionOverride("Ogre",DestroySelf())'}),
        s.wait("no enemy", function() return not cond("See([ENEMY])", player(3)) end),
        s.act("shield", {drop("SW2H01","SLOT_WEAPON0"), put("SW1H01","SLOT_WEAPON0"), put("SHLD01","SLOT_SHIELD"), "SelectWeaponAbility(SLOT_WEAPON0,0)"}, 3),
        wears(s, "sword and shield", {"SW1H01","SHLD01"}), s.shot("shield"),
    }
end
-- Higher protections on Imoen, then Spellstrike. Effects are followed by source spell.
local function effects(sprite, source, opcode)
    local count, charges = 0, nil
    EEex_Utility_IterateCPtrList(sprite.m_timedEffectList, function(effect)
        if effect.m_sourceRes:get():upper() == source then
            count = count + 1
            if effect.m_effectId == opcode then charges = math.min(charges or effect.m_effectAmount, effect.m_effectAmount) end
        end
    end)
    return count, charges
end
function B.wards(s)
    local before
    local function ward(spell) return s.act(spell, {('ForceSpellRES("%s",Myself)'):format(spell)}, 2) end
    local function active(spell) return s.wait("active "..spell, function() return effects(player(2), spell) > 0 end) end
    local list = {s.travel("AR1100", 1900, 1300), s.calm(), s.view(1910, 1300)}
    local function add(...) for _, step in ipairs({...}) do list[#list+1] = step end end
    add(ward("SPPR613"), active("SPPR613"), s.shot("physical-mirror"),
        ward("SPWI602"), active("SPWI602"), s.shot("globe"))
    for _, case in ipairs({{"SPWI701",200},{"SPWI902",259}}) do
        local spell, opcode = case[1], case[2]
        add(ward(spell), active(spell), s.shot(spell),
            {label="missile "..spell, limit=20, start=function()
                local _, charges = effects(player(2), spell, opcode); before = charges
                log("check charges "..spell.." before="..tostring(charges))
                Q('ForceSpellRES("SPWI112",Player2)', player(1))
            end, done=function()
                local count, charges = effects(player(2), spell, opcode)
                return before ~= nil and (charges or 0) < before
            end},
            s.act("strike "..spell, {'ForceSpellRES("SPWI903",Player2)'}, 1),
            s.wait("removed "..spell, function() return effects(player(2), spell) == 0 end), s.shot(spell.."-removed"))
    end
    return list
end

-- Mod branches: maps rewritten by one mod. Not part of `all`; play them on the witness as well.
-- Fixpack patches AR1401 (door CRYSTAL, 46 tiles) and shares one tileset between AR0903 and OH5000.
B["fixpack-maps"] = function(s)
    return {
        s.travel("AR1401", 1500, 1200), s.calm(), s.view(750, 1230),
        s.act("crystal open", {'Unlock("CRYSTAL")','OpenDoor("CRYSTAL")'}),
        s.wait("open", function() return cond('OpenState("CRYSTAL",TRUE)') end, 10), s.shot("crystal-open"),
        s.act("crystal close", {'CloseDoor("CRYSTAL")'}),
        s.wait("closed", function() return cond('OpenState("CRYSTAL",FALSE)') end, 10), s.shot("crystal-closed"),
        s.travel("AR0903", 1200, 1000), s.calm(), s.view(1184, 928), s.shot("ar0903"),
        s.localmap("ar0903-map"), s.shot("ar0903-back"),
        -- The wedding scene may start at once and drop queued actions: no acknowledged step here.
        s.travel("OH5000", 1200, 1000), s.fire("view", {"Explore()","MoveViewPoint([1184.928],INSTANT)"}), s.shot("oh5000"),
        s.localmap("oh5000-map"), s.shot("oh5000-back"),
    }
end
-- Large creatures whose BAM layout Fixpack changes: red and silver dragons, wyvern, vampire.
B["fixpack-sprites"] = function(s)
    local list = {s.travel("AR1100", 1880, 1326), s.calm(), s.view(2010, 1440)}
    for _, pair in ipairs({{"DRAGRED","DragRed"},{"DRAGSILV","DragSilv"},{"WYVGRE01","Wyvern"},{"VAMMAT01","vammat01"}}) do
        local resref, name = pair[1], pair[2]
        local other = function(action) return ('ActionOverride("%s",%s)'):format(name, action) end
        for _, step in ipairs({
            s.act("create "..resref, {('CreateCreatureImpassable("%s",[2010.1450],2)'):format(resref)}),
            s.wait("exists "..resref, function() return cond(('Exists("%s")'):format(name)) end, 5),
            s.act("tame "..resref, {other("ChangeEnemyAlly(Myself,NEUTRAL)"), other('ChangeAIScript("",OVERRIDE)'),
                other('ChangeAIScript("",CLASS)'), other('ChangeAIScript("",RACE)'), other('ChangeAIScript("",GENERAL)'),
                other('ChangeAIScript("",DEFAULT)')}),
            s.shot(resref:lower()),
            s.act("remove "..resref, {other("DestroySelf()")}),
            s.wait("gone "..resref, function() return not cond(('Exists("%s")'):format(name)) end, 5),
        }) do list[#list+1] = step end
    end
    return list
end
-- Southern Edge: new district reached from the world map, day and night, its interiors and one native dialogue.
-- L#ND02, 04 and 05 borrow the original maps AR0512, AR2015 and AR2014, which r3 shows in HD.
B.southernedge = function(s)
    local talked = false
    local list = {
        -- No link from AR0700: the district opens from the Slums, after Gaelan.
        s.worldmap("AR0400"), s.arrive("AR0311"), s.var("Movie01","AR0311",4,40), s.calm(),
        s.travel("AR0400", 2500, 1500), s.calm(), s.worldmap("L#ND01"), s.calm(), s.view(900, 900), s.shot("district"), s.localmap("district-map"),
        s.view(1900, 700), s.shot("district-east"),
        s.act("night", {"DayNight(NIGHT)"}), s.view(900, 900), s.shot("district-night"),
        s.act("day", {"DayNight(NOON)"}), s.jump(500, 1600),
        s.fire("talk", {'ActionOverride("L#NDMAI",StartDialogNoSet(Player1))'}),
        s.wait("dialogue", function() return talked end, 15), s.calm(),
    }
    for _, place in ipairs({{"L#ND02",292,501},{"L#ND03",400,366},{"L#ND04",431,440},{"L#ND05",380,462},
        {"L#ND07",810,491},{"L#ND08",251,165},{"L#ND09",966,349},{"L#ND10",293,850}}) do
        local name = place[1]:sub(-4):lower()
        for _, step in ipairs({s.travel(place[1], place[2], place[3]), s.calm(), s.center(), s.shot(name),
            s.localmap(name.."-map")}) do list[#list+1] = step end
    end
    for _, step in ipairs({s.travel("L#ND01", 893, 664), s.calm(), s.worldmap("AR0700"), s.calm(), s.center(),
        s.shot("returned")}) do list[#list+1] = step end
    -- The pump answers before a step can see the menu: note the first reply instead.
    list.reply = function(_, where) talked = talked or where == "L#ND01" end
    return list
end

-- BGGO: outdoor maps it repaints by day or gives an extended night, each seen at noon, at night and on the night local map.
-- { area, arrival x, y, view x, y }: the view holds the most animated water of the map, or its centre.
-- Some maps start a scene on arrival: only fired actions, no acknowledged step.
local BGGO = {
    ["bggo-city"] = {{"AR1100",3835,2797,2304,3136},{"AR1102",972,605,768,512},{"AR1200",4318,648,2560,576},
        {"AR1300",4608,3412,3104,2240},{"AR1304",4608,3412,3104,2240},{"AR0042",640,576,640,480},{"AR0043",640,576,640,480}},
    ["bggo-wild"] = {{"AR1500",216,3199,1280,2880},{"AR1600",1819,1915,2176,2496},{"AR1700",3375,142,1280,1600},
        {"AR1800",1325,56,1792,1216},{"AR1900",5058,2763,2560,1440},{"AR2500",1910,1104,2432,320},{"AR0044",640,576,640,480}},
    ["bggo-elves"] = {{"AR2600",4426,2300,4480,3136},{"AR2700",2432,1344,2432,1344},{"AR2800",4406,3328,2420,1240},
        {"AR2806",3736,308,2080,1376},{"AR3000",1179,641,1536,576},{"AR4000",1280,960,1280,960},{"OH5400",640,480,640,480}},
    -- Alone: r3 installed over BGGO crashed the game on arrival.
    ["bggo-ar6100"] = {{"AR6100",1892,1496,1216,832}}, ["bggo-oh5400"] = {{"OH5400",640,480,640,480}},
    ["bggo-ar2806"] = {{"AR2806",3736,308,2080,1376}},
    ["bggo-tob"] = {{"AR5000",1276,2316,1408,2368},{"AR5200",2507,1233,1920,1472},{"AR5500",2626,2506,1920,1344},
        {"AR6000",1925,2207,1152,1120},{"AR6100",1892,1496,1216,832},{"AR6300",2037,351,1664,832},{"AR6400",2136,1889,1248,960}},
}
for branch, places in pairs(BGGO) do
    B[branch] = function(s)
        local list = {}
        for _, place in ipairs(places) do
            local name, view = place[1]:lower(), ("MoveViewPoint([%d.%d],INSTANT)"):format(place[4], place[5])
            for _, step in ipairs({
                s.travel(place[1], place[2], place[3]), s.calm(60),
                s.fire("noon", {"Explore()", "DayNight(NOON)", view}),
                s.wait("day", function() return cond("TimeOfDay(DAY)") end), s.shot(name.."-day"),
                s.fire("night", {"DayNight(NIGHT)", view}),
                s.wait("night", function() return cond("TimeOfDay(NIGHT)") end), s.shot(name.."-night"),
                s.localmap(name.."-night-map"), s.calm(),
            }) do list[#list+1] = step end
        end
        return list
    end
end

-- HD door sequences were filmed on the day map: show them in motion over an extended night.
B["bggo-bridge"] = function(s)
    return {
        s.travel("AR1300", 4608, 3412), s.calm(60), s.act("night", {"DayNight(NIGHT)"}), s.view(3104, 2240),
        s.shot("bridge-before"), s.mark(), s.act("toggle", {'Unlock("Bridge01")','OpenDoor("Bridge01")'}),
        s.media("AR1300 bridge transition began"), s.shot("bridge-moving"),
    }
end
B["bggo-gate"] = function(s)
    return {
        s.travel("AR2800", 4330, 3060), s.calm(60), s.var("TalkedToElhan","AR2800",2), s.calm(), s.jump(2560, 1420),
        s.calm(60), s.act("night", {"DayNight(NIGHT)"}), s.calm(), s.view(2420, 1240),
        s.act("close", {'CloseDoor("Gate02")'}), s.shot("gate-closed"), s.mark(),
        s.act("open", {'Unlock("Gate02")','OpenDoor("Gate02")'}),
        s.media("AR2800 bridge transition began: opening"), s.shot("gate-opening"),
    }
end

-- Unfinished Business, component 2: Kalah is dead, Myara comes to the Promenade with the flask.
B["ub-myara"] = function(s)
    return {
        s.calm(), s.jump(3000, 1750), s.act("kalah dead", {'SetGlobal("teleka","GLOBAL",1)'}),
        s.wait("myara", function() return cond('Global("U!KGirlspawn","GLOBAL",1)') end, 20),
        s.wait("flask", function() return cond('PartyHasItem("U!KBot1")') end, 30), s.calm(), s.shot("flask"),
    }
end
-- Dungeon Be Gone: Jasper ends the first dungeon on request.
B["dbg-jasper"] = function(s)
    local list = {
        -- He is created at [3741.2936], beside the opening cages.
        s.travel("AR0602", 3680, 2960), s.calm(),
        s.wait("jasper created", function()
            if cond('Global("FWWheresJassy","GLOBAL",1)') then return true end
            Q('SetGlobal("MoveScreen","AR0602",1)', player(1))
        end, 15),
        -- Triggered from here, the mod's response sets its variable but its second action is lost: replay that same action.
        s.act("spawn", {'CreateCreatureDoor("fwjassy",[3741.2936],3)'}),
        s.wait("present", function() return cond('Exists("fwjassy")') end, 15), s.calm(), s.shot("spawned"),
        s.fire("talk", {'ActionOverride("fwjassy",StartDialogNoSet(Player1))'}),
        s.wait("jasper", function() return cond('GlobalGT("FWThanksJassy","GLOBAL",0)') end, 30), s.shot("jasper"),
        s.wait("left", function() return area() ~= "AR0602" end, 60), s.calm(120), s.shot("left"),
    }
    -- Six choices: his greeting. Then always "take us out".
    list.reply = function(count, where)
        if where ~= "AR0602" then return nil end
        return count == 6 and 3 or cond('GlobalGT("FWThanksJassy","GLOBAL",0)') and 2 or 1
    end
    return list
end

-- Ascension: the summoning gate it copies and blanks at install. FINBLANK must show nothing.
B["summon-gate"] = function(s)
    return {
        s.calm(), s.jump(3000, 1750), s.view(3000, 1750), s.shot("before"),
        s.act("gate", {'CreateVisualEffect("SPSUMGTE",[3100.1750])', "SmallWait(20)"}), s.shot("gate"),
        s.act("later", {"SmallWait(120)"}), s.act("blank", {'CreateVisualEffect("FINBLANK",[3100.1750])', "SmallWait(20)"}), s.shot("blank"),
    }
end

-- Spell Revisions, Better Spell Visual, Bubb's Spell Menu. HD effects are chosen by name, slot and frame
-- size: Better Spell Visual repaints MINORGLB with nine slots of twelve still of the r3 size.
B["spell-visuals"] = function(s)
    local before
    local function ward(spell) return s.act(spell, {('ForceSpellRES("%s",Myself)'):format(spell)}, 2) end
    local function active(spell) return s.wait("active "..spell, function() return effects(player(2), spell) > 0 end) end
    local function gone(spell)
        return {label="gone "..spell, limit=10, start=function()
            local p = player(2)
            EEex_GameObject_ApplyEffect(p, {effectID=321, durationType=1, res=spell, sourceID=p.m_id, sourceTarget=p.m_id})
        end, done=function() return effects(player(2), spell) == 0 end}
    end
    local list = {s.travel("AR1100", 1900, 1300), s.calm(), s.view(1910, 1300)}
    local function add(...) for _, step in ipairs({...}) do list[#list+1] = step end end
    add(ward("SPWI406"), active("SPWI406"))
    for i = 1, 6 do add(s.shot("minor-globe-"..i)) end
    add(gone("SPWI406"))
    for _, spell in ipairs({"SPWI602","SPWI311","SPWI611","SPWI519","SPPR701","SPWI418"}) do
        add(ward(spell), active(spell), s.shot(spell), gone(spell))
    end
    -- Spell Revisions turns both into a level pool (opcode 201): the stock `wards` branch reads 200 and 259.
    for _, spell in ipairs({"SPWI701","SPWI902"}) do
        add(ward(spell), active(spell), s.shot(spell),
            {label="missile "..spell, limit=20, start=function()
                local _, charges = effects(player(2), spell, 201); before = charges
                log("check charges "..spell.." before="..tostring(charges))
                Q('ForceSpellRES("SPWI112",Player2)', player(1))
            end, done=function()
                local _, charges = effects(player(2), spell, 201)
                return before ~= nil and (charges or 0) < before
            end},
            s.act("strike "..spell, {'ForceSpellRES("SPWI903",Player2)'}, 1),
            s.wait("removed "..spell, function() return effects(player(2), spell) == 0 end), s.shot(spell.."-removed"))
    end
    add({label="bubb menu", limit=10, start=function() B3Spell_LaunchSpellMenu(B3Spell_Modes.Normal, player(2).m_id) end,
            done=function() return menu("B3Spell_Menu") end}, s.shot("bubb-menu"),
        {label="bubb closed", limit=10, start=function() Infinity_PopMenu("B3Spell_Menu") end,
            done=function() return not menu("B3Spell_Menu") end}, s.calm())
    return list
end
-- IWDification and Talents of Faerun: casting glows, new projectiles, cold impact, new forms.
B["iwd-spells"] = function(s)
    local passive = {}
    for _, level in ipairs({"OVERRIDE","CLASS","RACE","GENERAL","DEFAULT"}) do passive[#passive+1] = ('ChangeAIScript("",%s)'):format(level) end
    local list = {s.travel("AR1100", 1900, 1300), s.calm(), s.act("idle1", passive, 1), s.act("idle2", passive, 2), s.view(2000, 1330)}
    local function add(...) for _, step in ipairs({...}) do list[#list+1] = step end end
    -- Story mode makes the party immune to opcode 135: a neutral ogre takes the forms.
    local ogre
    local function shape(item)
        local found = false
        EEex_Utility_IterateCPtrList(ogre.m_equipedEffectList, function(effect)
            if effect.m_effectId == 135 and (not item or effect.m_sourceRes:get():upper() == item) then found = true end
        end)
        return found
    end
    add(s.act("ogre", {'CreateCreature("OGRE01",[2110.1360],8)','ActionOverride("Ogre",ChangeEnemyAlly(Myself,NEUTRAL))'}),
        s.wait("ogre present", function()
            ogre = EEex_Area_GetAllOfTypeStringInRange(EEex_Area_GetVisible(), 2110, 1360, "[NEUTRAL]", 300, false, nil, nil)[1]
            return ogre ~= nil
        end))
    for _, form in ipairs({{"CDIDREE","CDIDREE"},{"CDIDRFE","CDIDRFE"},{"CDIDRBR","CDIDRBR"},{"CDIDRWW","CDIA482"},{"CDIDRBB","CDIA480"}}) do
        add(s.fire(form[1], {('ActionOverride("Ogre",ReallyForceSpellRES("%s",Myself))'):format(form[1])}),
            s.wait("form "..form[1], function() return shape(form[2]) end), s.act("settle", {"SmallWait(45)"}), s.shot(form[1]))
    end
    add(s.fire("natural form", {'ActionOverride("Ogre",ReallyForceSpellRES("SPIN122",Myself))'}),
        s.wait("back", function() return not shape() end), s.act("settle", {"SmallWait(45)"}), s.shot("natural"),
        s.act("dismiss", {'ActionOverride("Ogre",DestroySelf())'}))
    for _, spell in ipairs({"SPWI323","SPWI128","SPWI225"}) do
        local foe, hp
        add(s.act("target "..spell, {'CreateCreature("OGRE01",[2110.1360],8)'}),
            {label="cast "..spell, limit=5, start=function()
                foe = EEex_Area_GetAllOfTypeStringInRange(EEex_Area_GetVisible(), 2110, 1360, "[ENEMY]", 900, false, nil, nil)[1]
                hp = foe.m_baseStats.m_hitPoints
                Q(('ForceSpellRES("%s",NearestEnemyOf(Myself))'):format(spell), player(2))
            end}, s.shot(spell.."-cast1"), s.shot(spell.."-cast2"), s.shot(spell.."-cast3"),
            s.wait("hit "..spell, function() return foe.m_baseStats.m_hitPoints < hp end), s.shot(spell.."-hit"),
            s.clear(2000, 1330))
    end
    add(s.act("SPPR324", {'ForceSpellRES("SPPR324",Myself)'}, 2),
        s.wait("active SPPR324", function() return effects(player(2), "SPPR324") > 0 end), s.shot("SPPR324"),
        -- Moonblade only leaves its weapon, no timed effect: the shot proves it.
        s.act("SPPR323", {'ForceSpellRES("SPPR323",Myself)', "SmallWait(20)"}, 2), s.shot("SPPR323"))
    return list
end

-- Eight mods installed together after r3 (clone Quests): one short scene each, so that a failure names its mod.
B["kelsey"] = function(s)
    return {
        s.travel("AR1000", 1930, 1960), s.wait("created", function() return cond('Exists("J#Kelsey")') end), s.calm(),
        s.view(1982, 1982), s.shot("present"),
        s.act("join", {'ActionOverride("J#Kelsey",JoinParty())'}), s.wait("joined", function() return cond('InParty("J#Kelsey")') end),
        s.calm(), s.shot("joined"),
        s.act("cast", {'ActionOverride("J#Kelsey",ForceSpellRES("SPWI102",Myself))', "SmallWait(8)"}), s.shot("cast"),
    }
end
B["tidings"] = function(s)
    return {
        s.travel("AR0314", 430, 560), s.wait("quest mage", function() return cond('Exists("AC#DTVY1")') end), s.calm(), s.shot("mage"),
        s.travel("ACDT01", 2882, 1107), s.calm(), s.view(2882, 1107), s.shot("island"),
        s.act("night", {"DayNight(MIDNIGHT)"}), s.view(1700, 900), s.shot("island-night"),
    }
end
B["luremaster"] = function(s)
    return {
        s.travel("AR1105", 940, 480), s.wait("hobart", function() return cond('Exists("HOBART")') end), s.calm(), s.shot("hobart"),
        s.act("quest", {'SetGlobal("ID#Master_Quest","GLOBAL",1)'}),
        s.travel("ID9700", 1446, 1088), s.calm(60), s.view(1446, 1088), s.shot("castle"),
        -- Shares the name of an HD effect of r3.
        s.act("magicstn", {'CreateVisualEffect("MAGICSTN",[1500.1088])', "SmallWait(8)"}), s.shot("magicstn"),
    }
end
B["questpack"] = function(s)
    return {
        s.travel("AR0406", 1290, 1960), s.wait("lender", function() return cond('Exists("D0Lender")') end), s.calm(),
        s.view(1336, 1934), s.shot("coronet"),
        s.travel("D0AR01", 2173, 1561), s.calm(), s.view(2100, 1500), s.shot("lich"),
    }
end
B["wheels"] = function(s)
    return {
        s.travel("AR5500", 1900, 1900), s.calm(60), s.shot("amkethran"),
        -- Epilogue area: its cutscene leaves the main character alone, allArrived never holds.
        s.fire("epilogue", {'LeaveAreaLUA("DW#TETH","",[1311.2300],0)'}),
        s.wait("temple", function() return area() == "DW#TETH" end), s.wait("shown", (function() local n=0; return function() n=n+1; return n>20 end end)()),
        s.shot("temple"),
    }
end
B["rogue"] = function(s)
    return {s.travel("RR#001", 330, 930), s.calm(60), s.act("explore", {"Explore()"}), s.shot("tomb")}
end
-- Summoned creatures of the fiend, undead and elemental components, recoloured by component 310.
B["atweaks"] = function(s)
    local list = {s.travel("AR1100", 1900, 1300), s.calm(), s.view(2000, 1330)}
    for _, cre in ipairs({"DEMGLA01","SKELWA01","DEMBAL02"}) do
        for _, step in ipairs({s.act(cre, {('CreateCreature("%s",[2090.1360],8)'):format(cre), "SmallWait(10)"}), s.shot(cre), s.clear(2000, 1330)}) do
            list[#list+1] = step
        end
    end
    for _, step in ipairs({s.act("door", {'CreateVisualEffect("SPDIMNDR",[2050.1360])', "SmallWait(6)"}), s.shot("dimension-door")}) do list[#list+1] = step end
    return list
end
B["hidden-options"] = function(s)
    return {
        s.calm(),
        {label="options", limit=10, start=function() Infinity_PushMenu("OPTIONS_GAMEPLAY") end, done=function() return menu("OPTIONS_GAMEPLAY") end},
        s.shot("gameplay"),
        {label="closed", limit=10, start=function() Infinity_PopMenu("OPTIONS_GAMEPLAY") end, done=function() return not menu("OPTIONS_GAMEPLAY") end},
        s.calm(),
    }
end
B["deepgardens"] = function(s)
    return {
        s.travel("AR1000", 2920, 1290), s.wait("wizard", function() return cond('Global("DGWizardExist","AR1000",1)') end), s.calm(), s.view(2980, 1244), s.shot("wizard"),
        s.travel("ARLDV1", 1163, 1192), s.calm(60), s.view(1163, 1100), s.shot("gardens"),
        s.act("night", {"DayNight(MIDNIGHT)"}), s.shot("gardens-night"),
        s.travel("ARLDV2", 562, 140), s.calm(60), s.act("explore", {"Explore()"}), s.shot("cave"),
        s.travel("ARLDV7", 640, 490), s.calm(60), s.act("explore", {"Explore()"}), s.shot("last"),
    }
end
-- Item Revisions redraws the shield overlays D1-D3 and C5 on bodies that stay HD, plus the paperdoll layers.
B["ir-shields"] = function(s)
    local function put(item, slot) return ('XEquipItem("%s",Myself,%s,EQUIP)'):format(item, slot) end
    local function drop(item, slot) return ('XEquipItem("%s",Myself,%s,UNEQUIP)'):format(item, slot) end
    local passive = {}
    -- Minsc's own script drops the queued Face/SmallWait actions.
    for _, level in ipairs({"OVERRIDE","CLASS","RACE","GENERAL","DEFAULT"}) do passive[#passive+1] = ('ChangeAIScript("",%s)'):format(level) end
    local list = {
        s.travel("AR1100", 1900, 1300), s.calm(),
        s.act("create", {'CreateCreature("MINSC12",[1940.1340],0)'}), s.fire("join", {'ActionOverride("Minsc",JoinPartyOverride())'}),
        s.wait("joined", function() return EEex_Sprite_GetNumCharacters() == 3 end), s.calm(),
        s.act("passive", passive, 3),
        s.act("items", {"DestroyAllEquipment()",'CreateItem("PLAT01",1,0,0)','CreateItem("SW1H01",1,0,0)','CreateItem("SHLD01",1,0,0)','CreateItem("SHLD08",1,0,0)','CreateItem("SHLD03",1,0,0)','CreateItem("SHLD21",1,0,0)'}, 3),
        s.act("arms", {put("PLAT01","SLOT_ARMOR"), put("SW1H01","SLOT_WEAPON0"), "SelectWeaponAbility(SLOT_WEAPON0,0)"}, 3),
    }
    local last
    for _, shield in ipairs({"SHLD21","SHLD03","SHLD01","SHLD08"}) do
        local change = {put(shield,"SLOT_SHIELD")}
        if last then table.insert(change, 1, drop(last,"SLOT_SHIELD")) end
        for _, step in ipairs({s.act(shield, change, 3), wears(s, shield, {shield}), s.act("face", {"Face(0)", "SmallWait(8)"}, 3), s.shot(shield)}) do list[#list+1] = step end
        last = shield
    end
    -- Frames whose shield fits inside the body box are composed in HD with the stock drawing: turn to meet them.
    for face = 0, 8 do list[#list+1] = s.act("turn"..face, {("Face(%d)"):format(face), "SmallWait(20)"}, 3) end
    return list
end
-- Tactics Remix and Cosmetic Enhancements move stock creatures to their own animations: one at a time, neutral.
B["tr-creatures"] = function(s)
    local list = {s.travel("AR1100", 1800, 1300), s.calm(), s.view(2000, 1330)}
    for _, cre in ipairs({"DRAGRED","DEMBAL02","GOLIRO01","SKELWA01","DEVAGOOD","UMBHUL01","DEMSUC01","ELEMEP01","JELGRE01"}) do
        for _, step in ipairs({
            s.act(cre, {('CreateCreature("%s",[2060.1380],8)'):format(cre)}),
            {label="neutral", limit=5, done=function()
                for _, foe in ipairs(EEex_Area_GetAllOfTypeStringInRange(EEex_Area_GetVisible(), 2060, 1380, "[ANYONE]", 500, false, nil, nil)) do
                    if foe.m_typeAI.m_EnemyAlly ~= 2 then
                        for _, level in ipairs({"OVERRIDE","CLASS","RACE","GENERAL","DEFAULT"}) do Q(('ChangeAIScript("",%s)'):format(level), foe) end
                        Q("ChangeEnemyAlly(Myself,NEUTRAL)", foe)
                    end
                end
                return true
            end},
            s.act("look", {"SmallWait(15)"}), s.shot(cre),
            {label="gone", limit=8, done=function()
                local left = 0
                for _, foe in ipairs(EEex_Area_GetAllOfTypeStringInRange(EEex_Area_GetVisible(), 2060, 1380, "[ANYONE]", 700, false, nil, nil)) do
                    if foe.m_typeAI.m_EnemyAlly ~= 2 then left = left + 1; Q("DestroySelf()", foe) end
                end
                return left == 0
            end}}) do list[#list+1] = step end
    end
    return list
end

-- Check the Bodies and AI Denoised Areas: quick look at many maps. A visit never fails the branch: it logs
-- `check visit <ARE> OK|BAD`, since scripted arrivals may hold or move the party. A crash still stops the run.
function S.visit(destination, x, y)
    local began
    return {label="visit "..destination, limit=60, start=function()
        began = Infinity_GetClockTicks(); BG2HDQA.travel(player(1), destination, x, y)
    end, done=function()
        local here, spent = area() == destination, Infinity_GetClockTicks() - began
        if not (here and (BG2HDQA.allArrived(destination) and calm() or spent > 9000)) and spent < 20000 then return false end
        log(("check visit %s %s at=%s"):format(destination, here and "OK" or "BAD", tostring(area())))
        return true
    end}
end
local function pause(polls) local n = 0; return {label="pause", limit=10, done=function() n = n + 1; return n > polls end} end
local TOURS = {
    ["ctb-candlekeep"] = {
        {"AR3500",1557,2509},{"AR3501",1799,1326},{"AR3502",1235,1071},{"AR3503",1468,1175},{"AR3504",1299,1113},{"AR3505",988,883},
        {"AR3506",354,428},{"AR3507",256,192},{"AR3508",354,428},{"AR3510",576,448},{"AR3511",576,448},{"AR3512",576,448},{"AR3513",576,448},
    },
    ["ctb-quests"] = {
        {"AR3520",3093,1674},{"AR3521",570,570},{"AR3525",32,303},{"AR3526",93,498},{"AR3530",1568,2053},{"AR3531",1642,2367},{"AR3532",1803,1954},
        {"AR3534",2632,252},{"AR3535",46,847},{"AR3536",299,386},{"AR3540",356,343},{"AR3541",1121,1432},{"AR3542",1185,500},{"AR3543",359,1283},
        {"AR3544",1140,1112},{"AR3545",445,785},{"AR3546",904,539},{"AR3547",721,872},{"AR3548",1050,783},{"AR3549",967,810},{"AR3550",255,679},
        {"AR3551",505,909},{"AR3552",616,1038},{"AR3553",638,1027},{"AR3554",665,901},{"AR3555",757,606},{"AR3556",696,848},{"AR3557",458,647},
        {"AR3558",522,278},{"AR3559",295,702},{"AR3560",961,469},
    },
    ["ctb-isles"] = {
        {"AR3565",293,502},{"AR3566",539,2451},{"AR3570",1031,245},{"AR3575",2951,1961},{"AR3576",823,658},{"AR3578",2016,517},{"AR3579",343,193},
        {"AR3580",3440,1002},{"AR3581",711,336},{"AR3582",1236,304},{"AR3583",960,201},{"AR3584",1138,255},{"AR3585",384,961},{"AR3586",435,397},
        {"AR3587",1188,680},{"AR3588",1623,1436},{"AR3589",438,399},{"AR3590",436,439},{"AR3591",200,281},{"AR3593",438,399},{"AR3594",1521,3685},
        {"AR3595",1037,1754},{"AR3596",506,927},{"AR3597",617,382},{"AR3598",957,1195},{"AR3599",401,704},{"AR3600",480,497},{"AR3601",121,689},
    },
    ["ctb-hlondeth"] = {
        {"AR3610",1504,55},{"AR3611",78,485},{"AR3613",1578,308},{"AR3615",299,386},{"AR3616",423,345},{"AR3617",492,177},{"AR3618",486,452},
        {"AR3619",376,229},{"AR3620",221,346},{"AR3621",429,458},{"AR3622",461,388},{"AR3623",122,236},{"AR3624",464,248},{"AR3625",270,285},
        {"AR3626",302,297},{"AR3627",228,415},{"AR3628",256,394},{"AR3629",423,310},{"AR3630",286,186},{"AR3631",581,412},{"AR3632",401,320},
        {"AR3633",261,177},{"AR3634",561,444},{"AR3635",459,593},{"AR3636",627,472},{"AR3637",358,671},{"AR3638",419,365},{"AR3640",539,823},
        {"AR3641",388,785},{"AR3642",664,584},{"AR3643",254,456},{"AR3644",1165,668},{"AR3645",1021,482},{"AR3646",456,253},{"AR3647",228,415},
        {"AR3648",423,310},{"AR3649",270,285},{"AR3650",313,303},{"AR3651",695,388},{"AR3652",724,301},{"AR3653",286,186},{"AR3675",4972,944},
    },
    ["ctb-dungeon"] = {
        {"CB3661",146,343},{"CB3662",336,314},{"CB3663",258,286},{"CB3664",1872,527},{"CB3665",2921,1023},{"CB3666",161,408},{"CB3667",1332,1813},
        {"CB3668",1433,186},
    },
    ["denoised-water1"] = {
        {"AR0011",600,500},{"AR0046",600,500},{"AR0204",873,3133},{"AR0300",4264,3030},{"AR0310",351,753},{"AR0404",2792,2474},{"AR0408",314,392},
        {"AR0413",376,966},{"AR0500",2672,2660},{"AR0503",272,367},{"AR0506",882,385},{"AR0512",292,501},{"AR0603",600,500},{"AR0604",619,867},
        {"AR0700",2292,1672},{"AR0703",314,392},{"AR0900",1106,2474},{"AR1000",3070,1045},{"AR1003",718,541},{"AR1004",782,629},
    },
    ["denoised-water2"] = {
        {"AR1100",3835,2797},{"AR1106",376,1154},{"AR1200",846,3217},{"AR1201",1528,2086},{"AR1203",657,654},{"AR1401",2228,788},{"AR1403",355,757},
        {"AR1500",216,3199},{"AR1600",3025,1231},{"AR1601",782,629},{"AR1604",691,628},{"AR1607",600,500},{"AR1700",3375,142},{"AR1800",1325,56},
        {"AR1901",1553,1162},{"AR2000",4065,75},{"AR2011",718,541},{"AR2012",779,627},{"AR2100",4889,232},{"AR2102",282,413},
    },
    ["denoised-water3"] = {
        {"AR2210",1057,1278},{"AR2300",4497,2612},{"AR2500",404,125},{"AR2600",3856,115},{"AR2602",368,1150},{"AR2700",600,500},{"AR2804",1479,938},
        {"AR2805",1475,950},{"AR2903",1278,364},{"AR3000",1179,641},{"AR3024",453,450},{"AR3025",337,768},{"AR5000",2340,1017},{"AR5010",728,548},
        {"AR5200",2053,404},{"AR5201",2334,606},{"AR5203",3653,528},{"AR5204",1045,2334},{"AR6008",362,744},{"AR6300",30,852},
    },
    ["denoised-dry"] = {
        {"AR0020",843,420},{"AR0307",539,2451},{"AR0400",3478,1409},{"AR0406",1276,2022},{"AR0510",230,1256},{"AR0602",1993,316},{"AR0711",2763,931},
        {"AR0800",1847,2077},{"AR0801",450,3526},{"AR0903",1923,1506},{"AR1300",4608,3412},{"AR1400",4888,1659},{"AR1512",621,1979},
        {"AR1900",5058,2763},{"AR2200",4150,2458},{"AR2400",3890,844},{"AR2800",4406,3328},{"AR2806",3736,308},{"AR2900",3014,1770},
        {"AR3001",2274,1783},{"AR3016",600,500},{"AR4000",600,500},{"AR4500",1985,1152},{"AR5500",497,1032},{"AR6100",1440,152},{"AR6400",81,1191},
    },
}
for branch, places in pairs(TOURS) do
    B[branch] = function(s)
        local list = {}
        for _, place in ipairs(places) do
            for _, step in ipairs({s.visit(place[1], place[2], place[3]),
                s.fire("look", {"Explore()", ("MoveViewPoint([%d.%d],INSTANT)"):format(place[2], place[3])}), pause(10),
                s.shot(place[1]:lower())}) do list[#list+1] = step end
        end
        return list
    end
end
-- Hlondeth by day, by night and on its local map; a mod quest area which borrows an HD map (AR1201).
B["ctb-night"] = function(s)
    local list = {}
    for _, place in ipairs({{"AR3610",1504,155},{"AR3588",1623,1436},{"AR3530",1568,2053}}) do
        local name = place[1]:lower()
        for _, step in ipairs({s.visit(place[1], place[2], place[3]), s.fire("noon", {"Explore()", "DayNight(NOON)"}), pause(20), s.shot(name.."-day"),
            s.localmap(name.."-map"), s.fire("night", {"DayNight(MIDNIGHT)"}), pause(20), s.shot(name.."-night"),
            s.fire("day", {"DayNight(NOON)"}), pause(10)}) do list[#list+1] = step end
    end
    return list
end
-- Candlekeep Chores: its own trigger, the library of the first dungeon, once Imoen has spoken there.
B["ctb-chores"] = function(s)
    return {
        s.travel("AR0602", 3680, 2960), s.calm(), s.fire("library", {'SetGlobal("ImoenLibrary","AR0602",2)'}),
        s.wait("candlekeep", function() return area() == "AR3501" end, 45), pause(60), s.shot("arrival"),
        s.calm(60), s.shot("free"), s.localmap("map"),
    }
end
-- BP-BGT Worldmap: revealed destination outside the city, trip and return, then its Throne of Bhaal copy.
B["wmp-trip"] = function(s)
    return {
        s.calm(), s.act("reveal", {'RevealAreaOnMap("AR1100")','RevealAreaOnMap("AR2000")','RevealAreaOnMap("AR1300")'}),
        s.travel("AR0020", 1000, 700), s.calm(), s.worldmap("AR1100"), s.calm(), s.center(), s.shot("umar"),
        s.worldmap("AR2000"), s.calm(60), s.center(), s.shot("trademeet"),
    }
end
local function lookmap(s, name)
    return {label="look "..name, limit=20, start=function(step) step.phase = 1 end, done=function(step)
        if step.phase == 1 then worldMapScreen:StartWorldMap(0); e:SelectEngine(worldMapScreen); step.phase = 2
        elseif step.phase == 2 and menu("WORLD_MAP") then
            step.polls = (step.polls or 0) + 1
            if step.polls > 12 then BG2HDQA_MediaSeen = false; log("shot "..name); step.phase = 3 end
        elseif step.phase == 3 and BG2HDQA_MediaSeen then worldMapScreen:OnCancelButtonClick(); step.phase = 4
        -- The world map closes on the local map.
        elseif step.phase == 4 and menu("AREA_MAP") then e:GetActiveEngine():OnLeftPanelButtonClick(0); step.phase = 5 end
        return step.phase == 5 and menu("WORLD_ACTIONBAR")
    end}
end
B["wmp-look"] = function(s) return {s.calm(), lookmap(s, "map")} end
B["wmp-tob"] = function(s)
    return {
        s.fire("expansion", {"MoveToExpansion()"}), s.arrive("AR4000", 60), s.var("EnteredAR4000","AR4000",1,40), s.calm(60),
        s.travel("AR5000", 1276, 2316), s.calm(60), lookmap(s, "tob-map"),
    }
end
-- Check the Bodies with BP-BGT Worldmap: its areas are reached only through that map, from the city gates.
B["ctb-worldmap"] = function(s)
    return {
        s.travel("AR0020", 1000, 700), s.calm(), s.act("reveal", {'RevealAreaOnMap("AR3597")','RevealAreaOnMap("AR3610")'}),
        s.worldmap("AR3597"), s.calm(60), s.center(), s.shot("ranch"),
    }
end
