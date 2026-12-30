"""東京地下鉄(東京メトロ)線の普通旅客運賃を計算する。

条文は「東京メトロ 旅客営業規程」のもので、JRの旅客営業規則とは番号も中身も違う。
駅間の距離は data/tokyo-metro-distances.csv から読み込む。
"""

from dataclasses import dataclass
from decimal import Decimal
from functools import cache
from pathlib import Path

from .fare import Fare, Step, round_up_km
from .subway import Network, half_rounded_up, via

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
    student_note = "東京メトロの片道きっぷに、学割はありません。"
    route_note = (
        "運賃の計算に使う、最も短い経路です。どの経路で行っても運賃は変わりません(第45条)。"
        "改札を出る乗り換えには、時間などの制限があります。"
    )

    @property
    def child_yen(self) -> int:
        """第47条: 小児の運賃。大人の運賃を折半し、10円未満を切り上げる(JRは切り捨て)。"""
        return half_rounded_up(self.yen)

    @property
    def student_yen(self) -> None:
        """片道の普通乗車券に、学生割引はない。"""
        return None


NETWORK = Network(
    "東京メトロ",
    Path(__file__).parent.parent / "data" / "tokyo-metro-distances.csv",
    LINKED_STATIONS,
    CALCULATED_KM,
)
LINES = NETWORK.lines
STATIONS = NETWORK.stations
linked = NETWORK.linked


@cache
def station_fare(origin: str, destination: str) -> MetroFare:
    """2つの駅の間の大人普通旅客運賃(きっぷ、鉄道駅バリアフリー料金を含む)。"""
    origin, destination = NETWORK.check(origin, destination)
    route = NETWORK.shortest_route(origin, destination)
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
