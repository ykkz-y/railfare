"""ブラウザで使う画面。このパソコンの中(127.0.0.1)だけで動かす。

使い方: python3 -m railfare.web [ポート番号]   止めるときは Ctrl+C
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import keikyu, lines, metro, toei, tokyu
from .companies import company_fares, place_note
from .fare import Fare

PAGE = Path(__file__).with_name("page.html")
DEFAULT_PORT = 8460


def stations() -> list[dict]:
    found: dict[str, dict] = {}
    for company, company_lines in (
        ("JR", lines.LINES),
        ("東京メトロ", metro.LINES),
        ("都営", toei.LINES),
        ("東急", tokyu.LINES),
        ("京急", keikyu.LINES),
    ):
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
            }
            for s in fare.route
        ],
        "steps": [{"article": step.article, "text": step.text} for step in fare.steps],
    }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if url.path == "/":
            self.reply(200, "text/html", PAGE.read_bytes())
        elif url.path == "/api/stations":
            self.reply_json(200, stations())
        elif url.path == "/api/fares":
            query = parse_qs(url.query)
            try:
                pair = query.get("from", [""])[0], query.get("to", [""])[0]
                fares = company_fares(*pair)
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
    print(f"http://127.0.0.1:{port}/ で動いています(止めるときは Ctrl+C)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
