-- Analyse : chute puis relevement (copie d'essai seulement)
local q = EEex_Action_QueueResponseStringOnAIBase
local L = {{0x6000,1740,1400,1},{0x5011,1800,1440,1},{0x6210,1860,1400,1},{0x7F00,1920,1440},{0x7F09,1985,1385},{0xA000,2050,1440},{0x8100,1690,1455},{0xC600,1985,1470},{0x6402,2130,1390}}
local S = {}
local function near(p, x, y)
    local best, bd
    for _,s in ipairs(EEex_Area_GetAllOfTypeStringInRange(p.m_pArea, x, y, "[ANYONE]", 60, false, nil, nil)) do
        local d=(s.m_pos.x-x)^2+(s.m_pos.y-y)^2; if s.m_id~=p.m_id and not S[s.m_id] and (not bd or d<bd) then best,bd=s,d end
    end
    return best
end
local function mute(s) for _,l in ipairs({"OVERRIDE","AREA","SPECIFICS","CLASS","RACE","GENERAL","DEFAULT"}) do q(('ChangeAIScript("",%s)'):format(l),s) end end
function BG2HDT_Create()
    local p = EEex_Sprite_GetInPortrait(0)
    for i=0,1 do local s=EEex_Sprite_GetInPortrait(i); if s then mute(s); q('JumpToPoint([1500.1700])',s) end end
    for _,c in ipairs(L) do q(('CreateCreature("JAHEIR7",[%d.%d],0)'):format(c[2],c[3]),p) end
    q('MoveViewPoint([1920.1420],INSTANT)',p); print("BG2HD_TTA create")
end
function BG2HDT_Arm()
    local p = EEex_Sprite_GetInPortrait(0); local n=0
    for _,c in ipairs(L) do local s=near(p,c[2],c[3])
        if s then S[s.m_id]=true; c.s=s.m_id; n=n+1; mute(s); q('ChangeEnemyAlly(Myself,ALLY)',s)
            if c[4] then q('DestroyAllEquipment()',s); for _,o in ipairs({{"SW1H04","SLOT_WEAPON0"},{"SHLD05","SLOT_SHIELD"},{"HELM03","SLOT_HELMET"}}) do q(('CreateItem("%s",1,0,0)'):format(o[1]),s); q(('XEquipItem("%s",Myself,%s,EQUIP)'):format(o[1],o[2]),s) end; q('SelectWeaponAbility(SLOT_WEAPON0,0)',s) end
            EEex_GameObject_ApplyEffect(s,{effectID=53,durationType=1,dwFlags=2,effectAmount=c[1],sourceID=s.m_id,sourceTarget=s.m_id}); print(("BG2HD_TTA actor=%d anim=0x%X"):format(s.m_id,c[1])) end
    end
    q('JumpToPoint([1890.1500])',p); print("BG2HD_TTA arm="..n)
end
function BG2HDT_Go()
    for _,c in ipairs(L) do local s=c.s and EEex_GameObject_Get(c.s)
        if s then EEex_GameObject_ApplyEffect(s,{effectID=39,durationType=0,duration=4,sourceID=s.m_id,sourceTarget=s.m_id}) end end
    print("BG2HD_TTA go")
end
function BG2HDT_Check() print("BG2HD_TTA check") end
print("BG2HD_TTA ready")
