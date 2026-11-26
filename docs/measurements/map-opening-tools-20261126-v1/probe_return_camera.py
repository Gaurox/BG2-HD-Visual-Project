"""Read the camera field offsets from EEex on the private game copy."""

import argparse

import return_30fps as prior


def prepare(args):
    result = prior.prepare(args)
    script = prior.bench.CLONE / "EEex_scripts/EEex_UncapFPS.lua"
    suffix = b'''\nlocal auditOriginalCameraHook=EEex_UncapFPS_LuaHook_CheckKeyboardScroll
local auditCameraDone=false
function EEex_UncapFPS_LuaHook_CheckKeyboardScroll(...)
    if not auditCameraDone then
        local area=EEex_Area_GetVisible()
        if area and area.m_resref:get()=="AR1000" then
            auditCameraDone=true
            local ok,err=pcall(function()
                local ch=EngineGlobals.g_pBaldurChitin
                local world=ch.m_pEngineWorld
                local base=EEex_UDToPtr(world)
                local view=EEex_UDToPtr(world.m_ptOriginalView)-base
                local rect=EEex_UDToPtr(world.m_rOriginalViewPort)-base
                Infinity_SetINIValue("MapPreloadAudit","CameraOffsets",string.format("%X %X",view,rect))
                Infinity_SetINIValue("MapPreloadAudit","LuaLibraries",string.format("%s %s",tostring(package and type(package.loadlib)),tostring(io and type(io.open))))
            end)
            if not ok then Infinity_SetINIValue("MapPreloadAudit","CameraError",tostring(err)) end
        end
    end
    return auditOriginalCameraHook(...)
end
'''
    with script.open("ab") as output:
        output.write(suffix)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label")
    args = parser.parse_args()
    args.variant = "budget"
    args.area, args.renderer, args.zoom = "AR1000", "dual", "on"
    args.pan = True
    args.stable_files = False
    args.notes = args.marker = None
    prior.bench.prepare = prepare
    prior.bench.run(args)
