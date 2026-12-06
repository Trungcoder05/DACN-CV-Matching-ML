"""Download pinned, pretrained Vietnamese/English OCR weights; no CV is uploaded."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
REVISION = "e12c65a915945e4c28e237a9b52bc4a8f39a0cec"
FILES = {
    "vie.traineddata": "b6b49293d95d0b6dbd8780174627e82c75be957b6f4ed9862155540d6b00bb45",
    "eng.traineddata": "8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba",
    "LICENSE": "a6cba85bc92e0cff7a450b1d873c0eaa2e9fc96bf472df0247a26bec77bf3ff9",
}


def setup():
    folder = ROOT / "models/ocr/tessdata"
    folder.mkdir(parents=True, exist_ok=True)
    records = []
    for name, digest in FILES.items():
        target = folder / name
        url = f"https://raw.githubusercontent.com/tesseract-ocr/tessdata_best/{REVISION}/{name}"
        if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            with urlopen(url, timeout=60) as response:
                raw = response.read(32 * 1024 * 1024 + 1)
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("OCR model checksum mismatch: " + name)
            staged = target.with_suffix(target.suffix + ".pending")
            staged.write_bytes(raw)
            staged.replace(target)
        records.append({"name": name, "bytes": target.stat().st_size, "sha256": digest, "url": url})
    manifest = {"source": "https://github.com/tesseract-ocr/tessdata_best", "revision": REVISION,
                "kind": "pretrained_LSTM_OCR", "languages": ["vie", "eng"], "files": records}
    (folder.parent / "provenance.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("OCR Vietnamese + English ready: " + str(folder))


if __name__ == "__main__":
    setup()
