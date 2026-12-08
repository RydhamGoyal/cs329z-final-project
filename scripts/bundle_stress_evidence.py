"""Export the original v2/v3 recordings and scored tables with file checksums."""

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile


COMMITS = {"v2": "f351ee2f88aa877bfe856e4729e036124e0eef40",
           "v3": "1cafbcdeab2ac8727e8c939ac845e6e898988258"}


def bundle_files(root):
    for label, commit in COMMITS.items():
        trial = root / "outputs" / f"stress_batch_{label}"
        manifest = json.loads((trial / "manifest.json").read_text())
        if manifest["code_commit"] != commit:
            raise ValueError(f"Unexpected run commit for {label}")
        for filename in ("manifest.json", "progress.json"):
            yield trial / filename
        yield from sorted((trial / "analysis").iterdir())
        for group in manifest["groups"]:
            for arm in group["arms"]:
                filename = f"{group['key']}__{arm}.json"
                yield trial / "runs" / filename
    yield from sorted((root / "planning" / "analysis").glob("V3_*"))


def add(archive, name, data):
    entry = tarfile.TarInfo(name)
    entry.mode = 0o644
    entry.size = len(data)
    archive.addfile(entry, io.BytesIO(data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    files = list(bundle_files(args.root))
    if missing := [path for path in files if not path.is_file()]:
        raise SystemExit(f"Missing or non-file evidence paths: {missing[:5]}")
    if args.out.exists():
        raise SystemExit(f"Evidence archive already exists: {args.out}")
    checksums = []
    with args.out.open("xb") as output:
        with gzip.GzipFile(filename="", mode="wb", fileobj=output, mtime=0, compresslevel=3) as compressed:
            with tarfile.open(fileobj=compressed, mode="w|") as archive:
                for path in files:
                    name = path.relative_to(args.root).as_posix()
                    data = path.read_bytes()
                    checksums.append(f"{hashlib.sha256(data).hexdigest()}  {name}\n")
                    add(archive, name, data)
                add(archive, "SHA256SUMS", "".join(checksums).encode())
    with args.out.open("rb") as output:
        checksum = hashlib.file_digest(output, "sha256").hexdigest()
    print(f"{len(files)} evidence files")
    print(f"{checksum}  {args.out.name}")


if __name__ == "__main__":
    main()
