"""Reassemble verified archives and restore omitted files. Run python3 restore.py [08 ...]."""
from hashlib import sha256
from pathlib import Path
from io import BytesIO
from sys import argv
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
def restore(version: str, digest: str) -> None:
    name = f"Neural-Investing-{version}.zip"
    parts = sorted((ROOT / "archives").glob(name + ".*"))
    archive = b"".join(p.read_bytes() for p in parts or [ROOT / "archives" / name])
    if sha256(archive).hexdigest() != digest:
        raise ValueError(f"{name} checksum mismatch")
    dest = ROOT / f"gauntlet-{version}"
    if version == "10":
        dest = dest / "valuation"
    with ZipFile(BytesIO(archive)) as bundle:
        for record in bundle.infolist():
            path = dest / record.filename
            if dest not in path.resolve().parents:
                raise ValueError(record.filename)
            data = bundle.read(record)
            if path.exists():
                if path.read_bytes() != data:
                    raise FileExistsError(f"Local changes in {path}")
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
            if path.suffix == ".sh":
                path.chmod(0o755)
        print(f"{name} verified and restored {len(bundle.infolist())} files")

if __name__ == "__main__":
    hashes = {name[-6:-4]: digest for digest,name in
              (s.split() for s in (ROOT / 'SHA256SUMS').read_text().splitlines())}
    for v in argv[1:] or hashes:
        restore(v.zfill(2), hashes[v.zfill(2)])
