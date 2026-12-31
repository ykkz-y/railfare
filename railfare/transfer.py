"""2つの会社を1回乗り継ぐ場合の普通旅客運賃を計算する。

COMPANIES にある会社のうちの2社を扱う。2回乗り継ぐ場合は two_transfers.py。
小田急・京王・西武・京成・相鉄・東武と small.py の会社の、乗り継ぎ駅と割引の表は private_links.py にある。
"""

from dataclasses import dataclass
from functools import cache

from . import (
    fare,
    keikyu,
    keio,
    keisei,
    metro,
    odakyu,
    private_links,
    routes,
    seibu,
    small,
    sotetsu,
    tobu,
    toei,
    tokyu,
)
from .fare import Fare, Step
from .subway import half_rounded_up

Connections = tuple[tuple[str, str], ...]


class Jr:
    """東京メトロなどのモジュールと同じ形で、JR東日本を扱う。"""

    STATIONS = {station for line in routes.LINES for station in line.stations}
    station_fare = staticmethod(cache(fare.station_fare))

    @staticmethod
    def linked(station: str) -> list[str]:
        return []


# 会社の順番。乗り継ぎの会社名は、乗る向きによらずこの順に並べる。
COMPANIES = (
    *(Jr, metro, toei, tokyu, keikyu, odakyu, keio, seibu, keisei, sotetsu, tobu),
    *(small.tx, small.yokohama, small.minatomirai, small.saitama, small.toyo),
    *(small.tama, small.yurikamome, small.rinkai, small.monorail),
)
LABELS = {
    Jr: "JR",
    metro: "メトロ",
    toei: "都営",
    tokyu: "東急",
    keikyu: "京急",
    odakyu: "小田急",
    keio: "京王",
    seibu: "西武",
    keisei: "京成",
    sotetsu: "相鉄",
    tobu: "東武",
    small.tx: "つくばエクスプレス",
    small.yokohama: "横浜市営",
    small.minatomirai: "みなとみらい線",
    small.saitama: "埼玉高速",
    small.toyo: "東葉高速",
    small.tama: "多摩モノレール",
    small.yurikamome: "ゆりかもめ",
    small.rinkai: "りんかい線",
    small.monorail: "東京モノレール",
}
NAMES = {
    Jr: "JR東日本",
    metro: "東京メトロ",
    toei: "都営地下鉄",
    tokyu: "東急電鉄",
    keikyu: "京急電鉄",
    odakyu: "小田急電鉄",
    keio: "京王電鉄",
    seibu: "西武鉄道",
    keisei: "京成電鉄",
    sotetsu: "相模鉄道",
    tobu: "東武鉄道",
    small.tx: "つくばエクスプレス",
    small.yokohama: "横浜市営地下鉄",
    small.minatomirai: "みなとみらい線",
    small.saitama: "埼玉高速鉄道",
    small.toyo: "東葉高速鉄道",
    small.tama: "多摩モノレール",
    small.yurikamome: "ゆりかもめ",
    small.rinkai: "りんかい線",
    small.monorail: "東京モノレール",
}
# 会社の記号(private_links.py で使う)。
KEYS = {
    "jr": Jr,
    "metro": metro,
    "toei": toei,
    "tokyu": tokyu,
    "keikyu": keikyu,
    "odakyu": odakyu,
    "keio": keio,
    "seibu": seibu,
    "keisei": keisei,
    "sotetsu": sotetsu,
    "tobu": tobu,
    "tx": small.tx,
    "yokohama": small.yokohama,
    "minatomirai": small.minatomirai,
    "saitama": small.saitama,
    "toyo": small.toyo,
    "tama": small.tama,
    "yurikamome": small.yurikamome,
    "rinkai": small.rinkai,
    "monorail": small.monorail,
}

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

# 東急電鉄との乗り継ぎ。同じ名前の駅と、旅客連絡運輸規則別表にある武蔵溝ノ口・溝の口。
JR_TOKYU: Connections = (
    *((station, station) for station in sorted(Jr.STATIONS & tokyu.STATIONS)),
    ("武蔵溝ノ口", "溝の口"),
)
METRO_TOKYU: Connections = tuple((s, s) for s in sorted(metro.STATIONS & tokyu.STATIONS))
TOEI_TOKYU: Connections = tuple((s, s) for s in sorted(toei.STATIONS & tokyu.STATIONS))

