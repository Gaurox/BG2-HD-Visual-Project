-- END15FPS HD uses two decoded frames per original frame.
-- Set to 2 only for the in-game diagnostic of bottom clipping.
local verticalAlignment = nil

local nativeCues = {
    [70669] = {480, 540},
    [70670] = {1245, 1365},
    [70671] = {1387, 1465},
    [70672] = {1492, 1515},
    [70673] = {1560, 1662},
}

for _, cue in ipairs(movies) do
    local original = nativeCues[cue[4]]
    if cue[1]:lower() == 'end15fps' and original
        and cue[2] == original[1] and cue[3] == original[2] then
        cue[2] = 2 * original[1]
        -- Both bounds are inclusive in the native subtitle lookup.
        cue[3] = 2 * original[2] + 1
        if verticalAlignment ~= nil then
            cue[6] = verticalAlignment
        end
    end
end
