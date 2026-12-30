"""路線ごとの駅と、起点からの営業キロ・賃率換算キロ。

距離は data/ の CSV から読み込む。出典は data/README.md を参照。
"""

import csv
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path


@dataclass(frozen=True)
class Line:
    name: str
    stations: dict[str, Decimal]  # 駅名 → 起点からの営業キロ
    is_local: bool = False  # 地方交通線(別表第1号)なら True
    converted: dict[str, Decimal] | None = None  # 地方交通線の、起点からの賃率換算キロ
    kana: dict[str, str] | None = None  # 駅名 → 読み


@dataclass(frozen=True)
class Section:
    """1つの路線の中で乗る区間。"""

    line: Line
    origin: str
    destination: str

    @property
    def distance(self) -> Decimal:
        """第14条第2項: 発着区間の駅間の営業キロ。"""
        stations = self.line.stations
        return abs(stations[self.destination] - stations[self.origin])

    @property
    def calculated(self) -> Decimal:
        """第14条の2第1項: 運賃計算キロ。幹線は営業キロ、地方交通線は賃率換算キロ。"""
        stations = self.line.converted or self.line.stations
        return abs(stations[self.destination] - stations[self.origin])

    @property
    def path(self) -> tuple[str, ...]:
        """発駅から着駅までに通る駅。"""
        names = tuple(self.line.stations)
        i, j = names.index(self.origin), names.index(self.destination)
        return names[i : j + 1] if i < j else names[j : i + 1][::-1]


# ---- 駅の営業キロのデータ ----

DISTANCES_CSV = Path(__file__).parent.parent / "data" / "kippu-navi-distances.csv"


def read_distances() -> dict[str, list[dict[str, str]]]:
    """データの路線名 → 駅の行(路線の順)。"""
    rows: dict[str, list[dict[str, str]]] = {}
    with DISTANCES_CSV.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            rows.setdefault(row["lineName"], []).append(row)
    return rows


def load_line(name: str, data_name: str, first: str, last: str) -> Line:
    """データの路線から first〜last の区間を取り出す。name は表示に使う通称。"""
    rows = DISTANCES[data_name]
    # データでは、同じ名前の駅に「（川）日進」のような印が付いている。扱う範囲では重ならない。
    names = [row["station"].split("）")[-1] for row in rows]
    section = slice(names.index(first), names.index(last) + 1)
    kinds = {row["classification"] for row in rows[section]}
    if kinds not in ({"幹線"}, {"地方交通線"}):
        raise ValueError(f"{name}の幹線・地方交通線の区別を決められません: {kinds}")

    def column(key: str) -> dict[str, Decimal]:
        return {
            station: Decimal(row[key]).scaleb(-1)  # データの単位は 0.1 km
            for station, row in zip(names[section], rows[section])
        }

    is_local = kinds == {"地方交通線"}
    return Line(
        name,
        column("eigyoDeciKm"),
        is_local,
        column("giseiDeciKm") if is_local else None,
        {station: row["kana"] for station, row in zip(names[section], rows[section])},
    )


DISTANCES = read_distances()

# ---- 扱う路線 ----
# 路線を足すときは、ここにない近道が抜けないようにする。抜けると高い運賃を答えてしまう。
# 抜けていないことは tests/test_network.py で、全国の路線と比べて確かめている。
# すべて東京近郊区間(第156条第2号イ)の中にある。

LINES = (
    load_line("東海道本線", "東海道本線", "東京", "茅ケ崎"),
    load_line("東海道本線(西大井経由)", "品鶴線", "品川", "鶴見"),
    load_line("根岸線", "根岸線", "横浜", "大船"),
    load_line("横須賀線", "横須賀線", "大船", "久里浜"),
    load_line("相模線", "相模線", "茅ケ崎", "橋本"),
    load_line("山手線", "山手線", "品川", "田端"),
    load_line("赤羽線", "赤羽線", "池袋", "赤羽"),
    load_line("東北本線", "東北本線", "東京", "宇都宮"),
    load_line("東北本線(尾久経由)", "東北本線２", "日暮里", "赤羽"),
    load_line("東北本線(戸田公園経由)", "東北本線４", "赤羽", "大宮"),
    load_line("中央本線", "中央本線", "東京", "高尾"),
    load_line("総武本線", "総武本線", "東京", "千葉"),
    load_line("総武本線(御茶ノ水・錦糸町間)", "総武本線２", "御茶ノ水", "錦糸町"),
    load_line("外房線", "外房線", "千葉", "蘇我"),
    load_line("京葉線", "京葉線", "東京", "蘇我"),
    load_line("京葉線(西船橋・市川塩浜間)", "京葉線３", "西船橋", "市川塩浜"),
    load_line("京葉線(西船橋・南船橋間)", "京葉線２", "西船橋", "南船橋"),
    load_line("常磐線", "常磐線", "日暮里", "友部"),
    load_line("水戸線", "水戸線", "小山", "友部"),
    load_line("両毛線", "両毛線", "小山", "新前橋"),
    load_line("上越線", "上越線", "高崎", "新前橋"),
    load_line("武蔵野線", "武蔵野線", "府中本町", "西船橋"),
    load_line("南武線", "南武線", "川崎", "立川"),
    load_line("横浜線", "横浜線", "東神奈川", "八王子"),
    load_line("青梅線", "青梅線", "立川", "拝島"),
    load_line("川越線", "川越線", "大宮", "高麗川"),
    load_line("高崎線", "高崎線", "大宮", "高崎"),
    load_line("八高線", "八高線", "八王子", "倉賀野"),
)
