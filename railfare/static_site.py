"""公開版(サーバーなしで動くページ)の一式を作る。

使い方: python3 -m railfare.static_site [出力先]   出力先を省くと _site
"""

import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

from .web import PAGE, answer

ROOT = Path(__file__).parents[1]
SOURCE = ROOT / "site"
MARK = "<script>\nconst $ ="  # 画面のプログラムの始まり。この前に engine.js を読み込ませる
READY_MADE = {"stations.json": "/api/stations", "map.json": "/api/map"}


def pack(target: Path) -> None:
    """計算のプログラムとデータを1つにまとめる。中身が同じなら、いつ作っても同じファイルになる。"""
    files = sorted([*ROOT.glob("railfare/*.py"), *ROOT.glob("data/*.csv"), ROOT / "LICENSE"])
    with zipfile.ZipFile(target, "w") as archive:
        for path in files:
            info = zipfile.ZipInfo(path.relative_to(ROOT).as_posix())
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes())


def build(target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    pack(target / "railfare.zip")
    for name, address in READY_MADE.items():
        text = json.dumps(answer(address)[1], ensure_ascii=False, separators=(",", ":"))
        (target / name).write_text(text, encoding="utf-8")
    for name in ("engine.js", "worker.js"):
        shutil.copyfile(SOURCE / name, target / name)
    # 直した後に、ブラウザに残った古いファイルと新しいファイルが混ざらないように、中身から作った版を付ける。
    contents = b"".join(p.read_bytes() for p in sorted(target.iterdir()) if p.name != "index.html")
    version = hashlib.sha256(contents).hexdigest()[:12]
    page = PAGE.read_text(encoding="utf-8")
    if page.count(MARK) != 1:
        raise ValueError("page.html の、engine.js を入れる場所が見つかりません")
    page = page.replace(MARK, f'<script src="engine.js?{version}"></script>\n{MARK}')
    (target / "index.html").write_text(page, encoding="utf-8")


def main() -> int:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "_site"
    build(target)
    print(f"{target} に作りました")
    return 0


if __name__ == "__main__":
    sys.exit(main())
