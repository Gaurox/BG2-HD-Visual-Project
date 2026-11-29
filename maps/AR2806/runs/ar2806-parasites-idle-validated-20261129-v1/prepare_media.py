"""Reproduce the three validated AR2806 idle loops from local source clips."""

import importlib.util
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

RUN = Path(__file__).resolve().parent
PREVIEW = RUN.with_name("ar2806-parasites13-idle-preview-20261129-v1")
spec = importlib.util.spec_from_file_location("ar2806_idle_encoder", PREVIEW / "prepare_media.py")
encoder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(encoder)


def main():
    manifest = json.loads((RUN / "media.json").read_bytes())
    runtime = RUN / "runtime"
    with TemporaryDirectory() as directory:
        stage = Path(directory)
        for number in (1, 2, 3):
            name = f"CREAT{number}"
            info = manifest["parasites"][name]
            layout = {
                "index": info["wed_index"],
                "rectangle": info["world_rect_x1"],
                "size": info["size"],
                "reference": info["reference"],
                "audio": True,
            }
            encoded = encoder.prepare_one(number, layout, stage / name)
            for field in ("source", "sha256", "reference_sha256", "fps", "frame_count", "assets"):
                if encoded[field] != info[field]:
                    raise ValueError(f"{name}: {field} differs from the validated manifest")
        shutil.copytree(stage, runtime, dirs_exist_ok=True)
    print(runtime)


if __name__ == "__main__":
    main()
