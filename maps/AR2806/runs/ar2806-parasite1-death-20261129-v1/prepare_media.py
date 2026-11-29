"""Pack the P1 death clip and its positional audio for the terrain renderer."""

from hashlib import file_digest
import io
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

RUN = Path(__file__).resolve().parent
AREA = RUN.parents[1]
ROOT = RUN.parents[3]
COUNT, FPS, AUDIO_RATE = 56, 24, 48000
ENDPOINT_BLEND_FRAMES = 4


def digest(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)


def prepare_one(number, run):
    name = f"CREAT{number}"
    idle = json.loads((RUN.with_name("ar2806-parasites-idle-validated-20261129-v1") / "media.json").read_bytes())
    layout = idle["parasites"][name]
    size = tuple(layout["size"])
    source = AREA / f"animations/{name}/sources/P{number}D"
    clip = source / f"P{number}D.mp4"
    metadata = json.loads((source / "metadata.json").read_bytes())
    video, = (stream for stream in metadata["streams"] if stream["codec_type"] == "video")
    assert (video["width"], video["height"]) == size
    assert video["avg_frame_rate"] == "24/1" and int(video["nb_frames"]) == COUNT
    assert digest(clip) == metadata["original_sha256"]
    graph = json.loads((source / "api-prompt.json").read_bytes())
    model, = (node for node in graph.values() if node["class_type"] == "MiniMaxH3ImageToVideo")
    references = {}
    endpoints = []
    for role in ("first_frame", "last_frame"):
        node = graph[model["inputs"][role][0]]
        assert node["class_type"] == "LoadImage"
        reference = source / "references" / node["inputs"]["image"]
        assert [digest(reference)] == node["is_changed"]
        references[role] = {"path": reference.relative_to(ROOT).as_posix(), "sha256": digest(reference)}
        with Image.open(reference) as image:
            assert image.size == size
            endpoints.append(image.convert("RGB"))

    assert references["first_frame"]["sha256"] == layout["reference_sha256"]
    runtime = run / "runtime" / name
    runtime.mkdir(parents=True, exist_ok=True)
    pixels = size[0] * size[1]
    with TemporaryDirectory() as directory:
        temp = Path(directory)
        rgb = temp / "frames.rgb"
        ffmpeg("-i", clip, "-map", "0:v:0", "-pix_fmt", "rgb24", "-f", "rawvideo", rgb)
        assert rgb.stat().st_size == pixels * 3 * COUNT
        with rgb.open("rb") as frames, (runtime / "death.bc1").open("wb") as output:
            for index in range(COUNT):
                frame = Image.frombytes("RGB", size, frames.read(pixels * 3))
                if index < ENDPOINT_BLEND_FRAMES:
                    frame = Image.blend(endpoints[0], frame, index / ENDPOINT_BLEND_FRAMES)
                elif COUNT - 1 - index < ENDPOINT_BLEND_FRAMES:
                    frame = Image.blend(endpoints[1], frame, (COUNT - 1 - index) / ENDPOINT_BLEND_FRAMES)
                with io.BytesIO() as encoded:
                    frame.save(encoded, format="DDS", pixel_format="DXT1")
                    data = encoded.getvalue()
                assert data[84:88] == b"DXT1" and len(data) == 128 + pixels // 2
                output.write(data[128:])
        pcm = temp / "clip.s16"
        ffmpeg("-i", clip, "-map", "0:a:0", "-ac", 1, "-ar", AUDIO_RATE, "-f", "s16le", pcm)
        length = COUNT * AUDIO_RATE // FPS
        samples = np.fromfile(pcm, dtype="<i2").astype(np.float64)[:length]
        samples = np.pad(samples, (0, length - len(samples)))
        samples -= samples.mean()
        ramp = .5 - .5 * np.cos(np.linspace(0, np.pi, 576))
        samples[:576] *= ramp
        samples[-576:] *= ramp[::-1]
        (runtime / "death.pcm").write_bytes(np.rint(np.clip(samples, -32768, 32767)).astype("<i2").tobytes())

    return {
        "schema_version": 1, "area": "AR2806", "object": layout["wed_object"], "kind": "death",
        "source": clip.relative_to(ROOT).as_posix(), "source_sha256": digest(clip),
        "references": references, "wed_index": layout["wed_index"], "world_rect_x1": layout["world_rect_x1"],
        "video": {"format": "BC1", "size": size, "fps": FPS, "frame_count": COUNT,
                  "endpoint_blend_frames": ENDPOINT_BLEND_FRAMES},
        "audio": {"format": "PCM s16le mono 48000 Hz", "sample_count": length,
                  "emitter_x1": layout["emitter_x1"], "full_gain_x1": idle["audio"]["full_gain_x1"],
                  "silence_x1": idle["audio"]["silence_x1"]},
        "map": idle["map"],
        "assets": {name: digest(runtime / name) for name in ("death.bc1", "death.pcm")},
    }


def main():
    report = prepare_one(1, RUN)
    (RUN / "media.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
