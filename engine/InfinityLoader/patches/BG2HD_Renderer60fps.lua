-- BG2HD is graphics-only. EEex 1.2.0's extended creature marshalling writes
-- X-BIV1.0 records that the vanilla engine cannot unmarshal. Keep the HD
-- runtime save-neutral so new save chains remain loadable without EEex.
EEex_Debug_DisableExtraCreatureMarshalling = true

EEex_DisableCodeProtection()
EEex_InitLuaBindings("InfinityEngine-Enhancer")
EEex_EnableCodeProtection()

-- BG2 HD's 60 Hz presentation / 30 Hz simulation contract applies at each
-- initialization, including profiles migrated from the former 30 FPS default.
-- EEex 1.2.0's fromRead path updates the live option and its callback without
-- persisting BG2 HD's settings into the player's external EEex profile.
EEex_GameState_AddInitializedListener(function()
    EEex_Options_Get("EEex_UncapFPS_AISpeed"):_set(30, true, true)
    EEex_Options_Get("EEex_UncapFPS_FPSLimit"):_set(60, true, true)
    EEex_Options_Get("EEex_UncapFPS_EnableFPSLimit"):_set(1, true, true)
    EEex_Options_Get("EEex_UncapFPS_Enable"):_set(1, true, true)
end)
