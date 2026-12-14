"""Builds the public site into _site/.

Scans photos/<folder>/ where each folder is one series, named like
"2026-12-08 겨울바다" (date, a space or underscore, then the title).
Inside a folder:
  - any .jpg / .jpeg / .png / .webp / .heic photos (shown in file-name order)
  - optional cover.jpg (or any file whose name starts with "cover") as the cover
  - optional note.txt with a short description
Writes resized web copies and _site/data.json, which index.html reads.
"""
import hashlib
import json
import re
import shutil
from pathlib import Path

from PIL import Image, ImageOps

try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
except Exception:  # HEIC support is optional
    pass

ROOT = Path(__file__).parent
SRC = ROOT / "photos"
OUT = ROOT / "_site"
EXTS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
NAME = re.compile(r"^(\d{4})[-.](\d{1,2})[-.](\d{1,2})[\s_-]+(.+)$")
FULL, THUMB = 2000, 900


def natural(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def save(img, dest, size):
    im = img.copy()
    im.thumbnail((size, size), Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, "JPEG", quality=85, optimize=True, progressive=True)
    return im.size


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    for f in ["index.html", "site.json"]:
        if (ROOT / f).exists():
            shutil.copy(ROOT / f, OUT / f)
    (OUT / ".nojekyll").write_text("")
    # 사진과 별개인 독립 페이지 폴더 (예: japanese/) 그대로 복사
    for d in ["japanese"]:
        if (ROOT / d).is_dir():
            shutil.copytree(ROOT / d, OUT / d)

    series = []
    folders = sorted([p for p in SRC.iterdir() if p.is_dir()], key=lambda p: p.name) if SRC.exists() else []
    for folder in folders:
        m = NAME.match(folder.name.strip())
        if not m:
            print(f"skip (name must start with a date like 2026-12-08): {folder.name}")
            continue
        y, mo, d, title = m.groups()
        date = f"{y}-{int(mo):02d}-{int(d):02d}"
        sid = f"{date}-{hashlib.md5(folder.name.encode()).hexdigest()[:5]}"
        files = sorted([p for p in folder.iterdir() if p.suffix.lower() in EXTS], key=lambda p: natural(p.name))
        cover_file = next((p for p in files if p.stem.lower().startswith("cover")), None)
        shown = [p for p in files if p is not cover_file]
        photos, cover = [], None
        for i, p in enumerate(shown, 1):
            try:
                with Image.open(p) as im:
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    w, h = save(im, OUT / "img" / sid / f"{i:03d}.jpg", FULL)
                    if i == 1 and not cover_file:
                        cw, ch = save(im, OUT / "img" / sid / "cover.jpg", THUMB)
                        cover = {"src": f"img/{sid}/cover.jpg", "w": cw, "h": ch}
                photos.append({"src": f"img/{sid}/{i:03d}.jpg", "w": w, "h": h})
            except Exception as e:
                print(f"could not read {p}: {e}")
        if cover_file:
            try:
                with Image.open(cover_file) as im:
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    cw, ch = save(im, OUT / "img" / sid / "cover.jpg", THUMB)
                    cover = {"src": f"img/{sid}/cover.jpg", "w": cw, "h": ch}
            except Exception as e:
                print(f"could not read cover {cover_file}: {e}")
        note_file = folder / "note.txt"
        note = note_file.read_text(encoding="utf-8").strip() if note_file.exists() else ""
        series.append({"id": sid, "title": title.strip(), "date": date, "note": note, "cover": cover, "photos": photos})
        print(f"{date} {title}: {len(photos)} photos")

    series.sort(key=lambda s: (s["date"], s["id"]), reverse=True)
    (OUT / "data.json").write_text(json.dumps({"series": series}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"built {len(series)} series")


if __name__ == "__main__":
    main()