# 京急電鉄との乗り継ぎ。鉄道営業のご案内(2026年11月21日現在)の路線図で、
# 乗り換えの線が書かれている駅。JRの八丁畷は、まだ扱っていない線にある。
JR_KEIKYU: Connections = (
    ("品川", "品川"),
    ("川崎", "京急川崎"),
    ("鶴見", "京急鶴見"),
    ("東神奈川", "京急東神奈川"),
    ("横浜", "横浜"),
    ("新杉田", "杉田"),
    ("逗子", "逗子・葉山"),
    ("久里浜", "京急久里浜"),
)
TOEI_KEIKYU: Connections = (("泉岳寺", "泉岳寺"),)
TOKYU_KEIKYU: Connections = (("横浜", "横浜"),)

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

# 東急電鉄との乗継割引(地下鉄の駅, 接続駅, 東急の駅, 大人の割引額)。小児はどれも 10 円。
# 東京メトロは営業のご案内 13。
METRO_TOKYU_DISCOUNTS = (
    (
        {"表参道", "外苑前", "青山一丁目", "代々木公園", "明治神宮前", "乃木坂", "北参道"},
        "渋谷",
        {"池尻大橋", "三軒茶屋", "代官山", "中目黒"},
        20,
    ),
    ({"恵比寿", "広尾"}, "中目黒", {"渋谷", "代官山", "祐天寺", "学芸大学"}, 20),
    ({"白金台", "白金高輪"}, "目黒", {"不動前", "武蔵小山", "西小山"}, 20),
)
# 都営地下鉄は連絡運輸規程 第4条第3項・第4項。両社とも大人 10 円、小児 5 円引き。
TOEI_TOKYU_DISCOUNTS = (
    ({"白金台", "白金高輪"}, "目黒", {"不動前", "武蔵小山", "西小山"}, 20),
)

# 営業のご案内 12-2: 綾瀬から西日暮里でJRに乗り継ぐときの、東京メトロの運賃。
AYASE_NISHI_NIPPORI_FARE = 180

# 東京都地下高速電車連絡運輸規程 第4条第2項第1号: 東京メトロと都営地下鉄の割引額。
SUBWAY_DISCOUNT = 70

# 京急電鉄との乗継割引(相手の会社の駅, 接続駅, 京急の駅, 大人の割引額)。小児はどれも 10 円。
# 京急 旅客営業規則 第32条の2・第94条の2。八丁畷で乗り継ぐJRの区間は扱っていない。
KEIKYU_YOKOHAMA_ENDS = {"子安", "神奈川新町", "京急東神奈川", "神奈川", "戸部", "日ノ出町"}
JR_KEIKYU_DISCOUNTS = (
    (
        {"高輪ゲートウェイ", "田町", "大崎", "五反田", "大井町"},
        "品川",
        {"泉岳寺", "北品川", "新馬場", "青物横丁", "鮫洲"},
        10,
    ),
    ({"東神奈川", "桜木町", "関内", "保土ケ谷"}, "横浜", KEIKYU_YOKOHAMA_ENDS, 10),
)
TOEI_KEIKYU_DISCOUNTS = (
    (
        {"三田", "大門", "高輪台", "五反田", "芝公園", "白金高輪"},
        "泉岳寺",
        {"品川", "北品川", "新馬場"},
        20,
    ),
)
TOKYU_KEIKYU_DISCOUNTS = (({"白楽", "東白楽", "反町"}, "横浜", KEIKYU_YOKOHAMA_ENDS, 20),)


@dataclass(frozen=True)
class TransferFare(Fare):
    child: int = 0
    special: bool = False  # 特定の区間だけの割引か特例がある
    parts: tuple[Fare, ...] = ()  # 会社ごとの運賃(乗る順)。1回の乗り継ぎだけに入る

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


@dataclass(frozen=True)
class JrTokyuFare(TransferFare):
    company = "JR東日本と東急電鉄"
    rulebook = "旅客営業規則と、東急電鉄の公式サイト"
    child_rule = "会社ごとに大人の半額。JRは10円未満切り捨て、東急は切り上げ"
    route_note = "2つの会社の運賃を足した額です。乗り継ぎは1回だけの経路から選んでいます。"


@dataclass(frozen=True)
class MetroTokyuFare(TransferFare):
    company = "東京メトロと東急電鉄"
    rulebook = "東京メトロ 旅客営業規程と、東急電鉄の公式サイト"
    child_rule = "会社ごとに大人の半額、10円未満切り上げ"
    route_note = (
        "2つの会社の運賃を足した額です。乗り継ぎは1回だけの経路から選んでいます。"
        "割引は、2つの会社を通しで乗れる連絡きっぷを使うときの額です。"
    )


