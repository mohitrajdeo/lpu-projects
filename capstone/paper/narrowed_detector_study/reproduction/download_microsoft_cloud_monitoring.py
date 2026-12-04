"""Fetch Microsoft Cloud Monitoring Dataset files from its official GitHub archive."""

from __future__ import annotations

import hashlib
import json
from io import BytesIO
from pathlib import Path
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
DEST = HERE / "datasets" / "microsoft_cloud_monitoring"
SOURCE_REVISION = "6a07a53c2fac495fb6831811df4c980d6c04bd10"
URL = f"https://codeload.github.com/microsoft/cloud-monitoring-dataset/zip/{SOURCE_REVISION}"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    if DEST.exists() and any(DEST.iterdir()):
        raise FileExistsError(f"Refusing to overwrite existing dataset directory: {DEST}")
    request = Request(URL, headers={"User-Agent": "KubeRevive-research-reproduction"})
    with urlopen(request, timeout=120) as response:
        archive = ZipFile(BytesIO(response.read()))
    root = DEST.resolve()
    DEST.mkdir(parents=True, exist_ok=True)
    copied = 0
    for member in archive.infolist():
        parts = Path(member.filename).parts
        if len(parts) < 2 or parts[0] != "cloud-monitoring-dataset-master":
            continue
        rel = Path(*parts[1:])
        if not (rel.parts[0] == "data" or rel.name in {"LICENSE", "README.md"}):
            continue
        output = (DEST / rel).resolve()
        if root not in output.parents and output != root:
            raise ValueError(f"Archive path escapes destination: {member.filename}")
        if member.is_dir():
            output.mkdir(parents=True, exist_ok=True)
            continue
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(archive.read(member))
        copied += 1
    data_files = sorted(path for path in (DEST / "data").rglob("*") if path.is_file())
    manifest = {
        "source_repository": "https://github.com/microsoft/cloud-monitoring-dataset",
        "source_revision": SOURCE_REVISION,
        "source_archive": URL,
        "license": "MIT",
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
        "copied_file_count": copied,
        "data_file_count": len(data_files),
        "data_sha256_by_path": {
            path.relative_to(DEST).as_posix(): sha256(path) for path in data_files
        },
        "readme_sha256": sha256(DEST / "README.md"),
        "license_sha256": sha256(DEST / "LICENSE"),
    }
    (DEST / "SOURCE_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Copied {copied} files to {DEST}; manifest: {DEST / 'SOURCE_MANIFEST.json'}")


if __name__ == "__main__":
    main()
