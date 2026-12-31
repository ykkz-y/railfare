"""会社間で2回乗り継ぐ場合の普通旅客運賃を計算する。

きっぷを分けて買うときの額を足す。続けて乗る2社に連絡きっぷの割引や特例があれば、
いちばん安くなる1か所に使う(東京メトロと都営地下鉄なら 70 円引き)。

JR東日本と都営地下鉄の普通の連絡きっぷはない(東京都地下高速電車連絡運輸規程 第2条第2項第四は
定期乗車券だけ)。

扱わない経路:
- JR→東京メトロ→JR。通しのきっぷでは前後のJRの距離をつないで計算する(旅客連絡運輸規則
  第43条)が、そのきっぷを売っている区間の公式の資料が見つかっていない。
- JR のほかの同じ会社に2回乗る経路(東京メトロ→都営地下鉄→東京メトロ など)。その会社だけに乗る
  運賃より安くならない(tests/test_two_transfers.py で確かめている)。ただし TWICE の組は安くなる
  ことがあるので入れる。
"""

from dataclasses import dataclass

from . import keisei, metro, seibu, tobu, toei
from .fare import Step
from .transfer import (
    COMPANIES,
    KINDS,
    LABELS,
    NAMES,
    Jr,
    TransferFare,
    can_connect,
    stop_name,
    through,
)

Leg = tuple[object, str, str]  # 会社, 乗る駅, 降りる駅

LINKS = {(first, second): connections for _, first, second, connections in KINDS}


def linked_companies(x, y) -> bool:
    return (x, y) in LINKS or (y, x) in LINKS


# (2回乗る会社, 間の会社)。池袋線と新宿線の都心側どうしや、多摩川線、京成の松戸線と本線、東武の東上線と伊勢崎線の間など。
TWICE = {
    *((Jr, y) for y in COMPANIES if y not in (Jr, metro)),
    (seibu, Jr),
    (seibu, metro),
    (seibu, toei),
    (keisei, Jr),
    (tobu, Jr),
    (tobu, metro),
    (tobu, keisei),
}

# 会社の順番。間の会社は、前後の会社と乗り継げる。
ORDERS = tuple(
    (x, y, z)
    for x in COMPANIES
    for y in COMPANIES
    for z in COMPANIES
    if linked_companies(x, y) and linked_companies(y, z) and (x != z or (x, y) in TWICE)
)


@dataclass(frozen=True)
class TwoTransferFare(TransferFare):
    company: str = ""
    route_note: str = ""

    rulebook = "それぞれの会社の規則"

    @property
    def child_rule(self) -> str:
        jr = "JRは切り捨て、ほかの会社は切り上げ" if NAMES[Jr] in self.company else "切り上げ"
        return f"きっぷごとに大人の半額。10円未満は、{jr}"


def links(x, y) -> tuple[tuple[str, str], ...]:
    """x から y へ乗り継げる駅の組。"""
    return LINKS[x, y] if (x, y) in LINKS else tuple((b, a) for a, b in LINKS[y, x])


def connects(x, y, a: str, x_stop: str, y_stop: str, b: str) -> bool:
    if (x, y) in LINKS:
        return can_connect(x, y, a, x_stop, y_stop, b)
    return can_connect(y, x, b, y_stop, x_stop, a)


def together(one: Leg, two: Leg) -> tuple[int, int, list[Step], bool]:
    """続けて乗る2社の、連絡きっぷの運賃。"""
    (x, a, x_stop), (y, y_stop, b) = one, two
    if (x, y) in LINKS:
        return through(x, y, a, x_stop, y_stop, b)
    return through(y, x, b, y_stop, x_stop, a)


def cheapest(legs: tuple[Leg, ...]) -> tuple[int, int | None]:
    """いちばん安い合計と、連絡きっぷにする場所(何番目と次か)。"""
    yen = [company.station_fare(a, b).yen for company, a, b in legs]
    best: tuple[int, int | None] = (sum(yen), None)
    for i in (0, 1):
        total = together(legs[i], legs[i + 1])[0] + yen[2 - 2 * i]
        if total < best[0]:
            best = (total, i)
    return best


