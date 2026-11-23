-- INTRO15F HD maps each 15 fps source frame to two 30 fps frames.
local nativeCues = {
    [70674] = {1, 200},
    [70675] = {460, 590},
    [70676] = {600, 713},
    [70677] = {727, 850},
    [70679] = {865, 1020},
    [70681] = {1025, 1192},
    [70682] = {1210, 1310},
    [70683] = {1315, 1455},
    [70684] = {1462, 1630},
    [70685] = {1642, 1742},
    [70686] = {1750, 1880},
    [70687] = {1895, 2030},
}

for _, cue in ipairs(movies) do
    local original = nativeCues[cue[4]]
    if cue[1]:lower() == 'intro15f' and original
        and cue[2] == original[1] and cue[3] == original[2] then
        cue[2] = 2 * original[1]
        -- Both bounds are inclusive in the native subtitle lookup.
        cue[3] = 2 * original[2] + 1
    end
end
