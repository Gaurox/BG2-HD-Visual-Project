"""Archive original ComfyUI MiniMax clips for one custom map animation."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess


ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def write_sidecar(path, content):
    data = content.encode("utf-8")
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Existing metadata differs: {path}")
    else:
        path.write_bytes(data)


def archive(source, output):
    if source.suffix.lower() != ".mp4" or not source.is_file():
        raise ValueError(f"Expected an original MP4: {source}")
    metadata = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(source)
    ]))
    metadata["format"]["filename"] = source.name
    tags = metadata["format"]["tags"]
    workflow = json.loads(tags.pop("workflow"))
    graph = json.loads(tags.pop("prompt"))
    prompts = [
        node["inputs"]["prompt"]
        for node in graph.values()
        if node.get("class_type", "").startswith("MiniMaxH3")
        and isinstance(node.get("inputs", {}).get("prompt"), str)
    ]
    if len(prompts) != 1 or not prompts[0].strip():
        raise ValueError(f"Expected one embedded MiniMax prompt: {source}")

    sha = digest(source)
    destination = output / source.stem
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / source.name
    if not target.exists():
        shutil.copy2(source, target)
    if digest(target) != sha:
        raise ValueError(f"Archived source differs: {target}")
    metadata["original_sha256"] = sha
    metadata["embedded_comfyui_metadata"] = {
        "workflow": "workflow.json",
        "prompt": "api-prompt.json",
        "minimax_text": "prompt.txt",
    }
    for name, content in (
        ("metadata.json", json_text(metadata)),
        ("workflow.json", json_text(workflow)),
        ("api-prompt.json", json_text(graph)),
        ("prompt.txt", prompts[0]),
    ):
        write_sidecar(destination / name, content)
    print(destination.relative_to(ROOT).as_posix())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("area")
    parser.add_argument("object")
    parser.add_argument("clips", nargs="+", type=Path)
    args = parser.parse_args()
    area, name = args.area.upper(), args.object.upper()
    if not re.fullmatch(r"[A-Z0-9_]{1,8}", area) or not re.fullmatch(r"[A-Z0-9_]{1,8}", name):
        parser.error("area and object must be resrefs")
    output = ROOT / "maps" / area / "animations" / name / "sources"
    for clip in args.clips:
        archive(clip, output)


if __name__ == "__main__":
    main()
