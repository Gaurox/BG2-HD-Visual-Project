"""Compare targeted return queues at 30 FPS in the private AR1000 bench."""

import argparse
import re
import sys

from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[3] / ".tmp/map-opening-vanilla-20261126-v1"))
import closing_trial as bench


prepare_reference = bench.prepare
focus_reference = bench.ui.focus_game


def efficiency_cores():
    sys.path.insert(0, str(bench.ROOT.parent / "ar1000-cpu-affinity-20261124-v1"))
    from affinite import cpu_brand, processor_cores

    assert "i7-13700KF" in cpu_brand()
    cores = [mask.bit_length() - 1 for mask, smt in processor_cores() if not smt and mask.bit_count() == 1]
    assert len(cores) == 8
    return cores[:2]


def configure_affinity(cpus):
    process = None

    def focus():
        nonlocal process
        focus_reference()
        if process is None:
            window = bench.game()
            pid = bench.win32process.GetWindowThreadProcessId(window)[1]
            process = bench.psutil.Process(pid)
            assert cpus and set(cpus) <= set(process.cpu_affinity())
            process.cpu_affinity(cpus)
            assert process.cpu_affinity() == cpus
            print(f"Private game limited to logical CPUs {cpus}", flush=True)

    bench.ui.focus_game = focus


def hold_bank(content):
    bank_start = b"local original = EEex_UncapFPS_LuaHook_CheckKeyboardScroll"
    condition = b"local desired = isMap or (mapBank and inZoom)"
    snapshot = b'if lastState=="return" and not isMap and (zoom==0 or zoom==false) then'
    assert content.count(bank_start) == content.count(condition) == content.count(snapshot) == 1
    content = content.replace(bank_start, b"local auditKeepVanilla=false\n" + bank_start)
    content = content.replace(condition, b"local desired = isMap or (mapBank and (inZoom or auditKeepVanilla))")
    content = content.replace(snapshot, snapshot.replace(b"and not isMap", b"and not isMap and not auditKeepVanilla"))
    start = b"local pending, peakInterval, worstCall, late= nil,0,0,0"
    returning = b'    local returning=auditContinueDuringReturn and xOld~=nil and (zoom==true or (type(zoom)=="number" and zoom~=0))'
    end = b"            frameRequests=frameRequests+1\n        end\n    end\nend"
    assert content.count(start) == content.count(returning) == content.count(end) == 1
    content = content.replace(start, start + b"\nlocal holdStart,holdX,holdY\nlocal holdFrames=0")
    area_guard = b'    if not area or area.m_resref:get()~="AR1000" then return end'
    probe, target = content.rsplit(area_guard, 1)
    content = probe + b'''    if not area or area.m_resref:get()~="AR1000" then
        auditKeepVanilla=false
        xOld,yOld,holdStart=nil,nil,nil
        queue={}
        return
    end''' + target
    failure = b'if not ok then blocked=true Infinity_SetINIValue("MapPreloadAudit","TargetError",tostring(err)) end'
    assert content.count(failure) == 1
    content = content.replace(failure, failure.replace(b"blocked=true", b"blocked=true auditKeepVanilla=false"))
    content = content.replace(returning, b'''    local zoomActive=zoom==true or (type(zoom)=="number" and zoom~=0)
    local now=EEex_Utility_GetMicroseconds()
    local holdEligible=not isMap and not zoomActive and xOld~=nil and #queue>0
    auditKeepVanilla=false
    if holdEligible then
        local x,y=area.m_cInfinity.nNewX,area.m_cInfinity.nNewY
        if not holdStart then holdStart,holdX,holdY=now,x,y end
        local limit=now-holdStart>=300000
        if limit or holdX~=x or holdY~=y then
            Infinity_SetINIValue("MapPreloadAudit","HoldExit",limit and "deadline" or "camera")
            Infinity_SetINIValue("MapPreloadAudit","HoldUs",tostring(now-holdStart))
            holdStart=nil
            xOld,yOld=nil,nil
            queue={}
            return
        end
    elseif isMap then
        holdStart=nil
    end
    local returning=auditContinueDuringReturn and xOld~=nil and (zoomActive or holdEligible)''')
    return content.replace(end, end.removesuffix(b"end") + b'''    if holdEligible then
        auditKeepVanilla=#queue>0
        holdFrames=holdFrames+1
        Infinity_SetINIValue("MapPreloadAudit","HoldFrames",tostring(holdFrames))
        if not auditKeepVanilla then
            Infinity_SetINIValue("MapPreloadAudit","HoldExit","ready")
            Infinity_SetINIValue("MapPreloadAudit","HoldUs",tostring(EEex_Utility_GetMicroseconds()-holdStart))
            holdStart=nil
        end
    end
end''')


def prepare(args):
    identity = prepare_reference(args)
    profile = bench.PROFILE / "Baldur.lua"
    content = profile.read_bytes()
    content, replacements = re.subn(rb"('EEex','Uncap FPS Limit',')\d+(')", rb"\g<1>30\2", content)
    assert replacements == 1
    profile.write_bytes(content)
    active = bench.CLONE / "EEex_scripts/EEex_UncapFPS.lua"
    content = active.read_bytes()
    if args.variant in ("budget", "hold"):
        # Preserve the order and native residency check from the reference queue.
        # The second call is admitted only if the previous measured worst fits.
        start = b"    while #queue>0 do"
        stop = b'            Infinity_SetINIValue("MapPreloadAudit","TargetCreated",tostring(submitted))\n            break'
        normalized = content.replace(b"\r\n", b"\n")
        assert normalized.count(start) == normalized.count(stop) == 1
        content = normalized.replace(start, b"    local frameStart=EEex_Utility_GetMicroseconds()\n    local frameRequests=0\n" + start)
        gate = b"""        if EEex_Read32(address)<=0 then
            if frameRequests>0 and (frameRequests>=2 or EEex_Utility_GetMicroseconds()-frameStart+math.max(worstCall,3000)>8000) then
                queue[#queue+1]=page
                break
            end
"""
        page = b'        local name=string.format("A1000%02d",table.remove(queue))'
        assert content.count(page) == 1
        content = content.replace(page, b'        local page=table.remove(queue)\n        local name=string.format("A1000%02d",page)')
        condition = b"        if EEex_Read32(address)<=0 then\n"
        assert content.count(condition) == 1
        content = content.replace(condition, gate).replace(b"            pending=EEex_Utility_GetMicroseconds()", b"            pending=pending or EEex_Utility_GetMicroseconds()")
        content = content.replace(b"            res:Demand()\n            worstCall=math.max(worstCall,EEex_Utility_GetMicroseconds()-pending)",
                                  b"            local callStart=EEex_Utility_GetMicroseconds()\n            res:Demand()\n            worstCall=math.max(worstCall,EEex_Utility_GetMicroseconds()-callStart)")
        content = content.replace(stop, stop.removesuffix(b"            break") + b"            frameRequests=frameRequests+1")
        if args.variant == "hold":
            content = hold_bank(content)
        active.write_bytes(content)
    return identity


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label")
    parser.add_argument("variant", choices=("single", "budget", "hold"))
    parser.add_argument("--efficiency-cores", action="store_true")
    args = parser.parse_args()
    args.area, args.renderer, args.zoom = "AR1000", "dual", "on"
    args.pan = True
    args.stable_files = False
    args.notes = args.marker = None
    args.fps_limit = 30
    args.logical_cpus = efficiency_cores() if args.efficiency_cores else []
    if args.logical_cpus:
        configure_affinity(args.logical_cpus)
    bench.prepare = prepare
    bench.run(args)
