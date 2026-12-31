"""分岐駅を通り過ぎて戻る乗り方(区間外乗車)の特例。JR東日本の線だけ。

枝分かれする2つの線をまたいで乗るとき、列車の都合で分岐駅の先まで行って折り返しても、
その間で改札を出なければ、行き過ぎた分の運賃はかからない。

- 旅客営業規則 第160条の2: 決められた区間では、どの列車でもよい。
- 旅客営業規則 第160条の4: 分岐駅を通過する列車に乗るときだけ。

扱っている駅の範囲にある区間だけを入れている。羽沢横浜国大・大川・新前橋・宝積寺で
枝分かれする線はまだ扱っていないので、そこが関わる区間は入れていない。東京メトロ・都営・私鉄の規則には、同じ決まりは
見当たらない。
"""

from collections.abc import Callable
from dataclasses import dataclass
from functools import cache

from .lines import Section
from .routes import LINE

Side = tuple[str, ...]  # 分岐駅から離れる向きに並べた駅。きっぷの端が分岐駅なら空


@dataclass(frozen=True)
class Turn:
    article: str
    junction: str  # 分岐駅
    line: str  # 行き過ぎて戻る線
    ends: tuple[str, ...]  # 折り返せる駅。分岐駅に近い順
    sides: tuple[tuple[str | None, str], ...]  # 分岐駅の両隣の駅。None は、きっぷの端が分岐駅
    allowed: Callable[[Side, Side], bool] = lambda one, two: True  # sides の順の両側で決まる条件
    passing: bool = False  # 分岐駅を通過する列車に乗るときだけ

    def beyond(self, end: str) -> tuple[str, ...]:
        """分岐駅の先、end まで。"""
        return Section(LINE[self.line], self.junction, end).path[1:]


def to_oku(_: Side, two: Side) -> bool:
    return two[-1] == "尾久"


def to_hinkaku(_: Side, two: Side) -> bool:
    """新川崎・西大井・武蔵小杉か、武蔵小杉から南武線に乗った先。"""
    if two[-1] in ("新川崎", "西大井", "武蔵小杉"):
        return True
    return "武蔵小杉" in two and two[two.index("武蔵小杉") + 1] in ("武蔵中原", "向河原")


BRANCH_RULE, PASSING_RULE = "第160条の2", "第160条の4"
TURNS = (
    # 第160条の2 第1号
    Turn(BRANCH_RULE, "日暮里", "東北本線", ("上野", "東京"), (("西日暮里", "三河島"),)),
    # 第2号
    Turn(
        BRANCH_RULE,
        "日暮里",
        "東北本線",
        ("上野",),
        ((None, "尾久"), ("西日暮里", "尾久"), ("三河島", "尾久")),
        to_oku,
    ),
    Turn(BRANCH_RULE, "鶯谷", "東北本線", ("上野",), ((None, "日暮里"),), to_oku),
    # 第3号
    Turn(BRANCH_RULE, "品川", "山手線", ("大崎",), ((None, "西大井"), ("高輪ゲートウェイ", "西大井"))),
    # 第7号
    Turn(BRANCH_RULE, "鶴見", "東海道本線", ("横浜",), ((None, "新川崎"), ("川崎", "新川崎")), to_hinkaku),
    Turn(BRANCH_RULE, "新子安", "東海道本線", ("横浜",), ((None, "鶴見"),), to_hinkaku),
    Turn(BRANCH_RULE, "東神奈川", "東海道本線", ("横浜",), ((None, "新子安"), ("大口", "新子安")), to_hinkaku),
    # 第160条の4
    Turn(PASSING_RULE, "神田", "東北本線", ("東京",), (("秋葉原", "御茶ノ水"),), passing=True),
    Turn(PASSING_RULE, "代々木", "山手線", ("新宿",), (("原宿", "千駄ケ谷"),), passing=True),
    Turn(PASSING_RULE, "倉賀野", "高崎線", ("高崎",), (("新町", "北藤岡"),), passing=True),
    Turn(PASSING_RULE, "東神奈川", "東海道本線", ("横浜",), (("新子安", "大口"),), passing=True),
)
BEYOND = frozenset(station for turn in TURNS for station in turn.beyond(turn.ends[-1]))


@dataclass(frozen=True)
class Plan:
    """points のうち、行き過ぎた先の駅を除いて、分岐駅の両隣を通るようにした経路の指定。"""

    turn: Turn
    end: str  # 折り返す駅
    points: tuple[str, ...]

    def fits(self, stations: tuple[str, ...]) -> bool:
        """行き過ぎた分を除いた経路の駅 stations が、特例の条件に合うか。"""
        turn = self.turn
        i = stations.index(turn.junction)
        if set(turn.beyond(self.end)) & set(stations):
            return False
        before, after = stations[:i][::-1], stations[i + 1 :]
        return any(
            (one[0] if one else None, two[0] if two else None) in turn.sides and turn.allowed(one, two)
            for one, two in ((before, after), (after, before))
        )


@cache
def plans(points: tuple[str, ...]) -> tuple[Plan, ...]:
    """points を順に通るのに、行き過ぎて戻る特例を使えるかもしれない経路の指定。"""
    if len(points) == 2 or BEYOND.isdisjoint(points[1:-1]):
        return ()
    return tuple(plan for turn in TURNS for plan in turn_plans(turn, points))


def turn_plans(turn: Turn, points: tuple[str, ...]) -> list[Plan]:
    for end in turn.ends:
        beyond = turn.beyond(end)
        inside = [k for k, station in enumerate(points) if station in beyond]
        there_and_back = iter((*beyond, *beyond[-2::-1]))
        if not inside or not all(points[k] in there_and_back for k in inside):
            continue
        first, last = inside[0], inside[-1]
        if first == 0 or last == len(points) - 1 or len(inside) != last - first + 1:
            return []
        head, tail = points[:first], points[last + 1 :]
        if turn.junction in head[1:] + tail[:-1] and turn.passing:
            return []  # 分岐駅を通過する列車に乗るとき、と合わない
        if len(head) > 1 and head[-1] == turn.junction:
            head = head[:-1]
        if len(tail) > 1 and tail[0] == turn.junction:
            tail = tail[1:]
        found = []
        for one, two in {*turn.sides, *(side[::-1] for side in turn.sides)}:
            before, after = joined(head[::-1], one, turn.junction), joined(tail, two, turn.junction)
            if before is not None and after is not None:
                found.append(Plan(turn, end, (*before[::-1], turn.junction, *after)))
        return sorted(found, key=lambda plan: plan.points)
    return []


def joined(side: Side, neighbor: str | None, junction: str) -> Side | None:
    """分岐駅の片側の指定に、隣の駅を加える。合わなければ None。side は分岐駅に近い順。"""
    if neighbor is None:
        return () if side == (junction,) else None
    if junction in side or neighbor in side[1:]:
        return None
    return side if side[0] == neighbor else (neighbor, *side)
