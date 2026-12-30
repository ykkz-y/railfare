"""京成電鉄の普通旅客運賃を計算する。

条文は京成電鉄「旅客営業規則」のもの。
駅間の距離は data/keisei-distances.csv から読み込む。
成田空港線(成田スカイアクセス線)と北総線は扱わない。空港の駅へは、京成本線を通る。
"""

from dataclasses import dataclass
from decimal import Decimal
from functools import cache
from pathlib import Path

from .fare import Fare, Step
from .routes import Route
from .subway import Network, distance_steps, half_rounded_up, table_fare, via

NETWORK = Network(
    "京成電鉄",
    Path(__file__).parent.parent / "data" / "keisei-distances.csv",
    linked=(),
)
LINES = NETWORK.lines
STATIONS = NETWORK.stations
linked = NETWORK.linked

# 第77条第1項: 本線・東成田線・押上線・金町線・千葉線。(何キロメートルまで, 運賃)
FARES = (
    (3, 140),
    (5, 160),
    (10, 190),
    (15, 270),
    (20, 330),
    (25, 380),
    (30, 440),
    (35, 500),
    (40, 550),
    (45, 610),
    (50, 680),
    (55, 740),
    (60, 790),
    (65, 850),
    (70, 910),
)
# 第77条第5項: 千原線。5〜8kmと9〜11kmは、1kmごとに20円増える。
CHIHARA_FARES = ((3, 190), (5, 260), (6, 280), (7, 300), (8, 320), (9, 330), (10, 350), (11, 370))
# 第77条第6項: 松戸線。
MATSUDO_FARES = ((5, 170), (9, 190), (13, 210), (17, 230), (22, 260), (27, 280))

NARITA, HIGASHI_NARITA = "京成成田", "東成田"
TERMINAL_2, AIRPORT = "空港第2ビル", "成田空港"
TSUDANUMA, CHIBA, CHIBA_CHUO = "京成津田沼", "京成千葉", "千葉中央"

# 第77条第2項: 空港の駅と東成田駅の加算運賃。
AIRPORT_SURCHARGE, HIGASHI_NARITA_SURCHARGE = 140, 70
# 第77条第4項: 特定の区間の運賃。
SPECIFIC_FARES = {
    frozenset(pair): yen
    for *pair, yen in (
        (NARITA, AIRPORT, 270),
        (NARITA, TERMINAL_2, 270),
        (TERMINAL_2, AIRPORT, 150),
        ("京成幕張本郷", CHIBA, 240),
        ("京成幕張本郷", CHIBA_CHUO, 240),
        ("八広", "菅野", 190),
        ("八広", "谷津", 330),
        ("八広", "ユーカリが丘", 500),
    )
}
BARRIER_FREE = 10

# 東成田と空港の駅の間は、京成成田を通らない。駅別の運賃表(東成田)の営業キロ。
HIGASHI_NARITA_KM = {TERMINAL_2: Decimal("2.2"), AIRPORT: Decimal("3.2")}

CHIBA_LINE = {line.name: list(line.stations) for line in LINES}["千葉線"]
# 第77条の2: 千原線と続けて乗るときに割引のある駅(京成千葉は別の額)。
CHIHARA_THROUGH = {"谷津", *CHIBA_LINE[: CHIBA_LINE.index(CHIBA)]}

# 第32条の2・第93条の2: 本線・千葉線と松戸線を続けて乗るときの乗継割引。
MATSUDO_DISCOUNT_MAIN = {
    "船橋競馬場",
    "谷津",
    "京成大久保",
    "実籾",
    "京成幕張本郷",
    "京成幕張",
    "検見川",
}
MATSUDO_DISCOUNT_MATSUDO = {"新津田沼", "前原", "薬園台", "習志野"}


@dataclass(frozen=True)
class KeiseiFare(Fare):
    child: int = 0

    company = "京成電鉄"
    rulebook = "京成電鉄 旅客営業規則"
    child_rule = "第74条: 大人の半額、10円未満切り上げ。松戸線は分けて計算"
    student_note = "京成の片道きっぷの学割は、計算していません。"
    route_note = "京成本線を通る経路です。成田スカイアクセス線と北総線は扱っていません。"

    @property
    def child_yen(self) -> int:
        return self.child

    @property
    def student_yen(self) -> None:
        return None


