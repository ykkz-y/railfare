"""2つの会社を1回乗り継ぐ場合の普通旅客運賃を計算する。

JR東日本、東京メトロ、都営地下鉄のうちの2社を扱う。2回乗り継ぐ場合は two_transfers.py。
"""

from dataclasses import dataclass, replace
from functools import cache

from . import fare, metro, routes, toei
from .fare import Fare, Step
from .subway import half_rounded_up

Connections = tuple[tuple[str, str], ...]


class Jr:
    """東京メトロ・都営地下鉄のモジュールと同じ形で、JR東日本を扱う。"""

    STATIONS = {station for line in routes.LINES for station in line.stations}
    station_fare = staticmethod(cache(fare.station_fare))

    @staticmethod
    def linked(station: str) -> list[str]:
        return []


LABELS = {Jr: "JR", metro: "メトロ", toei: "都営"}

# ---- 乗り継げる駅 ----

# 同じ名前の駅と、旅客連絡運輸規則別表で名前の違う接続駅とされている2組。
# 入谷は、同じ名前でも場所が違うので除く。
JR_METRO: Connections = (
    *((station, station) for station in sorted(Jr.STATIONS & metro.STATIONS - {"入谷"})),
    ("原宿", "明治神宮前"),
    ("御茶ノ水", "新御茶ノ水"),
)

# 東京都地下高速電車連絡運輸規程 第2条第2項第四。小川町は、同じ名前でも場所が違う。
JR_TOEI: Connections = (
    ("浅草橋", "浅草橋"),
    ("両国", "両国"),
    ("馬喰町", "馬喰横山"),
    ("馬喰町", "東日本橋"),
    ("田町", "三田"),
    ("新橋", "新橋"),
    ("有楽町", "日比谷"),
    ("浜松町", "大門"),
    ("五反田", "五反田"),
    ("目黒", "目黒"),
    ("本八幡", "本八幡"),
    ("市ケ谷", "市ケ谷"),
    ("飯田橋", "飯田橋"),
    ("水道橋", "水道橋"),
    ("巣鴨", "巣鴨"),
    ("新宿", "新宿"),
    ("新宿", "新宿西口"),
    ("代々木", "代々木"),
    ("東中野", "東中野"),
    ("秋葉原", "岩本町"),
    ("御徒町", "上野御徒町"),
    ("板橋", "新板橋"),
    ("高輪ゲートウェイ", "泉岳寺"),
    ("東京", "大手町"),
)

# 東京都地下高速電車連絡運輸規程 第2条第2項第二の一。
METRO_TOEI: Connections = (
    ("新橋", "新橋"),
    ("東銀座", "東銀座"),
    ("日本橋", "日本橋"),
    ("人形町", "人形町"),
    ("水天宮前", "人形町"),
    ("浅草", "浅草"),
    ("押上", "押上"),
    ("大手町", "大手町"),
    ("日比谷", "日比谷"),
    ("有楽町", "日比谷"),
    ("白金高輪", "白金高輪"),
    ("新宿三丁目", "新宿三丁目"),
    ("市ケ谷", "市ケ谷"),
    ("九段下", "九段下"),
    ("神保町", "神保町"),
    ("淡路町", "小川町"),
    ("新御茶ノ水", "小川町"),
    ("秋葉原", "岩本町"),
    ("住吉", "住吉"),
    ("新宿", "新宿西口"),
    ("飯田橋", "飯田橋"),
    ("後楽園", "春日"),
    ("本郷三丁目", "本郷三丁目"),
    ("上野広小路", "上野御徒町"),
    ("仲御徒町", "上野御徒町"),
    ("清澄白河", "清澄白河"),
    ("門前仲町", "門前仲町"),
    ("月島", "月島"),
    ("麻布十番", "麻布十番"),
    ("六本木", "六本木"),
    ("青山一丁目", "青山一丁目"),
    ("中野坂上", "中野坂上"),
    ("東新宿", "東新宿"),
)

# ---- 割引と特例 ----

