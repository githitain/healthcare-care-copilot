from healthcare_care_copilot.geo.distance import haversine_km


def test_haversine_same_point():
    assert haversine_km(18.59, 73.74, 18.59, 73.74) == 0.0


def test_haversine_positive():
    d = haversine_km(18.5921, 73.7378, 18.5204, 73.8567)
    assert 5 < d < 25