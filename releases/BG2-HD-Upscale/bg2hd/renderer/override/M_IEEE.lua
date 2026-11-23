-- BG2HD is graphics-only. EEex 1.2.0's extended creature marshalling writes
-- X-BIV1.0 records that the vanilla engine cannot unmarshal. Keep the HD
-- runtime save-neutral so new save chains remain loadable without EEex.
EEex_Debug_DisableExtraCreatureMarshalling = true

EEex_DisableCodeProtection()
EEex_InitLuaBindings("InfinityEngine-Enhancer")
EEex_EnableCodeProtection()

-- A fresh EEex profile renders uncapped, which can make UI tooltips flicker.
-- Seed the two options together and respect any explicit player preference.
EEex_GameState_AddInitializedListener(function()
    local missing = "BG2HD-FPS-UNSET"
    if Infinity_GetINIString("EEex", "Uncap FPS Limit Enabled", missing) == missing
        and Infinity_GetINIString("EEex", "Uncap FPS Limit", missing) == missing then
        EEex_Options_Get("EEex_UncapFPS_FPSLimit"):set(30)
        EEex_Options_Get("EEex_UncapFPS_EnableFPSLimit"):set(1)
    end
end)
