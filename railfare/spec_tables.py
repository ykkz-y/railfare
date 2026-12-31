"""計算仕様書の表(docs/calculation-tables.md)を、プログラムの持つ値から作る。

使い方: python3 -m railfare.spec_tables
表の値を変えたら作り直す。忘れると tests/test_spec_tables.py が失敗する。
"""

from pathlib import Path

from . import keikyu, keisei, metro, odakyu, small, sotetsu, tables, tobu, toei, tokyu, transfer
from . import keio, lines, seibu, turnback, two_transfers, waypoints
from .transfer import NAMES, PLACES

PATH = Path(__file__).parent.parent / "docs" / "calculation-tables.md"


def table(head: tuple[str, ...], rows) -> list[str]:
    lines = ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return ["", *lines, ""]


def upto(fares) -> list[str]:
    return table(("km まで", "円"), fares)


def names(stations) -> str:
    """順番が決まっていない駅の集まりは、並べ替えて書く。"""
    return "、".join(sorted(stations))


def pair(two) -> str:
    return "〜".join(sorted(two))


def data_name(line: lines.Line) -> str:
    """data/kippu-navi-distances.csv での路線名。同じ駅が同じ距離で並んでいる路線を探す。"""
    wanted = [(station, int(km * 10)) for station, km in line.stations.items()]
    found = []
    for name, rows in lines.DISTANCES.items():
        stops = [(row["station"].split("）")[-1], int(row["eigyoDeciKm"])) for row in rows]
        if any(stops[i : i + len(wanted)] == wanted for i in range(len(stops))):
            found.append(name)
    (name,) = found
    return name


def jr_lines() -> list[str]:
    def row(line: lines.Line):
        stations = list(line.stations)
        return line.name, data_name(line), stations[0], stations[-1], "地方交通線" if line.is_local else "幹線"

    return [
        "## JR東日本の路線",
        "",
        "[data/kippu-navi-distances.csv](../data/kippu-navi-distances.csv) から、始めの駅〜終わりの駅を取り出す。",
        *table(("路線", "CSV の lineName", "始めの駅", "終わりの駅", "種類"), map(row, lines.LINES)),
    ]


def jr() -> list[str]:
    return [
        "## JR東日本",
        "",
        "### 幹線 10 km まで(第84条の3第1号)",
        *upto(tables.SHORT_FARES),
        "### 計算に使う営業キロの区分(第77条第2項)。11 km から",
        *table(
            ("営業キロの上限", "区分の幅", "最初の区分に使う営業キロ"),
            ((upper or "なし", width, first) for upper, width, first in tables.DISTANCE_BANDS),
        ),
        "### 幹線の賃率(第77条の3第1項第1号)",
        *table(("地帯の上限 km", "1 km につき銭"), ((u or "なし", r) for u, r in tables.RATES_SEN)),
        "### 幹線の特定額(別表第2号イの2)",
        *table(("km から", "km まで", "円"), tables.SPECIFIC_FARES),
        "### 地方交通線 10 km まで(第84条の3第2号)",
        *upto(tables.LOCAL_SHORT_FARES),
        "### 地方交通線の賃率(第77条の8第1項)",
        *table(("地帯の上限 km", "1 km につき銭"), ((u or "なし", r) for u, r in tables.LOCAL_RATES_SEN)),
        "### 地方交通線の特定額(別表第2号イの6)",
        *table(("km から", "km まで", "円"), tables.LOCAL_SPECIFIC_FARES),
        "### 地方交通線の計算に使う営業キロ(別表第2号イの4)",
        *table(("km から", "km まで", "使う km"), tables.LOCAL_DISTANCE_BANDS),
        "### 東京附近の特定区間(別表第2号イの7)",
        *table(("駅", "駅", "円"), tables.SPECIFIC_SECTION_FARES),
        "### 区間外乗車(第160条の2・第160条の4)",
        "",
        "「両隣」は、分岐駅の両側で通る駅の組。「端」は、きっぷの端が分岐駅であること。「2つ目の側」は、組の後の駅がある側。",
        *table(
            ("条", "分岐駅", "戻る線", "折り返せる駅", "両隣", "追加の条件"),
            (
                (
                    turn.article,
                    turn.junction,
                    turn.line,
                    "、".join(turn.ends),
                    "、".join(f"{a or '端'}と{b}" for a, b in turn.sides),
                    {turnback.to_oku: "2つ目の側の端が尾久", turnback.to_hinkaku: "品鶴線の条件(計算仕様書 7.3)"}.get(
                        turn.allowed, ""
                    ),
                )
                for turn in turnback.TURNS
            ),
        ),
    ]


