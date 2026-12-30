"""JR東日本と東京メトロを1回乗り継ぐ場合の普通旅客運賃を計算する。

JR→メトロ→JR のように、2回以上乗り継ぐ経路は扱わない。
"""

from dataclasses import dataclass, replace

from . import fare, metro, routes
from .fare import Fare, Step

# 乗り継げる駅(JRの駅, 東京メトロの駅)。同じ名前の駅と、旅客連絡運輸規則別表で
# 名前の違う接続駅とされている2組。入谷は、同じ名前でも場所が違うので除く。
CONNECTIONS = (
    *(
        (station, station)
        for station in sorted(metro.STATIONS)
        if routes.neighbors(station) and station != "入谷"
    ),
    ("原宿", "明治神宮前"),
    ("御茶ノ水", "新御茶ノ水"),
)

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


@dataclass(frozen=True)
class TransferFare(Fare):
    child: int = 0
    special: bool = False  # 乗継割引か、綾瀬・西日暮里間の特例がある

    company = "JR東日本と東京メトロ"
    rulebook = "両社の規則と旅客連絡運輸規則"
    child_rule = "旅客連絡運輸規則 第51条第1号: 会社ごとに大人の半額。JRは10円未満切り捨て、東京メトロは切り上げ"

    @property
    def child_yen(self) -> int:
        return self.child

    @property
    def student_yen(self) -> None:
        """乗り継ぎの学生割引は扱わない。"""
        return None


def can_connect(jr_end: str, jr_stop: str, metro_stop: str, metro_end: str) -> bool:
    if jr_end == jr_stop or metro_end == metro_stop or metro_end in metro.linked(metro_stop):
        return False  # 片方の会社にしか乗らない
    # 営業のご案内 12-1: JR常磐線とまたがるとき、綾瀬・北千住間はJR線として計算する。
    # 両社で同じ線路なので、東京メトロの側に綾瀬・北千住間を入れない。
    if jr_stop == "綾瀬":
        return metro_end == "北綾瀬" and jr_end != "北千住"
    if jr_stop == "北千住":
        return metro_end not in ("綾瀬", "北綾瀬") and jr_end != "綾瀬"
    return True


def transfer_fare(jr_end: str, jr_stop: str, metro_stop: str, metro_end: str, jr_first: bool) -> TransferFare:
    """jr_stop と metro_stop の間で乗り継ぐ運賃。jr_first は先にJRに乗るとき True。"""
    if jr_first:
        jr = fare.station_fare(jr_end, jr_stop)
        subway = metro.station_fare(metro_stop, metro_end)
    else:
        jr = fare.station_fare(jr_stop, jr_end)
        subway = metro.station_fare(metro_end, metro_stop)

    special = metro_end == "綾瀬" and metro_stop == "西日暮里"
    if special:
        step = Step(
            "営業のご案内 12",
            f"綾瀬〜西日暮里でJRと乗り継ぐときの特例 {AYASE_NISHI_NIPPORI_FARE} 円(連絡きっぷの場合)",
        )
        subway = replace(subway, yen=AYASE_NISHI_NIPPORI_FARE, steps=(*subway.steps, step))

    parts = (("JR", jr), ("メトロ", subway)) if jr_first else (("メトロ", subway), ("JR", jr))
    steps = [
        Step(f"{name} {step.article}", step.text) for name, part in parts for step in part.steps
    ]
    yen, child = jr.yen + subway.yen, jr.child_yen + subway.child_yen
    first, second = parts
    steps.append(
        Step(
            "旅客連絡運輸規則 第48条",
            f"両社の運賃を足す {first[0]} {first[1].yen} 円 + {second[0]} {second[1].yen} 円 = {yen} 円",
        )
    )
    for metro_ends, stop, jr_ends, discount in DISCOUNTS:
        if metro_end in metro_ends and metro_stop == stop and jr_end in jr_ends:
            special = True
            yen, child = yen - discount, child - CHILD_DISCOUNT
            steps.append(
                Step(
                    "営業のご案内 13",
                    f"乗継割引 大人 {discount} 円引き = {yen} 円、小児 {CHILD_DISCOUNT} 円引き = {child} 円",
                )
            )

    stops = (jr_stop, metro_stop) if jr_first else (metro_stop, jr_stop)
    name = stops[0] if stops[0] == stops[1] else f"{stops[0]}({stops[1]})"
    return TransferFare(
        yen,
        tuple(steps),
        f"{name}で乗り継ぎ",
        jr.operating_km + subway.operating_km,
        first[1].route + second[1].route,
        child=child,
        special=special,
    )


def station_fares(origin: str, destination: str) -> list[TransferFare]:
    """1回の乗り継ぎで行ける運賃を、安い順(同額なら短い順)に全部求める。"""
    found = []
    for jr_end, metro_end, jr_first in ((origin, destination, True), (destination, origin, False)):
        if routes.neighbors(jr_end) and metro_end in metro.STATIONS:
            found += [
                transfer_fare(jr_end, jr_stop, metro_stop, metro_end, jr_first)
                for jr_stop, metro_stop in CONNECTIONS
                if can_connect(jr_end, jr_stop, metro_stop, metro_end)
            ]
    return sorted(found, key=lambda fare: (fare.yen, fare.operating_km))