# 営業のご案内 13: 乗継割引(東京メトロの駅, 接続駅, JRの駅, 大人の割引額)。小児はどれも 10 円。
DISCOUNTS = (
    ({"落合", "高田馬場"}, "中野", {"高円寺", "阿佐ケ谷", "荻窪", "西荻窪", "吉祥寺", "三鷹"}, 20),
    ({"行徳", "妙典", "原木中山"}, "西船橋", {"船橋", "東船橋", "津田沼"}, 20),
    ({"町屋", "西日暮里"}, "北千住", {"亀有", "金町"}, 20),
    ({"行徳", "妙典", "原木中山"}, "西船橋", {"下総中山", "船橋法典"}, 10),
    ({"北綾瀬"}, "綾瀬", {"亀有"}, 10),
)
CHILD_DISCOUNT = 10

# 営業のご案内 12-2: 綾瀬から西日暮里でJRに乗り継ぐときの、東京メトロの運賃。
AYASE_NISHI_NIPPORI_FARE = 180

# 東京都地下高速電車連絡運輸規程 第4条第2項第1号: 東京メトロと都営地下鉄の割引額。
SUBWAY_DISCOUNT = 70


@dataclass(frozen=True)
class TransferFare(Fare):
    child: int = 0
    special: bool = False  # 特定の区間だけの割引か特例がある

    student_note = "乗り継ぎの学割は計算していません。"

    @property
    def child_yen(self) -> int:
        return self.child

    @property
    def student_yen(self) -> None:
        """乗り継ぎの学生割引は扱わない。"""
        return None


@dataclass(frozen=True)
class JrMetroFare(TransferFare):
    company = "JR東日本と東京メトロ"
    rulebook = "両社の規則と旅客連絡運輸規則"
    child_rule = "旅客連絡運輸規則 第51条第1号: 会社ごとに大人の半額。JRは10円未満切り捨て、東京メトロは切り上げ"
    route_note = (
        "2つの会社の運賃を足した額です(旅客連絡運輸規則 第48条)。"
        "乗り継ぎは1回だけの経路から選んでいます。割引や特例は、2つの会社を通しで乗れる"
        "連絡きっぷを使うときの額です。連絡きっぷの売り場と区間は、駅で確認してください。"
    )


@dataclass(frozen=True)
class JrToeiFare(TransferFare):
    company = "JR東日本と都営地下鉄"
    rulebook = "両社の規則と旅客連絡運輸規則"
    child_rule = "旅客連絡運輸規則 第51条第1号: 会社ごとに大人の半額。JRは10円未満切り捨て、都営地下鉄は切り上げ"
    route_note = (
        "2つの会社の運賃を足した額です(旅客連絡運輸規則 第48条)。割引はありません。"
        "乗り継ぎは1回だけの経路から選んでいます。"
    )


@dataclass(frozen=True)
class MetroToeiFare(TransferFare):
    company = "東京メトロと都営地下鉄"
    rulebook = "両社の規程と東京都地下高速電車連絡運輸規程"
    child_rule = "連絡運輸規程 第4条第2項: 70円引きにした大人の額の半額、10円未満切り上げ"
    route_note = (
        "2つの会社の運賃を足して、70円を引いた額です。どの駅で乗り継いでも、"
        "いちばん安い経路の額になります(連絡運輸規程 第4条第2項)。"
        "70円引きは、2つの会社を通しで乗れる連絡きっぷを使うときの額です。"
    )


# ---- 計算 ----


def rides(company, end: str, stop: str) -> bool:
    """end と stop の間で、その会社の列車に乗るか。"""
    return end != stop and end not in company.linked(stop)


def can_connect(first, second, a: str, a_stop: str, b_stop: str, b: str) -> bool:
    if not (rides(first, a, a_stop) and rides(second, b, b_stop)):
        return False
    if (first, second) == (Jr, metro):
        # 営業のご案内 12-1: JR常磐線とまたがるとき、綾瀬・北千住間はJR線として計算する。
        # 両社で同じ線路なので、東京メトロの側に綾瀬・北千住間を入れない。
        if a_stop == "綾瀬":
            return b == "北綾瀬" and a != "北千住"
        if a_stop == "北千住":
            return b not in ("綾瀬", "北綾瀬") and a != "綾瀬"
    if (first, second) == (metro, toei) and a_stop == "白金高輪":
        # 営業のご案内 12-3: 目黒・白金高輪間は、その先に乗る会社の区間として計算する。
        return not {a, b} & metro.SHARED_STATIONS
    return True


