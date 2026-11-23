-- MELISSAN HD uses a 30 fps timeline for the original 15 fps cues.
local nativeCues = {
    [74085] = {167, 197},
    [74086] = {217, 280},
    [74087] = {302, 405},
    [74088] = {425, 1515},
}

for _, cue in ipairs(movies) do
    local original = nativeCues[cue[4]]
    if cue[1]:lower() == 'melissan' and original
        and cue[2] == original[1] and cue[3] == original[2] then
        cue[2] = 2 * original[1]
        -- Both bounds are inclusive in the native subtitle lookup.
        cue[3] = 2 * original[2] + 1
    end
end
