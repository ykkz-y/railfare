"""使い方:
  python3 -m railfare 川越 南浦和   駅名から計算する(使える駅は README を参照)
  python3 -m railfare 16.1          営業キロから計算する(幹線だけに乗る場合)
"""

import sys

from .fare import adult_fare, station_fares


def main() -> int:
    args = sys.argv[1:]
    if len(args) not in (1, 2):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        fares = [adult_fare(args[0])] if len(args) == 1 else station_fares(*args)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    fare, *others = fares
    for step in fare.steps:
        print(f"{step.article}: {step.text}")
    if others:
        print(f"第157条第2項: 近郊区間なので安い経路を選べる({fare.via})")
        for other in others:
            print(f"  ほかの経路: {other.via} {other.yen} 円")
    print(f"大人普通旅客運賃: {fare.yen} 円")
    print(f"小児普通旅客運賃: {fare.child_yen} 円(第74条第1項: 大人の半額、10円未満切り捨て)")
    if fare.student_yen:
        print(
            f"学生割引の大人運賃: {fare.student_yen} 円"
            "(第28条・第92条・第74条の2: 100 km を超えるので2割引、10円未満切り捨て)"
        )
    return 0


sys.exit(main())
