"""東京地下鉄(東京メトロ)線の普通旅客運賃を計算する。

条文は「東京メトロ 旅客営業規程」のもので、JRの旅客営業規則とは番号も中身も違う。
駅間の距離は data/tokyo-metro-distances.csv から読み込む。
"""

import csv
import heapq
from dataclasses import dataclass
from decimal import Decimal
from functools import cache
from pathlib import Path

from .fare import Fare, Step, round_up_km, station_name
from .lines import Line, Section
from .routes import Route

DISTANCES_CSV = Path(__file__).parent.parent / "data" / "tokyo-metro-distances.csv"

# 第13条第1項ただし書: 営業キロ程のかわりに使う運賃計算キロ程。どの線に乗っても同じ。
CALCULATED_KM = {
    frozenset(("綾瀬", "北千住")): Decimal("2.5"),
    frozenset(("日比谷", "霞ケ関")): Decimal("1.2"),
    frozenset(("霞ケ関", "国会議事堂前")): Decimal("0.7"),
    frozenset(("青山一丁目", "永田町")): Decimal("1.3"),
    frozenset(("小竹向原", "千川")): Decimal("1.0"),
    frozenset(("要町", "池袋")): Decimal("1.2"),
    frozenset(("溜池山王", "虎ノ門")): Decimal("0.6"),
    frozenset(("赤坂見附", "溜池山王")): Decimal("0.9"),
    frozenset(("溜池山王", "永田町")): Decimal("0.9"),
    frozenset(("永田町", "四ツ谷")): Decimal("1.3"),
    frozenset(("渋谷", "表参道")): Decimal("1.3"),
}

# 第45条第2項: 名前が違っても乗り換えられる駅。間の距離は計算に入れない。
LINKED_STATIONS = (
    ("銀座", "銀座一丁目"),
    ("虎ノ門", "虎ノ門ヒルズ"),
    ("溜池山王", "国会議事堂前"),
    ("赤坂見附", "永田町"),
    ("淡路町", "新御茶ノ水"),
    ("人形町", "水天宮前"),
    ("築地", "新富町"),
    ("日比谷", "有楽町"),
    ("上野広小路", "仲御徒町"),
)

# 第51条第1項: (何キロメートルまで, 運賃。鉄道駅バリアフリー料金 10 円を含む)
FARES = ((6, 180), (11, 210), (19, 260), (27, 300), (40, 330))

# 第52条第1項: 綾瀬・北千住間の特定運賃。旅客営業規程(2025年4月18日改正)では 150 円だが、
# 新しい「営業のご案内」(2026年3月14日版)の 160 円を使う。
AYASE = frozenset(("綾瀬", "北千住"))
AYASE_FARE = 160

# 第53条第1項: 都営三田線と線路を共用する区間の運賃(鉄道駅バリアフリー料金を含む)。
SHARED_STATIONS = {"目黒", "白金台", "白金高輪"}
SHARED_FARE = 180


