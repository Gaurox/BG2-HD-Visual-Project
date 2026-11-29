"""Composite the H3 bridge motion into the exact AR1300 terrain crop."""
from pathlib import Path
import json
import subprocess

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from skimage.registration import optical_flow_ilk

RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
INPUT = ROOT / ".tmp/ar1300-bridge-video-20261128"
WORK = ROOT / ".tmp/ar1300-bridge-video-20261128-v2"
SOURCE = Path("C:/Users/Adrien/Desktop/MiniMax_H3_00128_.mp4")
SIZE, PROXY, FRAMES, FPS = 2048, 512, 124, 24
BAD = {17: (16, 20), 18: (16, 20), 19: (16, 20), 85: (84, 87), 86: (84, 87)}
ASSETS = RUN / "bridge-transition"

# Traced on the 512x512 H3 proxy: frame, right fastening, outer right
# corner, outer left end of the leading edge. The outer corners include
# the protruding timbers, which extend past the fastenings.
BRIDGE_TRACE = [
    (0, (209, 65), (232, 54), (107, 165)),
    (12, (222, 69), (251, 52), (119, 187)),
    (24, (252, 83), (276, 67), (147, 197)),
    (36, (282, 113), (316, 108), (177, 221)),
    (48, (319, 159), (357, 158), (225, 269)),
    (56, (341, 195), (387, 199), (269, 314)),
    (64, (361, 238), (404, 252), (290, 346)),
    (70, (376, 268), (423, 285), (303, 394)),
    (76, (380, 299), (432, 317), (315, 433)),
    (80, (383, 320), (436, 339), (319, 450)),
    (84, (386, 337), (436, 359), (320, 456)),
    (96, (386, 336), (436, 359), (320, 455)),
    (123, (386, 336), (436, 359), (320, 455)),
]


def swept_geometry():
    """Protect the complete chain and front of the deck before feathering."""
    hull = Image.new("1", (PROXY, PROXY))
    draw = ImageDraw.Draw(hull)
    sample_times = [sample[0] for sample in BRIDGE_TRACE]
    points = np.array([sample[1:] for sample in BRIDGE_TRACE]).reshape(-1, 6)
    anchor = (175, 19)
    for index in range(FRAMES):
        latch, tip, near_tip = np.rint([
            np.interp(index, sample_times, column) for column in points.T
        ]).astype(int).reshape(3, 2).tolist()
        # The small lateral bow of the chain and source/plate registration
        # error both fit within the stroke.
        draw.line([anchor, tuple(latch)], width=19, fill=1)
        draw.polygon([(47, 349), (200, 222), tuple(tip), tuple(near_tip)], fill=1)
        draw.line([tuple(tip), tuple(near_tip)], width=21, fill=1)
        x, y = latch
        draw.ellipse((x-14, y-14, x+14, y+14), fill=1)
    return np.asarray(hull, dtype=bool)


def load_rgb(path, size):
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB").resize((size, size), Image.Resampling.LANCZOS))


def resize_plane(plane, size, mode=Image.Resampling.BILINEAR):
    return np.asarray(Image.fromarray(plane.astype("float32")).resize((size, size), mode))


def smooth(value):
    t = np.clip(value, 0, 1)
    return t * t * (3 - 2 * t)


def difference(first, second):
    return np.abs(first.astype("float32") - second.astype("float32")).mean(axis=-1)


