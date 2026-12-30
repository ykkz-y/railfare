"""使い方: python3 -m railfare 12.3"""

import sys

from .fare import adult_fare


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        fare = adult_fare(sys.argv[1])
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    for step in fare.steps:
        print(f"{step.article}: {step.text}")
    print(f"大人普通旅客運賃: {fare.yen} 円")
    return 0


sys.exit(main())