@dataclass(frozen=True)
class MetroFare(Fare):
    company = "東京メトロ"
    rulebook = "東京メトロ 旅客営業規程"
    child_rule = "第47条: 大人の半額、10円未満切り上げ"

    @property
    def child_yen(self) -> int:
        """第47条: 小児の運賃。大人の運賃を折半し、10円未満を切り上げる(JRは切り捨て)。"""
        return -(-self.yen // 20) * 10

    @property
    def student_yen(self) -> None:
        """片道の普通乗車券に、学生割引はない。"""
        return None


def load_lines() -> tuple[Line, ...]:
    rows: dict[str, list[dict[str, str]]] = {}
    with DISTANCES_CSV.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            rows.setdefault(row["line"], []).append(row)
    lines = []
    for name, stops in rows.items():
        distances = {row["station"]: Decimal(row["km"]) for row in stops}
        calculated = {stops[0]["station"]: Decimal(0)}
        for (a, start), (b, end) in zip(list(distances.items()), list(distances.items())[1:]):
            calculated[b] = calculated[a] + CALCULATED_KM.get(frozenset((a, b)), end - start)
        kana = {row["station"]: row["kana"] for row in stops}
        lines.append(Line(name, distances, converted=calculated, kana=kana))
    return tuple(lines)


LINES = load_lines()
LINE = {line.name: line for line in LINES}
STATIONS = {station for line in LINES for station in line.stations}


@cache
def neighbors(station: str) -> tuple[Section, ...]:
    """隣の駅までの区間。"""
    found = []
    for line in LINES:
        names = list(line.stations)
        if station in names:
            i = names.index(station)
            found += [Section(line, station, names[j]) for j in (i - 1, i + 1) if 0 <= j < len(names)]
    return tuple(found)


def linked(station: str) -> list[str]:
    return [b if station == a else a for a, b in LINKED_STATIONS if station in (a, b)]


def shortest_route(origin: str, destination: str) -> Route:
    """第45条第1項: 最も短い経路。同じ距離なら乗り換えの少ない経路。"""
    start = (Decimal(0), 0, origin, "")
    queue: list[tuple] = [(*start, ())]
    done = set()
    while queue:
        km, rides, station, line, route = heapq.heappop(queue)
        if station == destination:
            return tuple(Section(LINE[name], a, b) for name, a, b in route)
        if (station, line) in done:
            continue
        done.add((station, line))
        for other in linked(station):
            heapq.heappush(queue, (km, rides, other, "", route))
        for section in neighbors(station):
            name, to = section.line.name, section.destination
            if name == line:
                ridden, more = (*route[:-1], (name, route[-1][1], to)), 0
            else:
                ridden, more = (*route, (name, station, to)), 1
            heapq.heappush(queue, (km + section.calculated, rides + more, to, name, ridden))
    raise ValueError(f"経路がありません: {origin}から{destination}")


def via(route: Route) -> str:
    """経路の呼び名。乗り換える駅で表す。"""
    if len(route) == 1:
        return f"{route[0].line.name}のみ"
    changes = [
        a.destination if a.destination == b.origin else f"{a.destination}({b.origin})"
        for a, b in zip(route, route[1:])
    ]
    return "・".join(changes) + "経由"


def station_fare(origin: str, destination: str) -> MetroFare:
    """2つの駅の間の大人普通旅客運賃(きっぷ、鉄道駅バリアフリー料金を含む)。"""
    origin, destination = station_name(origin), station_name(destination)
    for station in (origin, destination):
        if station not in STATIONS:
            raise ValueError(f"東京メトロの駅ではありません: {station}")
    if origin == destination:
        raise ValueError(f"発駅と着駅が同じです: {origin}")
    if destination in linked(origin):
        raise ValueError(
            f"{origin}と{destination}は歩いて乗り換える駅どうしなので、運賃の決まりがありません"
        )

    route = shortest_route(origin, destination)
    steps = []
    for section in route:
        text = f"{section.line.name} {section.origin} → {section.destination}"
        if section.calculated == section.distance:
            text += f" 営業キロ程 {section.distance} km"
        else:
            text += f" 営業キロ程 {section.distance} km、運賃計算キロ程 {section.calculated} km"
        steps.append(Step("第13条第1項", text))
    length = sum(section.calculated for section in route)
    steps.append(Step("第45条第1項", f"最も短い経路({via(route)}) {length} km"))

    pair = {origin, destination}
    if pair == AYASE:
        yen = AYASE_FARE
        steps.append(Step("第52条第1項", f"綾瀬・北千住間の特定運賃 {yen} 円"))
    elif pair <= SHARED_STATIONS:
        yen = SHARED_FARE
        steps.append(Step("第53条第1項", f"都営三田線との共用区間の運賃 {yen} 円(バリアフリー料金を含む)"))
    else:
        km = round_up_km(length)
        steps.append(Step("第8条", f"{length} km → {km} km"))
        yen = next(yen for longest, yen in FARES if km <= longest)
        steps.append(Step("第51条第1項", f"{km} km の運賃 {yen - 10} 円 + バリアフリー料金 10 円 = {yen} 円"))
    operating = sum(section.distance for section in route)
    return MetroFare(yen, tuple(steps), via(route), operating, route)