def build(legs: tuple[Leg, ...]) -> TwoTransferFare:
    fares = [company.station_fare(a, b) for company, a, b in legs]
    labels = [LABELS[company] for company, _, _ in legs]
    steps = [
        Step(f"{label} {step.article}", step.text)
        for label, part in zip(labels, fares)
        for step in part.steps
    ]
    tickets = [(label, part.yen, part.child_yen) for label, part in zip(labels, fares)]
    total, i = cheapest(legs)
    if i is not None:
        yen, child, discounts, _ = together(legs[i], legs[i + 1])
        both = fares[i].yen + fares[i + 1].yen
        pair = f"{labels[i]} {fares[i].yen} 円 + {labels[i + 1]} {fares[i + 1].yen} 円"
        steps.append(Step("連絡きっぷ", f"続けて乗る2社の運賃を足す {pair} = {both} 円"))
        steps += discounts
        tickets[i : i + 2] = [(f"{labels[i]}・{labels[i + 1]}の連絡きっぷ", yen, child)]
    amounts = " + ".join(f"{label} {yen} 円" for label, yen, _ in tickets)
    steps.append(Step("きっぷを分けて買う", f"{amounts} = {total} 円"))

    companies = [company for company, _, _ in legs]
    changes = "、".join(stop_name(p[2], q[1]) for p, q in zip(legs, legs[1:]))
    return TwoTransferFare(
        total,
        tuple(steps),
        f"{changes}で乗り継ぎ",
        sum(part.operating_km for part in fares),
        tuple(section for part in fares for section in part.route),
        child=sum(child for _, _, child in tickets),
        company=company_name(companies),
        route_note=note(companies, i),
    )


def company_name(companies: list) -> str:
    """乗る向きによらない呼び名。"""
    if companies[0] is not companies[2]:
        companies = sorted(companies, key=COMPANIES.index)
    return "・".join(NAMES[company] for company in companies)


def note(companies: list, i: int | None) -> str:
    if not {Jr, metro, toei}.issuperset(companies):
        text = (
            "きっぷを分けて買うときの額です。"
            "3つの区間を1枚で乗れるきっぷがあるかは、調べていません。"
        )
    elif metro in companies:
        text = "3つの会社を1枚で乗れる普通のきっぷはないので、分けて買うときの額です。"
    else:
        text = (
            "JR東日本と都営地下鉄を1枚で乗れる普通のきっぷはないので、"
            "3枚に分けて買うときの額です。"
        )
    if i is None:
        return text
    pair = companies[i : i + 2]
    names = "と".join(NAMES[company] for company in sorted(pair, key=COMPANIES.index))
    if set(pair) == {metro, toei}:
        return f"{text}{names}を続けて乗るところは、連絡きっぷを使って70円引きにしています(連絡運輸規程 第4条第2項)。"
    return f"{text}{names}を続けて乗るところは、連絡きっぷの割引か特例を使っています。"


def journeys(origin: str, destination: str) -> list[tuple[Leg, ...]]:
    """会社間で2回乗り継ぐ経路。"""
    found = []
    for x, y, z in ORDERS:
        if origin not in x.STATIONS or destination not in z.STATIONS:
            continue
        for x_stop, y_in in links(x, y):
            for y_out, z_stop in links(y, z):
                if (
                    x_stop != z_stop
                    and connects(x, y, origin, x_stop, y_in, y_out)
                    and connects(y, z, y_in, y_out, z_stop, destination)
                ):
                    found.append(((x, origin, x_stop), (y, y_in, y_out), (z, z_stop, destination)))
    return found


def station_fares(origin: str, destination: str, limit: int = 20) -> list[TwoTransferFare]:
    """2回の乗り継ぎで行ける運賃を、安い順(同額なら短い順)に求める。"""

    def order(legs: tuple[Leg, ...]):
        km = sum(company.station_fare(a, b).operating_km for company, a, b in legs)
        # 最後の2つは、どちら向きに乗っても同じ順番にするため。
        stops = sorted((company_name([c for c, _, _ in legs]), *(s for _, a, b in legs for s in (a, b))))
        return cheapest(legs)[0], km, stops

    return [build(legs) for legs in sorted(journeys(origin, destination), key=order)[:limit]]
