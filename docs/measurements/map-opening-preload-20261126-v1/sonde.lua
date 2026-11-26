local previous = EEex_UncapFPS_LuaHook_CheckKeyboardScroll
local pages, pos, lastTick, wasMap = {}, 1, nil, false
local minX,maxX,movingWorst,movingFrames,previousX=nil,nil,0,0,nil
local worstAfterThree, aboveAfterThree, worstDemand = 0,0,0
local worst, over, frames, made, firstMap = 0,0,0,0,false
local exitCount=0
local done, lastState, start, failed = false, nil, nil, false
local function write(k,v)
    Infinity_SetINIValue('MapPreloadAudit',k,tostring(v))
end
local function texture(p)
    return EEex_Read32(EEex_UDToPtr(p)+0x58) > 0
end
local function snapshot(k)
    local n=0
    for _,p in ipairs(pages) do if texture(p) then n=n+1 end end
    write(k,n)
end
local function tick()
    local area=EEex_Area_GetVisible()
    if not area or area.m_resref:get()~="AR1000" then return end
    local ch=EngineGlobals.g_pBaldurChitin
    local isMap=EEex_UDToPtr(ch.pActiveEngine)==EEex_UDToPtr(ch.m_pEngineMap)
    local zoom=ch.m_pEngineWorld.m_bAutoZooming
    local now=EEex_Utility_GetMicroseconds()
    if not start then
        start=now
        for _,name in ipairs(auditPageNames) do
            local p=assert(EEex_Resource_Fetch(name,"PVRZ"),name)
            pages[#pages+1]=p
        end
        snapshot("Initial")
    end
    if lastTick and not firstMap and not isMap then
        local dt=now-lastTick
        worst=math.max(worst,dt)
        frames=frames+1
        if frames>3 then
            local x=area.m_cInfinity.nNewX
            minX=math.min(minX or x,x)
            maxX=math.max(maxX or x,x)
            if previousX and previousX~=x then movingWorst=math.max(movingWorst,dt) movingFrames=movingFrames+1 end
            previousX=x
            worstAfterThree=math.max(worstAfterThree,dt)
            if dt>55000 then aboveAfterThree=aboveAfterThree+1 end
        end
        if dt>55000 then over=over+1 end
    end
    lastTick=now
    if isMap and not wasMap and not firstMap then
        firstMap=true
        snapshot("AtOpening")
        write("EntryToClickUs",now-start)
        write("TerrainWorstUs",worst)
        write("TerrainAbove55",over)
        write("TerrainFrames",frames)
        write("AfterThreeWorstUs",worstAfterThree)
        write("AfterThreeAbove55",aboveAfterThree)
        write("WorstDemandUs",worstDemand)
        write("CameraRangeX",(maxX or 0)-(minX or 0))
        write("MovingWorstUs",movingWorst)
        write("MovingFrames",movingFrames)
    end
    if wasMap and not isMap then
        exitCount=exitCount+1
        snapshot("ExitStart"..exitCount)
        local missing={}
        for i,p in ipairs(pages) do if not texture(p) then missing[#missing+1]=auditPageNames[i] end end
        write("Missing"..exitCount,table.concat(missing," "))
    end
    if lastState=="return" and not isMap and (zoom==0 or zoom==false) then
        snapshot("BeforeHD"..exitCount)
        local missing={}
        for i,p in ipairs(pages) do if not texture(p) then missing[#missing+1]=auditPageNames[i] end end
        write("BeforeMissing"..exitCount,table.concat(missing," "))
        lastState="restored"
    end
    if isMap then lastState="return" end
    wasMap=isMap
    if auditEnabled and not firstMap and pos<=#pages then
        local p=pages[pos]
        if not texture(p) then
            local started=EEex_Utility_GetMicroseconds()
            p:Demand()
            worstDemand=math.max(worstDemand,EEex_Utility_GetMicroseconds()-started)
            assert(texture(p),"Demand did not produce GL texture at "..pos)
            made=made+1
        end
        pos=pos+1
        if pos>#pages then
            snapshot("Completed")
            write("Created",made)
            write("CompletedUs",EEex_Utility_GetMicroseconds()-start)
        end
    end
end
function EEex_UncapFPS_LuaHook_CheckKeyboardScroll(...)
    if not failed then
        local ok,err=pcall(tick)
        if not ok then failed=true write("Error",err) end
    end
    return previous(...)
end
