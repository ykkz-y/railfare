"""路線が1つか2つの会社の普通旅客運賃を計算する。

つくばエクスプレス・横浜市営地下鉄・みなとみらい線・埼玉高速鉄道・東葉高速鉄道・多摩モノレール・
ゆりかもめ・りんかい線・東京モノレール。どの会社も、2つの駅の間の距離か、駅の組で運賃が決まる。
"""

import csv
from decimal import Decimal
from functools import cache
from pathlib import Path

from .fare import Fare, Step, round_up_km
from .lines import Line, Section
from .routes import Route
from .subway import Network, distance_steps, half_rounded_up, via

DATA = Path(__file__).parent.parent / "data"

Pairs = dict[frozenset[str], int]


class SmallFare(Fare):
    student_note = "学割は、計算していません。"

    @property
    def child_yen(self) -> int:
        return half_rounded_up(self.yen)

    @property
    def student_yen(self) -> None:
        return None


class Company:
    """ほかの会社のモジュールと同じ名前(STATIONS, LINES, NETWORK, station_fare, linked)で使う。

    bands は (何 km まで, 運賃)。pairs は、距離によらず運賃が決まっている駅の組。
    """

    def __init__(
        self,
        name: str,
        rulebook: str,
        distances_csv: str,
        km_article: str,
        fare_article: str,
        child_rule: str,
        bands: tuple[tuple[str | int, int], ...] = (),
        pairs: Pairs | None = None,
        pair_article: str = "",
        rounds_up: bool = True,
        measured: bool = False,
        route_note: str = "",
    ) -> None:
        self.NETWORK = Network(name, DATA / distances_csv, linked=())
        self.LINES: tuple[Line, ...] = self.NETWORK.lines
        self.STATIONS: set[str] = self.NETWORK.stations
        self.linked = self.NETWORK.linked
        self.measured = measured  # 距離が公式の値ではなく、地図から測ったおおよその値か
        self.km_article = km_article
        self.fare_article = fare_article
        self.bands = tuple((Decimal(longest), yen) for longest, yen in bands)
        self.pairs = pairs or {}
        self.pair_article = pair_article
        self.rounds_up = rounds_up
        texts = {
            "company": name,
            "rulebook": rulebook,
            "child_rule": f"{child_rule}: 大人の半額、10円未満切り上げ",
            "route_note": route_note or "駅から駅まで、経路は1つだけです。",
        }
        self.kind = type("CompanyFare", (SmallFare,), texts)
        self.station_fare = cache(self._station_fare)

    def _station_fare(self, origin: str, destination: str) -> Fare:
        """2つの駅の間の大人片道普通旅客運賃(きっぷ)。"""
        origin, destination = self.NETWORK.check(origin, destination)
        route: Route = self.NETWORK.shortest_route(origin, destination)
        length = sum((section.distance for section in route), Decimal(0))
        yen = self.pairs.get(frozenset((origin, destination)))
        steps: list[Step] = []
        if not self.measured:
            steps += distance_steps(route, self.km_article, self.km_article)[1]
        if yen is not None:
            steps.append(Step(self.pair_article, f"{origin}〜{destination}の運賃 {yen} 円"))
        else:
            km = Decimal(round_up_km(length)) if self.rounds_up else length
            if self.rounds_up:
                steps.append(Step(self.km_article, f"{length} km → {km} km(1 km 未満は切り上げ)"))
            yen = next(yen for longest, yen in self.bands if km <= longest)
            steps.append(Step(self.fare_article, f"{km} km の運賃 {yen} 円"))
        return self.kind(yen, tuple(steps), via(route), length, route)


def pair_fares(path: Path) -> Pairs:
    with path.open(encoding="utf-8", newline="") as file:
        return {frozenset((row["from"], row["to"])): int(row["yen"]) for row in csv.DictReader(file)}


def discounted_neighbors(line: tuple[str, ...], also: tuple[tuple[str, str], ...], yen: int) -> Pairs:
    """隣の駅までと、also の駅の組の、割引運賃。"""
    return {frozenset(pair): yen for pair in (*zip(line, line[1:]), *also)}


