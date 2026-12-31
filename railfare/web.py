"""ブラウザで使う画面。このパソコンの中(127.0.0.1)だけで動かす。

使い方: python3 -m railfare.web [ポート番号]   止めるときは Ctrl+C
"""

import json
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import groupby
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, urlsplit

from . import metro
from .companies import fares_with_walks, place_note
from .fare import Fare
from .faremap import cheapest_from
from .ic import IcFare, ic_fare
from .railmap import company_lines, place, railmap, walks
from .transfer import COMPANIES, LABELS, NAMES, PLACES
from .waypoints import prepare, waypoint_fares

PAGE = Path(__file__).with_name("page.html")
DEFAULT_PORT = 8460


def stations() -> list[dict]:
    found: dict[str, dict] = {}
    for module in COMPANIES:
        company = "東京メトロ" if module is metro else LABELS[module]
        for line in company_lines(module):
            for name, kana in line.kana.items():
                station = found.setdefault(name, {"name": name, "kana": kana, "companies": []})
                if company not in station["companies"]:
                    station["companies"].append(company)
    return sorted(found.values(), key=lambda station: station["kana"])


COMPANY = {id(line): company for company in COMPANIES for line in company_lines(company)}


def legs(fare: Fare) -> list[dict]:
    """1つの会社に続けて乗る区間。stop は、最後の駅で改札を出て降りるか。"""
    names = [NAMES[COMPANY[id(section.line)]] for section in fare.route]
    counts = getattr(fare, "counts", ()) or [len(list(group)) for _, group in groupby(names)]
    stops = getattr(fare, "stops", ())
    found, first = [], 0
    for i, count in enumerate(counts):
        part = fare.route[first : first + count]
        found.append(
            {
                "company": names[first],
                "origin": part[0].origin,
                "destination": part[-1].destination,
                "stop": i in stops,
                "sections": count,
            }
        )
        first += count
    return found


def walks_of(fare: Fare) -> list[dict]:
    """歩く所。section と leg は、その前に乗り終わった区間の数(leg は、会社が続く間を1つと数える)。

    1つの会社の中で歩いて乗り換える所では、leg は None。places は路線図の上の呼び名。
    """
    parts, route = legs(fare), fare.route
    start, goal = getattr(fare, "ends", ("", ""))
    visited = iter(getattr(fare, "places", ()))
    found = []

    def add(leg: int | None, section: int, *stations: str) -> None:
        names = [name for name, _ in groupby(name for name in stations if name)]
        if len(names) > 1:
            found.append({"leg": leg, "section": section, "names": names, "places": labels(names)})

    add(0, 0, start, route[0].origin)
    done = 0
    for i, part in enumerate(parts, 1):
        for k in range(done + 1, done + part["sections"]):
            add(None, k, route[k - 1].destination, route[k].origin)
        done += part["sections"]
        if done < len(route):
            stop = next(visited, "") if part["stop"] else ""
            add(i, done, route[done - 1].destination, stop, route[done].origin)
    add(len(parts), len(route), route[-1].destination, goal)
    return found


def labels(names: list[str]) -> list[str]:
    """歩く駅の、路線図の上の呼び名。同じ名前の駅が2つあるときは、隣の駅と歩いてつながっている方。"""
    choices = [[label for label in (name, *PLACES) if PLACES.get(label, (label,))[0] == name] for name in names]
    drawn = railmap()["stations"]
    joined = {frozenset(pair) for pair in walks()}
    found = []
    for i, options in enumerate(choices):
        others = choices[i - 1] if i else choices[1]
        options = [label for label in options if label in drawn]
        found.append(next((a for a in options for b in others if frozenset((a, b)) in joined), options[0]))
    return found


def as_dict(fare: Fare) -> dict:
    return {
        "legs": legs(fare),
        "walks": walks_of(fare),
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
                "km": ("約 " if getattr(COMPANY[id(s.line)], "measured", False) else "") + str(s.distance),
                "stops": [place(name, COMPANY[id(s.line)]) for name in s.path],
            }
            for s in fare.route
        ],
        "steps": steps_of(fare),
        "ic": ic_dict(fare),
    }


def steps_of(fare: Fare | IcFare) -> list[dict]:
    return [{"article": step.article, "text": step.text} for step in fare.steps]


def ic_dict(fare: Fare) -> dict | None:
    """同じ経路に IC カードで乗るときの運賃。まだ計算できない会社なら None。"""
    ic = ic_fare(fare)
    return ic and {"adult": ic.yen, "child": ic.child_yen, "rulebook": ic.rulebook, "steps": steps_of(ic)}


def fares_through(origin: str, middle: list[tuple[str, bool]], destination: str) -> list[Fare]:
    """middle の駅(駅名と、そこで降りるか)を順に通る運賃。指定がなければ、すべての会社の運賃を調べる。"""
    if middle or {origin, destination} & set(PLACES):
        names = [origin, *(name for name, _ in middle), destination]
        return waypoint_fares(names, [i for i, (_, stop) in enumerate(middle, 1) if stop])
    return fares_with_walks(origin, destination)


def answer(address: str) -> tuple[int, object]:
    """画面からの問い合わせ(/api/ で始まるアドレス)への、状態コードと答え。"""
    url = urlsplit(address)
    query = parse_qs(url.query)
    try:
        if url.path == "/api/stations":
            return 200, stations()
        if url.path == "/api/map":
            return 200, railmap()
        if url.path == "/api/faremap":
            return 200, {"fares": dict(cheapest_from(query.get("from", [""])[0]))}
        if url.path == "/api/fares":
            pair = query.get("from", [""])[0], query.get("to", [""])[0]
            # via は改札を出ずに通る駅、stop は途中で降りる駅。並んでいる順に通る。
            middle = [(name, key == "stop") for key, name in parse_qsl(url.query) if key in ("via", "stop")]
            fares = fares_through(pair[0], middle, pair[1])
            return 200, {"note": place_note(*pair), "fares": [as_dict(fare) for fare in fares]}
    except ValueError as error:
        return 400, {"error": str(error)}
    return 404, {"error": "ページがありません"}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if urlsplit(self.path).path == "/":
            self.reply(200, "text/html", PAGE.read_bytes())
        else:
            status, value = answer(self.path)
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


def warm_up_steps() -> Iterator[None]:
    """初めの1回が遅くならないように、何度も使う駅の間の運賃を、少しずつ先に計算しておく。"""
    prepare()
    yield
    for _ in cheapest_from("東京"):
        yield


def warm_up() -> None:
    for _ in warm_up_steps():
        pass


def main() -> int:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PORT
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError as error:
        print(f"ポート {port} で始められません: {error}", file=sys.stderr)
        return 1
    threading.Thread(target=warm_up, daemon=True).start()
    print(f"http://127.0.0.1:{port}/ で動いています(止めるときは Ctrl+C)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
