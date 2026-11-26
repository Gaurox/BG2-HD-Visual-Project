local previous = EEex_UncapFPS_LuaHook_CheckKeyboardScroll
local xOld,yOld,blocked,submitted=nil,nil,false,0
local queue={}
local pending, peakInterval, worstCall, late= nil,0,0,0
local function tick()
    if pending then
        local gap=EEex_Utility_GetMicroseconds()-pending
        peakInterval=math.max(peakInterval,gap)
        if gap>55000 then late=late+1 end
        Infinity_SetINIValue("MapPreloadAudit","TargetFollowingMaxUs",tostring(peakInterval))
        Infinity_SetINIValue("MapPreloadAudit","TargetAbove55",tostring(late))
        pending=nil
    end
    local area=EEex_Area_GetVisible()
    if not area or area.m_resref:get()~="AR1000" then return end
    local ch=EngineGlobals.g_pBaldurChitin
    local world=ch.m_pEngineWorld
    local zoom=world.m_bAutoZooming
    local isMap=EEex_UDToPtr(ch.pActiveEngine)==EEex_UDToPtr(ch.m_pEngineMap)
    local returning=auditContinueDuringReturn and xOld~=nil and (zoom==true or (type(zoom)=="number" and zoom~=0))
    if not isMap and not returning then
        xOld,yOld=nil,nil
        queue={}
        return
    end
    local x,y=world.m_ptOriginalView.x,world.m_ptOriginalView.y
    if xOld==nil then xOld,yOld=x,y end
    if x~=xOld or y~=yOld then
        xOld,yOld=x,y
        local v=world.m_rOriginalViewPort
        local halfW,halfH=(v.right-v.left)/2,(v.bottom-v.top)/2
        Infinity_SetINIValue("MapPreloadAudit","Selected",string.format("%d %d %.1f %.1f",x,y,halfW,halfH))
        local seen={}
        queue={}
        for row=math.max(0,math.floor((y-halfH)/64)-1),math.min(59,math.floor((y+halfH)/64)+1) do
            for col=math.max(0,math.floor((x-halfW)/64)-1),math.min(79,math.floor((x+halfW)/64)+1) do
                for _,page in ipairs(classes[grid[row*80+col+1]]) do
                    if not seen[page] then
                        seen[page]=true
                        queue[#queue+1]=page
                    end
                end
            end
        end
    end
    while #queue>0 do
        local name=string.format("A1000%02d",table.remove(queue))
        local res=assert(EEex_Resource_Fetch(name,"PVRZ"))
        local address=EEex_UDToPtr(res)+0x58
        if EEex_Read32(address)<=0 then
            pending=EEex_Utility_GetMicroseconds()
            res:Demand()
            worstCall=math.max(worstCall,EEex_Utility_GetMicroseconds()-pending)
            Infinity_SetINIValue("MapPreloadAudit","TargetMaxDemandUs",tostring(worstCall))
            assert(EEex_Read32(address)>0,name)
            submitted=submitted+1
            Infinity_SetINIValue("MapPreloadAudit","TargetCreated",tostring(submitted))
            break
        end
    end
end
function EEex_UncapFPS_LuaHook_CheckKeyboardScroll(...)
    if not blocked then
        local ok,err=pcall(tick)
        if not ok then blocked=true Infinity_SetINIValue("MapPreloadAudit","TargetError",tostring(err)) end
    end
    return previous(...)
end