tx = Company(
    "つくばエクスプレス",
    "首都圏新都市鉄道 旅客営業規則と、公式の普通旅客運賃表",
    "tsukuba-express-distances.csv",
    km_article="",
    fare_article="",
    child_rule="公式の普通旅客運賃表",
    pairs=pair_fares(DATA / "tsukuba-express-fares.csv"),
    pair_article="第52条・普通旅客運賃表",
    measured=True,
    route_note=(
        "駅から駅まで、経路は1つだけです。運賃は公式の運賃表の額です。"
        "駅の間の距離は公式の資料が見つからないので、地図から測ったおおよその値です。"
    ),
)
yokohama = Company(
    "横浜市営地下鉄",
    "横浜市交通局の普通旅客運賃表と営業キロ程表",
    "yokohama-subway-distances.csv",
    km_article="営業キロ程表",
    fare_article="普通旅客運賃表",
    child_rule="普通旅客運賃表",
    bands=(
        (3, 210),
        (7, 250),
        (11, 280),
        (15, 310),
        (19, 340),
        (23, 370),
        (27, 400),
        (31, 430),
        (35, 470),
        (39, 500),
        (43, 530),
        (47, 560),
    ),
    route_note="2つの線は、センター北とセンター南でつながっています。いちばん短い経路で計算しています。",
)
minatomirai = Company(
    "みなとみらい線",
    "横浜高速鉄道 旅客営業規則",
    "minatomirai-distances.csv",
    km_article="別表第1号",
    fare_article="第77条・別表第2号の1",
    child_rule="別表第2号の1",
    bands=((3, 200), (5, 230)),
)
saitama = Company(
    "埼玉高速鉄道",
    "埼玉高速鉄道 旅客営業規則",
    "saitama-railway-distances.csv",
    km_article="別表第1号",
    fare_article="別表第1号",
    child_rule="旅客営業規則",
    bands=((3, 210), (5, 270), (7, 310), (9, 350), (11, 400), (13, 440), (15, 480)),
)
toyo = Company(
    "東葉高速鉄道",
    "東葉高速鉄道 旅客営業規則",
    "toyo-rapid-distances.csv",
    km_article="第8条・別表第1号",
    fare_article="第77条・別表第1号",
    child_rule="旅客営業規則",
    bands=((3, 210), (5, 300), (7, 370), (9, 440), (11, 520), (14, 580), (17, 640)),
)
_TAMA_LINE = "tama-monorail-distances.csv"
tama = Company(
    "多摩モノレール",
    "多摩都市モノレール 旅客営業規則",
    _TAMA_LINE,
    km_article="別表第2号",
    fare_article="第47条・別表第3号",
    child_rule="別表第3号",
    bands=((3, 220), (5, 270), (7, 320), (10, 370), (16, 410)),
    pairs={
        **discounted_neighbors(
            tuple(Network("", DATA / _TAMA_LINE, linked=()).lines[0].stations),
            (("柴崎体育館", "立川北"), ("立川南", "高松")),
            110,
        ),
        frozenset(("立川北", "高幡不動")): 270,
        frozenset(("立川南", "桜街道")): 270,
        frozenset(("立川南", "砂川七番")): 220,
    },
    pair_article="別表第3号の割引運賃・特定運賃",
    route_note=(
        "駅から駅まで、経路は1つだけです。隣の駅までの 110 円は割引の運賃で、"
        "2027年3月12日の終電までです。その後は 220 円になります。"
    ),
)
yurikamome = Company(
    "ゆりかもめ",
    "ゆりかもめ 旅客営業規則",
    "yurikamome-distances.csv",
    km_article="別表第1",
    fare_article="別表第2",
    child_rule="別表第2",
    bands=((2, 190), (5, 260), (8, 330), (15, 390)),
)
rinkai = Company(
    "りんかい線",
    "東京臨海高速鉄道の公式の普通運賃表",
    "rinkai-distances.csv",
    km_article="普通運賃表",
    fare_article="普通運賃表",
    child_rule="普通運賃表",
    bands=((3, 210), (6, 280), (9, 340), (13, 400)),
)
monorail = Company(
    "東京モノレール",
    "東京モノレール 旅客営業規則",
    "tokyo-monorail-distances.csv",
    km_article="別表第1号",
    fare_article="第36条・第42条",
    child_rule="第39条の2",
    bands=(("1.5", 180), ("4.5", 230), ("7.5", 320), ("10.5", 390), ("13.5", 460), ("17.8", 520)),
    rounds_up=False,
)