def stop_name(leaving: str, boarding: str) -> str:
    return leaving if leaving == boarding else f"{leaving}({boarding})"


def add_up(first, second, a_fare: Fare, b_fare: Fare, forward: bool) -> tuple[int, list[Step]]:
    """両社の運賃の合計と、そこまでの計算。乗る順に並べる。"""
    parts = [(LABELS[first], a_fare), (LABELS[second], b_fare)]
    if not forward:
        parts.reverse()
    steps = [
        Step(f"{label} {step.article}", step.text) for label, part in parts for step in part.steps
    ]
    yen = a_fare.yen + b_fare.yen
    article = (
        "連絡運輸規程 第4条第2項" if (first, second) == (metro, toei) else "旅客連絡運輸規則 第48条"
    )
    amounts = " + ".join(f"{label} {part.yen} 円" for label, part in parts)
    return yen, [*steps, Step(article, f"両社の運賃を足す {amounts} = {yen} 円")]


def transfer_fare(kind, first, second, a: str, a_stop: str, b_stop: str, b: str, forward: bool):
    """a(first の駅)と b(second の駅)の間の運賃。forward は a から b へ乗るとき True。"""
    if forward:
        a_fare, b_fare = first.station_fare(a, a_stop), second.station_fare(b_stop, b)
    else:
        a_fare, b_fare = first.station_fare(a_stop, a), second.station_fare(b, b_stop)

    special = kind is JrMetroFare and b == "綾瀬" and b_stop == "西日暮里"
    if special:
        step = Step(
            "営業のご案内 12",
            f"綾瀬〜西日暮里でJRと乗り継ぐときの特例 {AYASE_NISHI_NIPPORI_FARE} 円(連絡きっぷの場合)",
        )
        b_fare = replace(b_fare, yen=AYASE_NISHI_NIPPORI_FARE, steps=(*b_fare.steps, step))

    yen, steps = add_up(first, second, a_fare, b_fare, forward)
    if kind is MetroToeiFare:
        yen -= SUBWAY_DISCOUNT
        child = half_rounded_up(yen)
        steps.append(Step("連絡運輸規程 第4条第2項", f"乗り継ぎの割引 {SUBWAY_DISCOUNT} 円引き = {yen} 円"))
    else:
        child = a_fare.child_yen + b_fare.child_yen
    if kind is JrMetroFare:
        for metro_ends, stop, jr_ends, discount in DISCOUNTS:
            if b in metro_ends and b_stop == stop and a in jr_ends:
                special = True
                yen, child = yen - discount, child - CHILD_DISCOUNT
                steps.append(
                    Step(
                        "営業のご案内 13",
                        f"乗継割引 大人 {discount} 円引き = {yen} 円、"
                        f"小児 {CHILD_DISCOUNT} 円引き = {child} 円",
                    )
                )

    name = stop_name(a_stop, b_stop) if forward else stop_name(b_stop, a_stop)
    return kind(
        yen,
        tuple(steps),
        f"{name}で乗り継ぎ",
        a_fare.operating_km + b_fare.operating_km,
        a_fare.route + b_fare.route if forward else b_fare.route + a_fare.route,
        child=child,
        special=special,
    )


KINDS = (
    (JrMetroFare, Jr, metro, JR_METRO),
    (JrToeiFare, Jr, toei, JR_TOEI),
    (MetroToeiFare, metro, toei, METRO_TOEI),
)


def station_fares(origin: str, destination: str) -> list[TransferFare]:
    """1回の乗り継ぎで行ける運賃を、安い順(同額なら短い順)に全部求める。"""
    found = []
    for kind, first, second, connections in KINDS:
        for a, b, forward in ((origin, destination, True), (destination, origin, False)):
            if a in first.STATIONS and b in second.STATIONS:
                found += [
                    transfer_fare(kind, first, second, a, a_stop, b_stop, b, forward)
                    for a_stop, b_stop in connections
                    if can_connect(first, second, a, a_stop, b_stop, b)
                ]
    return sorted(found, key=lambda fare: (fare.yen, fare.operating_km))
