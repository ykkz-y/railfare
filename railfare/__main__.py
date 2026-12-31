"""使い方:
  python3 -m railfare 川越 南浦和   駅名から計算する(使える駅は README を参照)
  python3 -m railfare 16.1          JR東日本の営業キロから計算する(幹線だけに乗る場合)
"""

import sys

from .companies import fares_with_walks, place_note
from .fare import Fare, adult_fare


def show(fare: Fare, others: list[Fare]) -> None:
    for step in fare.steps:
        print(f"{step.article}: {step.text}")
    if others:
        if fare.company == Fare.company:
            print(f"第157条第2項: 近郊区間なので安い経路を選べる({fare.via})")
        else:
            print(f"いちばん安い乗り継ぎ: {fare.via}")
        for other in others:
            print(f"  ほかの経路: {other.via} {other.yen} 円")
    print(f"大人普通旅客運賃: {fare.yen} 円")
    print(f"小児普通旅客運賃: {fare.child_yen} 円({fare.child_rule})")
    if fare.student_yen:
        print(
            f"学生割引の大人運賃: {fare.student_yen} 円"
            "(第28条・第92条・第74条の2: 100 km を超えるので2割引、10円未満切り捨て)"
        )


def main() -> int:
    args = sys.argv[1:]
    if len(args) not in (1, 2):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        fares = [adult_fare(args[0])] if len(args) == 1 else fares_with_walks(*args)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    if len(args) == 2 and (note := place_note(*args)):
        print(f"注意: {note}")
    for company in dict.fromkeys(fare.company for fare in fares):
        fare, *others = [fare for fare in fares if fare.company == company]
        print(f"[{company}] 根拠は{fare.rulebook}")
        show(fare, others)
    return 0


sys.exit(main())
