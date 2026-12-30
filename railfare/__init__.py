"""旅客営業規則の条文に沿って運賃を計算する(非公式・学習目的)。"""

from .companies import company_fares
from .fare import Fare, Step, adult_fare, station_fare, station_fares

__all__ = ["Fare", "Step", "adult_fare", "company_fares", "station_fare", "station_fares"]
