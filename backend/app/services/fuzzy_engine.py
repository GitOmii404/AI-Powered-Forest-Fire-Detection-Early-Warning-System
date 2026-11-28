"""
Fuzzy Risk Engine

This module implements a Fuzzy Inference System (FIS) utilizing triangular membership functions
to evaluate forest fire danger levels ("Low", "Medium", "High", "Extreme") based on four inputs:
Temperature, Humidity, Smoke density, and Wind Speed.

Linguistic variables are mapped using manual triangular membership functions:
- Low, Medium, High, Extreme danger profiles for each sensor metric.
- Relative humidity is inverted (lower humidity maps to higher risk levels like Extreme).
- Defuzzification is handled via weighted membership aggregation.
"""

from app.core.config import settings


def triangular_membership(x: float, a: float, b: float, c: float) -> float:
    """
    Computes the triangular fuzzy membership value for input x.
    
    Args:
        x (float): Input value.
        a (float): Left boundary.
        b (float): Triangular peak (where membership = 1.0).
        c (float): Right boundary.
        
    Returns:
        float: Membership degree in the range [0.0, 1.0].
    """
    if x <= a or x >= c:
        return 0.0
    if a < x < b:
        return (x - a) / (b - a) if b > a else 1.0
    if b < x < c:
        return (c - x) / (c - b) if c > b else 1.0
    if x == b:
        return 1.0
    return 0.0

def evaluate_fuzzy_risk(temperature: float, humidity: float, smoke_ppm: float, wind_speed: float) -> tuple[str, float]:
    """
    Evaluates forest fire risk based on fuzzy logic with triangular membership functions.
    
    Args:
        temperature (float): Temperature in Celsius.
        humidity (float): Relative humidity percentage.
        smoke_ppm (float): Smoke density in ppm.
        wind_speed (float): Wind speed in km/h.
        
    Returns:
        tuple[str, float]: (Risk Level ["Low", "Medium", "High", "Extreme"], Confidence Score [0.0 - 1.0])
    """
    # 1. Compute Temperature memberships
    t_low = triangular_membership(temperature, *settings.FUZZY_TEMP_LOW)
    t_med = triangular_membership(temperature, *settings.FUZZY_TEMP_MEDIUM)
    t_high = triangular_membership(temperature, *settings.FUZZY_TEMP_HIGH)
    t_ext = triangular_membership(temperature, *settings.FUZZY_TEMP_EXTREME)

    # 2. Compute Humidity memberships (lower humidity = higher risk)
    h_ext = triangular_membership(humidity, *settings.FUZZY_HUM_EXTREME)
    h_high = triangular_membership(humidity, *settings.FUZZY_HUM_HIGH)
    h_med = triangular_membership(humidity, *settings.FUZZY_HUM_MEDIUM)
    h_low = triangular_membership(humidity, *settings.FUZZY_HUM_LOW)

    # 3. Compute Smoke memberships
    s_low = triangular_membership(smoke_ppm, *settings.FUZZY_SMOKE_LOW)
    s_med = triangular_membership(smoke_ppm, *settings.FUZZY_SMOKE_MEDIUM)
    s_high = triangular_membership(smoke_ppm, *settings.FUZZY_SMOKE_HIGH)
    s_ext = triangular_membership(smoke_ppm, *settings.FUZZY_SMOKE_EXTREME)

    # 4. Compute Wind Speed memberships
    w_low = triangular_membership(wind_speed, *settings.FUZZY_WIND_LOW)
    w_med = triangular_membership(wind_speed, *settings.FUZZY_WIND_MEDIUM)
    w_high = triangular_membership(wind_speed, *settings.FUZZY_WIND_HIGH)
    w_ext = triangular_membership(wind_speed, *settings.FUZZY_WIND_EXTREME)

    # 5. Aggregate membership values for each risk level using configured weights
    u_low = (
        settings.FUZZY_WEIGHT_TEMP * t_low +
        settings.FUZZY_WEIGHT_HUMIDITY * h_low +
        settings.FUZZY_WEIGHT_SMOKE * s_low +
        settings.FUZZY_WEIGHT_WIND * w_low
    )

    u_med = (
        settings.FUZZY_WEIGHT_TEMP * t_med +
        settings.FUZZY_WEIGHT_HUMIDITY * h_med +
        settings.FUZZY_WEIGHT_SMOKE * s_med +
        settings.FUZZY_WEIGHT_WIND * w_med
    )

    u_high = (
        settings.FUZZY_WEIGHT_TEMP * t_high +
        settings.FUZZY_WEIGHT_HUMIDITY * h_high +
        settings.FUZZY_WEIGHT_SMOKE * s_high +
        settings.FUZZY_WEIGHT_WIND * w_high
    )

    u_ext = (
        settings.FUZZY_WEIGHT_TEMP * t_ext +
        settings.FUZZY_WEIGHT_HUMIDITY * h_ext +
        settings.FUZZY_WEIGHT_SMOKE * s_ext +
        settings.FUZZY_WEIGHT_WIND * w_ext
    )

    risks = {
        "Low": u_low,
        "Medium": u_med,
        "High": u_high,
        "Extreme": u_ext
    }

    # 6. Determine the winning risk level
    winning_level = max(risks, key=risks.get)
    confidence = risks[winning_level]

    # Fallback to Low danger if all membership metrics result in 0.0
    if sum(risks.values()) == 0.0:
        return "Low", 0.0

    return winning_level, round(confidence, 4)
