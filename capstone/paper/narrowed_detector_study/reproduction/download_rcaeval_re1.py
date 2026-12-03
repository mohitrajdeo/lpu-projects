"""Download the three public, metric-only RCAEval RE1 archives from Zenodo."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
DEST = HERE / "datasets" / "rcaeval_re1"
RECORD = "https://zenodo.org/records/14590730"
FILES = {
    "RE1-OB.zip": (30_966_778, "47cce26ed24140e8974e68f9db2a5e9c"),
    "RE1-SS.zip": (79_089_075, "d2b15cbd3bb3cf6ec5f3cc65f7fac225"),
    "RE1-TT.zip": (279_663_965, "48a26925ce47fd4bcfbedbae4f31475b"),
}


def download_checked(name: str, size: int, checksum: str, dest: Path) -> None:
    url = f"{RECORD}/files/{name}?download=1"
    request = Request(url, headers={"User-Agent": "KubeRevive-research-reproduction"})
    temporary = dest.with_suffix(dest.suffix + ".part")
    digest = hashlib.md5()
    written = 0
    with urlopen(request, timeout=180) as response, temporary.open("wb") as output:
        while block := response.read(1024 * 1024):
            output.write(block)
            digest.update(block)
            written += len(block)
    if written != size or digest.hexdigest() != checksum:
        temporary.unlink(missing_ok=True)
        raise ValueError(f"Integrity check failed for {name}: size={written}, md5={digest.hexdigest()}")
    os.replace(temporary, dest)


def safe_extract(archive_path: Path, destination: Path) -> None:
    root = destination.resolve()
    with ZipFile(archive_path) as archive:
        for member in archive.infolist():
            output = (destination / member.filename).resolve()
            if root not in output.parents and output != root:
                raise ValueError(f"Archive path escapes destination: {member.filename}")
        archive.extractall(destination)


def main() -> None:
    if DEST.exists() and any(DEST.iterdir()):
        raise FileExistsError(f"Refusing to overwrite existing dataset directory: {DEST}")
    archive_dir = DEST / "archives"
    extract_dir = DEST / "extracted"
    archive_dir.mkdir(parents=True, exist_ok=True)
    extract_dir.mkdir(parents=True, exist_ok=True)
    for name, (size, checksum) in FILES.items():
        path = archive_dir / name
        download_checked(name, size, checksum, path)
        suite = extract_dir / name.removesuffix(".zip")
        suite.mkdir(parents=True, exist_ok=True)
        safe_extract(path, suite)
        print(f"Verified and extracted {name} ({size:,} bytes)")
    manifest = {
        "record": RECORD,
        "doi": "10.5281/zenodo.14590730",
        "suite": "RE1 metric-only; Online Boutique, Sock Shop, Train Ticket",
        "license": "CC BY 4.0",
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
        "archives": {
            name: {"bytes": size, "md5": checksum}
            for name, (size, checksum) in FILES.items()
        },
    }
    (DEST / "SOURCE_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Wrote manifest: {DEST / 'SOURCE_MANIFEST.json'}")


if __name__ == "__main__":
    main()