def others() -> list[str]:
    lines = [
        "## ほかの会社の運賃表",
        "",
        "### 東京メトロ(バリアフリー料金 10 円を含む)",
        *upto(metro.FARES),
        "運賃計算キロ程(営業キロ程のかわりに使う):",
        *table(("区間", "km"), sorted((pair(k), v) for k, v in metro.CALCULATED_KM.items())),
        "歩いて乗り換える駅: " + "、".join("〜".join(p) for p in metro.LINKED_STATIONS),
        "",
        "### 都営地下鉄",
        *upto(toei.FARES),
        "歩いて乗り換える駅: " + "、".join("〜".join(p) for p in toei.NETWORK._linked),
        "",
        "### 東急",
        *upto(tokyu.FARES),
        "均一運賃の路線: " + "、".join(f"{line} {yen} 円" for line, yen in tokyu.FLAT_FARES.items()),
        "",
        "### 京急",
        *upto(keikyu.FARES),
        "特定の額(第78条・第80条第2項):",
        *table(
            ("区間", "円"),
            sorted((pair(k), v) for k, v in {**keikyu.SPECIFIC_FARES, **keikyu.AIRPORT_FARES}.items()),
        ),
        "### 小田急(バリアフリー料金を足す前)",
        *upto(odakyu.FARES),
        "### 京王",
        *upto(keio.FARES),
        "### 西武",
        *upto(seibu.FARES),
        "第70条を表示する線: " + names(seibu.SHORTEST_ONLY),
        "",
        "### 京成 本線など(バリアフリー料金を足す前)",
        *upto(keisei.FARES),
        "### 京成 千原線",
        *upto(keisei.CHIHARA_FARES),
        "### 京成 松戸線",
        *upto(keisei.MATSUDO_FARES),
        "京成の特定の額(第77条第4項):",
        *table(("区間", "円"), sorted((pair(k), v) for k, v in keisei.SPECIFIC_FARES.items())),
        "松戸線の乗継割引: 本線の側の駅は " + names(keisei.MATSUDO_DISCOUNT_MAIN)
        + "。松戸線の側の駅は " + names(keisei.MATSUDO_DISCOUNT_MATSUDO) + "。",
        "",
        "### 相鉄(加算とバリアフリー料金を足す前)",
        *upto(sotetsu.FARES),
        "### 東武(バリアフリー料金 10 円を含む)",
        *upto(tobu.FARES),
    ]
    for company in (small.yokohama, small.minatomirai, small.saitama, small.toyo, small.tama,
                    small.yurikamome, small.rinkai, small.monorail):
        lines += [f"### {NAMES[company]}", *upto(company.bands)]
        if company.pairs:
            lines += ["駅の組で決まる額:", *table(("区間", "円"), sorted((pair(k), v) for k, v in company.pairs.items()))]
    lines += ["### つくばエクスプレス", "", "駅の組ごとの額: [data/tsukuba-express-fares.csv](../data/tsukuba-express-fares.csv)", ""]
    return lines


def rows_of(first, second, discounts):
    for a_ends, stop, b_ends, yen, *more in discounts:
        child = more[0] if more else transfer.CHILD_DISCOUNT
        yield names(a_ends), stop, names(b_ends), yen, child


def transfers() -> list[str]:
    lines = [
        "## 会社の乗り継ぎ",
        "",
        "駅の組は「前の会社の駅/後の会社の駅」。同じ名前なら1つだけ書く。",
        "",
        "### 乗り継げる駅",
        *table(
            ("会社", "駅の組"),
            (
                (
                    f"{NAMES[first]} と {NAMES[second]}",
                    "、".join(a if a == b else f"{a}/{b}" for a, b in connections),
                )
                for _, first, second, connections in transfer.KINDS
            ),
        ),
        "### 乗継割引",
        "",
        "前の会社の列の駅と、後の会社の列の駅の間を、接続駅(前の会社の駅名)で乗り継ぐときに引く額。",
        "",
    ]
    for (first, second), (article, discounts) in transfer.DISCOUNT_TABLES.items():
        lines += [
            f"#### {NAMES[first]} と {NAMES[second]}({article})",
            *table(
                (f"{NAMES[first]}の駅", "接続駅", f"{NAMES[second]}の駅", "大人", "小児"),
                rows_of(first, second, discounts),
            ),
        ]
    lines += [
        "### 同じ会社に2回乗る組(TWICE)",
        "",
        "(2回乗る会社, 間の会社): "
        + "、".join(sorted(f"({NAMES[a]}, {NAMES[b]})" for a, b in two_transfers.TWICE)),
        "",
        "## 改札を出る乗り換えの制限",
        "",
        "空白で区切った駅や線は、どれでも当てはまる。片方の列の線から、もう片方の列の線への乗り換えが対象で、向きは問わない。",
        "",
    ]
    for company, gates in ((metro, waypoints.METRO_GATES), (toei, waypoints.TOEI_GATES)):
        lines += [f"### {NAMES[company]}", *table(("駅", "線", "線"), gates)]
    lines += [
        "## 名前が同じで場所が違う駅",
        *table(
            ("呼び名", "駅名", "会社"),
            ((name, station, "、".join(NAMES[c] for c in owners)) for name, (station, owners) in PLACES.items()),
        ),
    ]
    return lines


def render() -> str:
    head = [
        "# 計算仕様書の表",
        "",
        "[計算仕様書](calculation.md) で使う表です。`python3 -m railfare.spec_tables` でプログラムの値から作るので、手で直さないでください。",
        "",
    ]
    text = "\n".join([*head, *jr_lines(), *jr(), *others(), *transfers()])
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return text.rstrip() + "\n"


if __name__ == "__main__":
    PATH.write_text(render(), encoding="utf-8")
    print(PATH)
