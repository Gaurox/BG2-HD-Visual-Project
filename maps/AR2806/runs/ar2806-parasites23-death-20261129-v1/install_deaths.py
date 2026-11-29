"""Install P2/P3 deaths on Steam dev and verify the already installed P1."""

import argparse
import json
from pathlib import Path
import sys

RUN = Path(__file__).resolve().parent
P1_RUN = RUN.with_name("ar2806-parasite1-death-20261129-v1")
sys.path.insert(0, str(P1_RUN))
from install_dev import install


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("renderer", type=Path)
    args = parser.parse_args()
    report = json.loads((RUN / "media.json").read_bytes())
    p1 = json.loads((P1_RUN / "media.json").read_bytes())
    install(RUN, report["parasites"], args.renderer,
            {f"CREAT1/{name}": sha for name, sha in p1["assets"].items()})


if __name__ == "__main__":
    main()