def composite_assets():
    proxy = np.memmap(INPUT / "proxy.rgb", mode="r", dtype="u1", shape=(FRAMES, PROXY, PROXY, 3))
    full = np.memmap(INPUT / "source.rgb", mode="r", dtype="u1", shape=(FRAMES, 1440, 1440, 3))
    closed = load_rgb(RUN / "map-closed.png", SIZE)
    opened = load_rgb(RUN / "map-open.png", SIZE)
    proxy_closed = load_rgb(RUN / "map-closed.png", PROXY)
    proxy_open = load_rgb(RUN / "map-open.png", PROXY)

    # Ridge, distant masonry, and most of the approach never belong to the movie.
    zone = Image.new("1", (PROXY, PROXY))
    ImageDraw.Draw(zone).polygon([(19,155),(66,99),(135,39),(179,14),(248,16),(262,48),
        (262,120),(286,186),(324,232),(360,255),(409,302),(457,356),(450,411),
        (395,465),(295,491),(225,457),(157,415),(76,394),(29,353),(17,247)], fill=1)
    zone = np.asarray(zone).astype(bool)
    grey = lambda frame: frame.mean(axis=-1, dtype=np.float32)
    flow = {}
    for first, last in sorted(set(BAD.values())):
        flow[first, last] = (optical_flow_ilk(grey(proxy[first])/255, grey(proxy[last])/255, radius=7),
                             optical_flow_ilk(grey(proxy[last])/255, grey(proxy[first])/255, radius=7))
    anchor = np.zeros((PROXY,PROXY), bool)
    anchor[40:180,280:450] = True
    anchor[75:220,207:250] = True
    delta = np.array([np.median((frame.astype("float32") - proxy[0])[anchor], axis=0)
                      for frame in proxy])
    temporal = np.zeros((PROXY,PROXY), dtype=np.float32)
    for index, frame in enumerate(proxy):
        if index in BAD:
            continue
        adjusted = frame.astype("float32") - delta[index]
        temporal = np.maximum(temporal, gaussian_filter(difference(adjusted, proxy[0]), 2.0))
    endpoint_delta = gaussian_filter(difference(proxy_closed, proxy_open), 1.3)
    swept = swept_geometry()
    moving = (((endpoint_delta > 10) | (temporal > 12)) & zone) | swept
    # The version 1 zone excluded the right sweep before the feather. Explicit
    # geometry keeps the core opaque and leaves the fade on background pixels.
    distance = distance_transform_edt(~moving)
    matte_proxy = smooth((14 - distance) / 9)
    y,x = np.mgrid[:PROXY,:PROXY]
    border = np.minimum.reduce([x, y, PROXY-1-x, PROXY-1-y])
    matte_proxy *= smooth((border-2)/7)
    assert np.all(matte_proxy[swept] == 1), "The moving silhouette crosses the feather"
    matte = np.uint8(np.rint(np.clip(resize_plane(matte_proxy,SIZE),0,1)*255))
    assert not (matte[0].any() or matte[-1].any() or matte[:,0].any() or matte[:,-1].any())
    Image.fromarray(matte).save(RUN / "transition-matte.png")
    (ASSETS / "BRIDGE01-pregraded-2048.alpha").write_bytes(matte.tobytes())

    # Fit color using unchanged nearby surface on every frame. Anchor-based low-frequency
    # residuals correct the exposure and hue of the generated stone and timber.
    stable = (distance > 12) & (endpoint_delta < 5)
    stable[:10] = stable[-10:] = False
    stable[:,:10] = stable[:,-10:] = False
    wt = gaussian_filter(stable.astype("float32"), 29)
    blend = smooth((19 - distance) / 12)
    assert np.all(blend[swept] == 1), "The moving silhouette mixes with the endpoint terrain"
    blend_full = np.clip(resize_plane(blend, SIZE),0,1)
    dyn_y,dyn_x = np.mgrid[:1440,:1440].astype("float32")
    flow_large = {}
    for key, forward_backward in flow.items():
        flow_large[key] = [[resize_plane(axis,1440)*(1440/PROXY) for axis in field]
                           for field in forward_backward]
    capture = {}
    raw = WORK / "finished.rgb"
    static_input = []
    with raw.open("wb") as stream:
        for index in range(FRAMES):
            if index in BAD:
                first,last = BAD[index]
                t = (index-first)/(last-first)
                (fy,fx),(by,bx)=flow_large[first,last]
                first_warp = np.stack([map_coordinates(full[first,:,:,c], [dyn_y-t*fy,dyn_x-t*fx],
                                                       order=1, mode="nearest") for c in range(3)],axis=-1)
                last_warp = np.stack([map_coordinates(full[last,:,:,c], [dyn_y-(1-t)*by,dyn_x-(1-t)*bx],
                                                      order=1, mode="nearest") for c in range(3)],axis=-1)
                motion = np.uint8(np.rint(first_warp*(1-t)+last_warp*t))
            else:
                motion = full[index]
            old_weight=float(smooth((index-1)/9))
            end_weight=float(smooth((index-94)/28))
            motion_image=Image.fromarray(motion)
            candidate_proxy=np.asarray(motion_image.resize((PROXY,PROXY),Image.Resampling.LANCZOS),dtype="float32")
            source_full=np.asarray(motion_image.resize((SIZE,SIZE),Image.Resampling.LANCZOS),dtype="float32")
            for channel in range(3):
                observed=candidate_proxy[:,:,channel]
                target=proxy_closed[:,:,channel].astype("float32")
                # Fit multiplicative exposure robustly on unaffected pixels.
                gain=np.clip(np.median((target[stable]+12)/(observed[stable]+12)),.8,1.2)
                residual=np.clip(target-observed*gain,-32,32)
                bias=gaussian_filter(residual*stable,29)/np.maximum(wt,.025)
                source_full[:,:,channel]=source_full[:,:,channel]*gain+resize_plane(bias,SIZE)
            plate = opened.astype("float32") if index >= 62 else closed.astype("float32")
            merged=plate+(source_full-plate)*blend_full[:,:,None]
            if index<10:
                merged=closed*(1-old_weight)+merged*old_weight
            if index>=95:
                merged=opened*end_weight+merged*(1-end_weight)
            final=np.uint8(np.rint(np.clip(merged,0,255)))
            if index==0: assert np.array_equal(final,closed)
            if index==123: assert np.array_equal(final,opened)
            stream.write(final.tobytes())
            static_input.append(float(candidate_proxy[anchor].mean()))
            if index in {0,17,24,32,42,48,52,56,62,72,82,85,92,110,123}:
                capture[index]=Image.fromarray(final).resize((235,235),Image.Resampling.LANCZOS)
            if index % 24==0: print(f"Compositing {index}/{FRAMES}",flush=True)
    sheet = Image.new("RGB",(5*235,3*255))
    text=ImageDraw.Draw(sheet)
    for slot,(index,image) in enumerate(capture.items()):
        x,y=(slot%5)*235,(slot//5)*255
        sheet.paste(image,(x,y))
        text.text((x+4,y+237),str(index),fill="white")
    sheet.save(RUN / "transition-contact.jpg",quality=92)
    for state, data in [("closed",closed),("open",opened)]:
        hold = np.empty((SIZE,SIZE,4),np.uint8)
        hold[:,:,:3]=data[:,:,::-1]
        hold[:,:,3]=matte
        (ASSETS/f"BRIDGE01-classic-2048-{state}.bgra").write_bytes(hold.tobytes())
    report = {"source_frames":FRAMES,"fps":FPS,"reconstructed_zero_based_frames":list(BAD),
              "reconstructed_exposure_anchor":{str(i):round(static_input[i],2) for i in [16,17,18,19,20,84,85,86,87]},
              "alpha_nonzero_pixels":int(np.count_nonzero(matte)),"alpha_zero_pixels":int(np.count_nonzero(matte==0)),
              "fully_opaque_swept_geometry_pixels_at_512":int(swept.sum()),
              "sweep_covers_both_compositing_stages":True,
              "exact_native_endpoints_before_encoding":True,
              "display_basis":"Steam capture at AR1300 daytime; visible terrain nearly identical to decoded PVRZ RGB"}
    (RUN/"video-repair.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")


def encode():
    raw=WORK/"finished.rgb"
    frame_size=SIZE*SIZE*3
    matte=np.asarray(Image.open(RUN/"transition-matte.png"))
    padding=distance_transform_edt(matte==0)>12
    codec=["-an","-vf","scale=out_color_matrix=bt709,format=yuv420p","-c:v","libx264","-threads","10",
           "-preset","fast","-crf","18","-g","1","-bf","0","-colorspace","bt709",
           "-level:v","5.1","-maxrate","80M","-bufsize","80M",
           "-color_primaries","bt709","-color_trc","iec61966-2-1","-movflags","+faststart"]
    for reverse,direction in [(False,"audio"),(True,"reverse")]:
        dest=ASSETS/f"BRIDGE01-classic-2048-{direction}.mp4"
        temp=dest.with_suffix('.temp.mp4')
        args=["ffmpeg","-v","error","-nostdin","-f","rawvideo","-pixel_format","rgb24",
              "-video_size",f"{SIZE}x{SIZE}","-framerate",str(FPS),"-i"]
        order=range(FRAMES-1,-1,-1) if reverse else range(FRAMES)
        with raw.open("rb") as source, subprocess.Popen(args+["pipe:0"]+codec+[str(temp)],stdin=subprocess.PIPE) as process:
            for index in order:
                source.seek(index*frame_size)
                rgb=np.frombuffer(source.read(frame_size),np.uint8).reshape(SIZE,SIZE,3).copy()
                rgb[padding]=0
                process.stdin.write(rgb.tobytes())
            process.stdin.close()
            assert process.wait()==0
        temp.replace(dest)
        print(f"Encoded {dest.name}",flush=True)

def encode_audio():
    for reverse,name in [(False,"BRIDGE01-classic-audio.wav"),(True,"BRIDGE01-close.wav")]:
        filters=["aresample=48000", "atrim=end_sample=248000", "highpass=f=28"]
        if reverse: filters.append("areverse")
        filters.extend(["volume=-3dB", "afade=t=in:st=0:d=0.012","afade=t=out:st=5.149:d=0.018"])
        subprocess.run(["ffmpeg","-v","error","-y","-i",str(SOURCE),"-map_metadata","-1","-map","0:a:0",
                        "-af",",".join(filters),"-ar","48000","-ac","2","-c:a","pcm_s16le",
                        str(ASSETS/name)],check=True)


if __name__=="__main__":
    ASSETS.mkdir()
    composite_assets()
    encode()
    encode_audio()