def main_fare(a: str, b: str, length: Decimal) -> tuple[int, list[Step]]:
    """本線・東成田線・押上線・金町線・千葉線の運賃。バリアフリー料金を足す前。"""
    pair = {a, b}
    if yen := SPECIFIC_FARES.get(frozenset(pair)):
        return yen, [Step("第77条第4項", f"{a}・{b}間の特定の額 {yen} 円")]
    yen, steps = table_fare(FARES, length, "第77条第1項")
    if HIGASHI_NARITA in pair:
        extra = HIGASHI_NARITA_SURCHARGE
    elif pair & {TERMINAL_2, AIRPORT}:
        extra = AIRPORT_SURCHARGE
    else:
        return yen, steps
    text = f"加算運賃 {yen} 円 + {extra} 円 = {yen + extra} 円"
    return yen + extra, [*steps, Step("第77条第2項", text)]


def chihara_discount(a: str, b: str) -> int:
    """第77条の2: 千葉中央の手前の駅 a と、千原線の駅 b を続けて乗るときに引く額。"""
    if a == CHIBA:
        return 50 if b in ("千葉寺", "大森台") else 70
    return 40 if a in CHIHARA_THROUGH else 0


def through_fare(route: Route) -> tuple[int, Decimal, list[Step]]:
    """松戸線を除いた区間の運賃。(運賃, 営業キロ, 計算の段階)"""
    main = tuple(s for s in route if s.line.name != "千原線")
    chihara = tuple(s for s in route if s.line.name == "千原線")
    total, length, steps, near = 0, Decimal(0), [], ""
    if main:
        a, b = main[0].origin, main[-1].destination
        length, steps = distance_steps(main, "第14条", "第68条")
        airport = next((HIGASHI_NARITA_KM[x] for x in (a, b) if x in HIGASHI_NARITA_KM), None)
        if HIGASHI_NARITA in (a, b) and airport:
            length = airport
            steps = [Step("第14条", f"{a}・{b}間は、駅別の運賃表にある営業キロ {length} km で計算する")]
        total, more = main_fare(a, b, length)
        steps += more
        near = b if a == CHIBA_CHUO else a
    if chihara:
        a, b = chihara[0].origin, chihara[-1].destination
        km, more = distance_steps(chihara, "第14条", "第68条")
        yen, fare_steps = table_fare(CHIHARA_FARES, km, "第77条第5項", "千原線 ")
        steps += [*more, *fare_steps]
        if main:
            steps.append(Step("第68条第3項", f"千葉中央で分けて足す {total} 円 + {yen} 円 = {total + yen} 円"))
        total, length = total + yen, length + km
        if less := chihara_discount(near, b if a == CHIBA_CHUO else a):
            text = f"千原線と続けて乗るときの割引 {total} 円 − {less} 円 = {total - less} 円"
            steps.append(Step("第77条の2", text))
            total -= less
    text = f"鉄道駅バリアフリー料金 {total} 円 + {BARRIER_FREE} 円 = {total + BARRIER_FREE} 円"
    return total + BARRIER_FREE, length, [*steps, Step("第66条・第140条", text)]


@cache
def station_fare(origin: str, destination: str) -> KeiseiFare:
    """2つの駅の間の大人片道普通旅客運賃(きっぷ)。"""
    origin, destination = NETWORK.check(origin, destination)
    route = NETWORK.shortest_route(origin, destination)
    matsudo = tuple(s for s in route if s.line.name == "松戸線")
    others = tuple(s for s in route if s.line.name != "松戸線")
    yen, child, length, steps = 0, 0, Decimal(0), []
    if others:
        yen, length, steps = through_fare(others)
        child = half_rounded_up(yen)
    if matsudo:
        km, more = distance_steps(matsudo, "第14条", "第68条")
        part, fare_steps = table_fare(MATSUDO_FARES, km, "第77条第6項", "松戸線 ")
        steps += [*more, *fare_steps]
        if others:
            text = f"京成津田沼で分けて足す {yen} 円 + {part} 円 = {yen + part} 円"
            steps.append(Step("第68条第5項", text))
        yen, child, length = yen + part, child + half_rounded_up(part), length + km
        ends = {origin, destination}
        if ends & MATSUDO_DISCOUNT_MAIN and ends & MATSUDO_DISCOUNT_MATSUDO:
            yen, child = yen - 20, child - 10
            text = f"乗継割引 大人 20 円引き = {yen} 円、小児 10 円引き = {child} 円"
            steps.append(Step("第93条の2", text))
    return KeiseiFare(yen, tuple(steps), via(route), length, route, child=child)