@dataclass(frozen=True)
class ToeiTokyuFare(TransferFare):
    company = "都営地下鉄と東急電鉄"
    rulebook = "東京都地下高速電車旅客営業規程と、東急電鉄の公式サイト"
    child_rule = "会社ごとに大人の半額、10円未満切り上げ"
    route_note = MetroTokyuFare.route_note


@dataclass(frozen=True)
class JrKeikyuFare(TransferFare):
    company = "JR東日本と京急電鉄"
    rulebook = "両社の旅客営業規則"
    child_rule = "会社ごとに大人の半額。JRは10円未満切り捨て、京急は切り上げ"
    route_note = MetroTokyuFare.route_note


@dataclass(frozen=True)
class ToeiKeikyuFare(TransferFare):
    company = "都営地下鉄と京急電鉄"
    rulebook = "東京都地下高速電車旅客営業規程と、京急電鉄 旅客営業規則"
    child_rule = "会社ごとに大人の半額、10円未満切り上げ"
    route_note = MetroTokyuFare.route_note


@dataclass(frozen=True)
class TokyuKeikyuFare(TransferFare):
    company = "東急電鉄と京急電鉄"
    rulebook = "東急電鉄の公式サイトと、京急電鉄 旅客営業規則"
    child_rule = "会社ごとに大人の半額、10円未満切り上げ"
    route_note = MetroTokyuFare.route_note


def private_fare(first, second) -> type[TransferFare]:
    """private_links.py にある2社の、運賃の種類。"""
    rounding = "。JRは10円未満切り捨て、ほかの会社は切り上げ" if first is Jr else "、10円未満切り上げ"
    has_discount = (first, second) in DISCOUNT_TABLES
    return type(
        "PrivateFare",
        (TransferFare,),
        {
            "company": f"{NAMES[first]}と{NAMES[second]}",
            "rulebook": "それぞれの会社の規則",
            "child_rule": f"会社ごとに大人の半額{rounding}",
            "route_note": MetroTokyuFare.route_note if has_discount else JrTokyuFare.route_note,
        },
    )


# ---- 計算 ----


def rides(company, end: str, stop: str) -> bool:
    """end と stop の間で、その会社の列車に乗るか。"""
    if end == stop or end in company.linked(stop):
        return False
    network = getattr(company, "NETWORK", None)
    return network is None or network.connected(end, stop)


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


def through(
    first, second, a: str, a_stop: str, b_stop: str, b: str
) -> tuple[int, int, list[Step], bool]:
    """2社を続けて乗るときの、割引や特例を入れた運賃。(大人, 小児, 割引の計算, 特例があるか)"""
    a_fare, b_fare = first.station_fare(a, a_stop), second.station_fare(b_stop, b)
    yen, child = a_fare.yen + b_fare.yen, a_fare.child_yen + b_fare.child_yen
    if (first, second) == (metro, toei):
        yen -= SUBWAY_DISCOUNT
        text = f"乗り継ぎの割引 {SUBWAY_DISCOUNT} 円引き = {yen} 円"
        return yen, half_rounded_up(yen), [Step("連絡運輸規程 第4条第2項", text)], False
    if (first, second, b, b_stop) == (Jr, metro, "綾瀬", "西日暮里"):
        special = AYASE_NISHI_NIPPORI_FARE
        yen += special - b_fare.yen
        child += half_rounded_up(special) - b_fare.child_yen
        text = (
            f"綾瀬〜西日暮里でJRと乗り継ぐときの特例(連絡きっぷの場合)"
            f" メトロを {special} 円にする = {yen} 円"
        )
        return yen, child, [Step("営業のご案内 12", text)], True
    article, table = DISCOUNT_TABLES.get((first, second), ("", ()))
    for a_ends, stop, b_ends, discount, *more in table:
        # 押上のように、同じ駅のほかに歩いて乗り換える駅もあるときは、同じ駅での乗り継ぎだけ。
        away = b_stop != stop and stop in second.STATIONS and (stop, stop) in LINKED_PAIRS[first, second]
        if a in a_ends and a_stop == stop and b in b_ends and not away:
            child_discount = more[0] if more else CHILD_DISCOUNT
            yen, child = yen - discount, child - child_discount
            text = (
                f"乗継割引 大人 {discount} 円引き = {yen} 円、"
                f"小児 {child_discount} 円引き = {child} 円"
            )
            return yen, child, [Step(article, text)], True
    return yen, child, [], False


