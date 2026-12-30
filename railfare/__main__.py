"""使い方:
  python3 -m railfare 川越 熊谷   駅名から計算する(川越線、高崎線の大宮〜神保原、八高線の金子〜丹荘)
  python3 -m railfare 16.1        営業キロから計算する(幹線だけに乗る場合)
"""

import sys

from .fare import adult_fare, station_fare


def main() -> int:
    args = sys.argv[1:]
    if len(args) not in (1, 2):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        fare = adult_fare(args[0]) if len(args) == 1 else station_fare(*args)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    for step in fare.steps:
        print(f"{step.article}: {step.text}")
    print(f"大人普通旅客運賃: {fare.yen} 円")
    return 0


sys.exit(main())
