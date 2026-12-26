-- Controle court : douze personnages, douze armes, une seule prise (copie d'essai seulement)
local q = EEex_Action_QueueResponseStringOnAIBase
local eval = EEex_Trigger_EvalConditionalStringAsAIBase
local function fx(s, t) t.durationType=1; t.sourceID=s.m_id; t.sourceTarget=s.m_id; EEex_GameObject_ApplyEffect(s, t) end
-- taille (animation), arme, munition ou main gauche, emplacement, depart x y, arrivee x y
local L = {
 {0x5002,"HAMM01",nil,nil,1690,1380,1748,1408},{0x5002,"SW1H07",nil,nil,1700,1500,1750,1458},{0x5002,"SLNG01","BULL01","SLOT_AMMO0",1660,1440,1665,1445},
 {0x6311,"DAGG01","SW1H07","SLOT_SHIELD",1870,1350,1832,1402},{0x6110,"STAF01",nil,nil,1840,1530,1835,1460},{0x6311,"BOW01","AROW01","SLOT_AMMO0",1900,1395,1905,1390},
 {0x6110,"SW1H53",nil,nil,1960,1345,1998,1382},{0x6110,"XBOW01","BOLT01","SLOT_AMMO0",1920,1460,1915,1455},{0x6100,"BLUN04",nil,nil,1960,1440,2000,1428},
 {0x6100,"BLUN02",nil,nil,2130,1345,2086,1380},{0x6100,"STAF11",nil,nil,2140,1440,2085,1432}}
local FOES = {{1790,1430},{2042,1405}}
local S = {}
local function near(p, x, y, kind)
    local best, bd
    for _,s in ipairs(EEex_Area_GetAllOfTypeStringInRange(p.m_pArea, x, y, kind, 90, false, nil, nil)) do
        local d=(s.m_pos.x-x)^2+(s.m_pos.y-y)^2; if s.m_id~=p.m_id and not S[s.m_id] and (not bd or d<bd) then best,bd=s,d end
    end
    return best
end
local function mute(s) for _,l in ipairs({"OVERRIDE","AREA","SPECIFICS","CLASS","RACE","GENERAL","DEFAULT"}) do q(('ChangeAIScript("",%s)'):format(l),s) end end
function BG2HDT_Create()
    local p = EEex_Sprite_GetInPortrait(0)
    for i=0,1 do local s=EEex_Sprite_GetInPortrait(i); if s then mute(s); q('JumpToPoint([1500.1700])',s) end end
    for _,f in ipairs(FOES) do q(('CreateCreature("OGRE01",[%d.%d],0)'):format(f[1],f[2]),p) end
    for _,c in ipairs(L) do q(('CreateCreature("JAHEIR7",[%d.%d],0)'):format(c[5],c[6]),p) end
    q('MoveViewPoint([1920.1420],INSTANT)',p); print("BG2HD_TTA create")
end
function BG2HDT_Arm()
    local p = EEex_Sprite_GetInPortrait(0); local n=0
    for _,f in ipairs(FOES) do local s=near(p,f[1],f[2],"[ENEMY]")
        if s then S[s.m_id]=true; mute(s); q(('JumpToPoint([%d.%d])'):format(f[1],f[2]),s); fx(s,{effectID=208,effectAmount=1}); fx(s,{effectID=45,dwFlags=0}); fx(s,{effectID=53,dwFlags=2,effectAmount=0xC300}); fx(s,{effectID=18,effectAmount=2000,dwFlags=0}); n=n+100 end
    end
    for _,c in ipairs(L) do local s=near(p,c[5],c[6],"[ANYONE]")
        if s then S[s.m_id]=true; c.s=s.m_id; n=n+1; mute(s); q('ChangeEnemyAlly(Myself,ALLY)',s); q('DestroyAllEquipment()',s); fx(s,{effectID=53,dwFlags=2,effectAmount=c[1]}); fx(s,{effectID=1,effectAmount=4,dwFlags=1})
            q(('JumpToPoint([%d.%d])'):format(c[5],c[6]),s); q(('CreateItem("%s",1,0,0)'):format(c[2]),s); q(('XEquipItem("%s",Myself,SLOT_WEAPON0,EQUIP)'):format(c[2]),s)
            if c[3] then q(('CreateItem("%s",%d,0,0)'):format(c[3],c[4]=="SLOT_AMMO0" and 40 or 1),s); q(('XEquipItem("%s",Myself,%s,EQUIP)'):format(c[3],c[4]),s) end
            q('SelectWeaponAbility(SLOT_WEAPON0,0)',s) end
    end
    q('JumpToPoint([1955.1395])',p); local o=EEex_Sprite_GetInPortrait(1); if o then q('JumpToPoint([1740.1530])',o) end
    print("BG2HD_TTA arm="..n)
end
function BG2HDT_Go()
    for _,c in ipairs(L) do local s=c.s and EEex_GameObject_Get(c.s)
        if s then q('SmallWait(8)',s); q(('MoveToPoint([%d.%d])'):format(c[7],c[8]),s); for _=1,3 do q('AttackOneRound(NearestEnemyOf(Myself))',s) end end end
    print("BG2HD_TTA go")
end
function BG2HDT_Check()
    local o={}; for i,c in ipairs(L) do local s=c.s and EEex_GameObject_Get(c.s); o[i]=c[2].."="..tostring(s and eval(('HasItemEquipedReal("%s",Myself)'):format(c[2]),s)) end
    print("BG2HD_TTA check "..table.concat(o," "))
end
print("BG2HD_TTA ready")
