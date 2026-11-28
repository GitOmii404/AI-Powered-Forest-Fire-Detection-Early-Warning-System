from app.services.fuzzy_engine import evaluate_fuzzy_risk, triangular_membership


def test_triangular_membership_bounds():
    # Test membership function at different points on triangle (20, 28, 35)
    # 1. Below left bound (x <= a) -> Should be 0
    assert triangular_membership(15.0, 20.0, 28.0, 35.0) == 0.0
    # 2. Above right bound (x >= c) -> Should be 0
    assert triangular_membership(40.0, 20.0, 28.0, 35.0) == 0.0
    # 3. Exactly at the peak (x == b) -> Should be 1.0
    assert triangular_membership(28.0, 20.0, 28.0, 35.0) == 1.0
    # 4. On left slope (a < x < b) -> (24 - 20) / (28 - 20) = 4 / 8 = 0.5
    assert triangular_membership(24.0, 20.0, 28.0, 35.0) == 0.5
    # 5. On right slope (b < x < c) -> (35 - 31.5) / (35 - 28) = 3.5 / 7 = 0.5
    assert triangular_membership(31.5, 20.0, 28.0, 35.0) == 0.5

def test_evaluate_fuzzy_risk_low():
    # Humid (80%), cool (15°C), clean air (5 ppm smoke), calm wind (5 km/h)
    risk, conf = evaluate_fuzzy_risk(
        temperature=15.0,
        humidity=80.0,
        smoke_ppm=5.0,
        wind_speed=5.0
    )
    assert risk == "Low"
    assert conf > 0.5

def test_evaluate_fuzzy_risk_medium():
    # Warm (28°C), normal humidity (45%), low smoke (10 ppm), moderate wind (22 km/h)
    risk, conf = evaluate_fuzzy_risk(
        temperature=28.0,
        humidity=45.0,
        smoke_ppm=10.0,
        wind_speed=22.0
    )
    assert risk == "Medium"
    assert conf > 0.5

def test_evaluate_fuzzy_risk_high():
    # Hot (38°C), dry (20%), smoky (150 ppm), windy (45 km/h)
    risk, conf = evaluate_fuzzy_risk(
        temperature=38.0,
        humidity=20.0,
        smoke_ppm=150.0,
        wind_speed=45.0
    )
    assert risk == "High"
    assert conf > 0.5

def test_evaluate_fuzzy_risk_extreme():
    # Active fire environment: extremely hot (50°C), extremely dry (5%), dense smoke (500 ppm), high wind (70 km/h)
    risk, conf = evaluate_fuzzy_risk(
        temperature=50.0,
        humidity=5.0,
        smoke_ppm=500.0,
        wind_speed=70.0
    )
    assert risk == "Extreme"
    assert conf > 0.5