DISCOUNT_TABLES = {
    (Jr, metro): (
        "営業のご案内 13",
        tuple((jr, stop, ends, yen) for ends, stop, jr, yen in DISCOUNTS),
    ),
    (metro, tokyu): ("営業のご案内 13", METRO_TOKYU_DISCOUNTS),
    (toei, tokyu): ("連絡運輸規程 第4条第3項", TOEI_TOKYU_DISCOUNTS),
    (Jr, keikyu): ("京急 第94条の2", JR_KEIKYU_DISCOUNTS),
    (toei, keikyu): ("京急 第94条の2", TOEI_KEIKYU_DISCOUNTS),
    (tokyu, keikyu): ("京急 第94条の2", TOKYU_KEIKYU_DISCOUNTS),
    **{(KEYS[a], KEYS[b]): table for (a, b), table in private_links.DISCOUNTS.items()},
}

SUM_ARTICLES = {
    (Jr, metro): "旅客連絡運輸規則 第48条",
    (Jr, toei): "旅客連絡運輸規則 第48条",
    (metro, toei): "連絡運輸規程 第4条第2項",
}


def transfer_fare(kind, first, second, a: str, a_stop: str, b_stop: str, b: str, forward: bool):
    """a(first の駅)と b(second の駅)の間の運賃。forward は a から b へ乗るとき True。"""
    if forward:
        a_fare, b_fare = first.station_fare(a, a_stop), second.station_fare(b_stop, b)
    else:
        a_fare, b_fare = first.station_fare(a_stop, a), second.station_fare(b, b_stop)
    parts = [(LABELS[first], a_fare), (LABELS[second], b_fare)]
    if not forward:
        parts.reverse()
    steps = [
        Step(f"{label} {step.article}", step.text) for label, part in parts for step in part.steps
    ]
    amounts = " + ".join(f"{label} {part.yen} 円" for label, part in parts)
    article = SUM_ARTICLES.get((first, second), "運賃の合計")
    steps.append(Step(article, f"両社の運賃を足す {amounts} = {a_fare.yen + b_fare.yen} 円"))
    yen, child, discounts, special = through(first, second, a, a_stop, b_stop, b)

    name = stop_name(a_stop, b_stop) if forward else stop_name(b_stop, a_stop)
    return kind(
        yen,
        (*steps, *discounts),
        f"{name}で乗り継ぎ",
        a_fare.operating_km + b_fare.operating_km,
        a_fare.route + b_fare.route if forward else b_fare.route + a_fare.route,
        child=child,
        special=special,
        parts=tuple(part for _, part in parts),
    )


KINDS = (
    (JrMetroFare, Jr, metro, JR_METRO),
    (JrToeiFare, Jr, toei, JR_TOEI),
    (MetroToeiFare, metro, toei, METRO_TOEI),
    (JrTokyuFare, Jr, tokyu, JR_TOKYU),
    (MetroTokyuFare, metro, tokyu, METRO_TOKYU),
    (ToeiTokyuFare, toei, tokyu, TOEI_TOKYU),
    (JrKeikyuFare, Jr, keikyu, JR_KEIKYU),
    (ToeiKeikyuFare, toei, keikyu, TOEI_KEIKYU),
    (TokyuKeikyuFare, tokyu, keikyu, TOKYU_KEIKYU),
    *(
        (private_fare(KEYS[a], KEYS[b]), KEYS[a], KEYS[b], connections)
        for (a, b), connections in private_links.CONNECTIONS.items()
    ),
)

LINKED_PAIRS = {(first, second): connections for _, first, second, connections in KINDS}

# ---- 名前は同じでも場所が違う駅 ----

# 区別した呼び名 → (駅名, その駅がある会社)
PLACES = {
    "入谷(相模線)": ("入谷", (Jr,)),
    "入谷(日比谷線)": ("入谷", (metro,)),
    "小川町(八高線・東上線)": ("小川町", (Jr, tobu)),
    "小川町(新宿線)": ("小川町", (toei,)),
    "大和(水戸線)": ("大和", (Jr,)),
    "大和(小田急・相鉄)": ("大和", (odakyu, sotetsu)),
    "霞ケ関(メトロ)": ("霞ケ関", (metro,)),
    "霞ケ関(東上線)": ("霞ケ関", (tobu,)),
    "浅草(東武・地下鉄)": ("浅草", (metro, toei, tobu)),
    "浅草(つくばエクスプレス)": ("浅草", (small.tx,)),
    "弘明寺(京急)": ("弘明寺", (keikyu,)),
    "弘明寺(横浜市営)": ("弘明寺", (small.yokohama,)),
}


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
