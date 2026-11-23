"""Import only hash-matching raw files from the local M4 handoff ZIP."""

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, required=True)
    args = parser.parse_args()
    data = ROOT / "data"
    manifest = json.loads((data / "corpus/manifest.json").read_text(encoding="utf-8"))
    planned = []
    with ZipFile(args.pack) as archive:
        for source in manifest:
            target = (data / source["file"]).resolve()
            if not target.is_relative_to((data / "raw").resolve()):
                raise ValueError("Manifest path is outside data/raw")
            payload = archive.read("data/" + source["file"])
            if hashlib.sha256(payload).hexdigest() != source["sha256"]:
                raise ValueError("Source hash mismatch: " + source["doc_id"])
            if (
                target.exists()
                and hashlib.sha256(target.read_bytes()).hexdigest() != source["sha256"]
            ):
                raise ValueError(
                    "A different local source already exists: " + source["doc_id"]
                )
            planned.append((target, payload))
    for target, payload in planned:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_bytes(payload)
    print(f"{len(planned)} raw sources verified; files remain ignored by Git.")


if __name__ == "__main__":
    main()
