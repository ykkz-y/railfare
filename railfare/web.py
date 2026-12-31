"""ブラウザで使う画面。このパソコンの中(127.0.0.1)だけで動かす。

使い方: python3 -m railfare.web [ポート番号]   止めるときは Ctrl+C
"""

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, urlsplit

from . import lines, metro, routes
from .companies import company_fares, place_note
from .fare import Fare
from .railmap import place, railmap
from .transfer import COMPANIES, LABELS, Jr
from .waypoints import PLACES, prepare, waypoint_fares

PAGE = Path(__file__).with_name("page.html")
DEFAULT_PORT = 8460


def stations() -> list[dict]:
    found: dict[str, dict] = {}
    for module in COMPANIES:
        company = "東京メトロ" if module is metro else LABELS[module]
        company_lines = lines.LINES if module is Jr else module.LINES
        for line in company_lines:
            for name, kana in line.kana.items():
                station = found.setdefault(name, {"name": name, "kana": kana, "companies": []})
                if company not in station["companies"]:
                    station["companies"].append(company)
    return sorted(found.values(), key=lambda station: station["kana"])


def as_dict(fare: Fare) -> dict:
    return {
        "company": fare.company,
        "rulebook": fare.rulebook,
        "child_rule": fare.child_rule,
        "student_note": fare.student_note,
        "route_note": fare.route_note,
        "adult": fare.yen,
        "child": fare.child_yen,
        "student": fare.student_yen,
        "via": fare.via,
        "km": str(fare.operating_km),
        "sections": [
            {
                "line": s.line.name,
                "origin": s.origin,
                "destination": s.destination,
                "km": str(s.distance),
                "stops": [place(name, Jr if s.line in routes.LINES else None) for name in s.path],
            }
            for s in fare.route
        ],
        "steps": [{"article": step.article, "text": step.text} for step in fare.steps],
    }


def fares_through(origin: str, middle: list[tuple[str, bool]], destination: str) -> list[Fare]:
    """middle の駅(駅名と、そこで降りるか)を順に通る運賃。指定がなければ、すべての会社の運賃を調べる。"""
    if middle or {origin, destination} & set(PLACES):
        names = [origin, *(name for name, _ in middle), destination]
        return waypoint_fares(names, [i for i, (_, stop) in enumerate(middle, 1) if stop])
    return company_fares(origin, destination)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if url.path == "/":
            self.reply(200, "text/html", PAGE.read_bytes())
        elif url.path == "/api/stations":
            self.reply_json(200, stations())
        elif url.path == "/api/map":
            self.reply_json(200, railmap())
        elif url.path == "/api/fares":
            query = parse_qs(url.query)
            try:
                pair = query.get("from", [""])[0], query.get("to", [""])[0]
                fares = fares_through(
                    pair[0],
                    # via は改札を出ずに通る駅、stop は途中で降りる駅。並んでいる順に通る。
                    [(name, key == "stop") for key, name in parse_qsl(url.query) if key in ("via", "stop")],
                    pair[1],
                )
            except ValueError as error:
                self.reply_json(400, {"error": str(error)})
            else:
                self.reply_json(
                    200, {"note": place_note(*pair), "fares": [as_dict(fare) for fare in fares]}
                )
        else:
            self.reply_json(404, {"error": "ページがありません"})

    def reply_json(self, status: int, value) -> None:
        self.reply(status, "application/json", json.dumps(value, ensure_ascii=False).encode())

    def reply(self, status: int, kind: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        pass


def main() -> int:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PORT
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError as error:
        print(f"ポート {port} で始められません: {error}", file=sys.stderr)
        return 1
    # 初めの1回が遅くならないように、乗り継ぐ駅の間の運賃を先に計算しておく。
    threading.Thread(target=prepare, daemon=True).start()
    print(f"http://127.0.0.1:{port}/ で動いています(止めるときは Ctrl+C)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
