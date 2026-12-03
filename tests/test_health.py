from healthtracker.health import bmi, bmi_category, bmr_mifflin_st_jeor, compute_targets


def test_bmi():
    assert bmi(70, 175) == 22.9
    assert bmi_category(22.9) == "Healthy"
    assert bmi_category(31) == "Obese"


def test_bmr_mifflin():
    assert bmr_mifflin_st_jeor("male", 70, 175, 30) == 1648.75
    assert bmr_mifflin_st_jeor("female", 60, 165, 30) == 1320.25


def test_targets_from_profile():
    t = compute_targets({"sex": "male", "weight_kg": 70, "height_cm": 175, "age": 30,
                         "activity": "moderate", "goal": "lose"})
    assert t.bmr == 1649
    assert t.tdee == round(1648.75 * 1.55)
    assert t.calories == round(1648.75 * 1.55 - 500)
    assert t.water_ml == 2450


def test_targets_floor_and_defaults():
    small = compute_targets({"sex": "female", "weight_kg": 40, "height_cm": 150, "age": 70,
                             "activity": "sedentary", "goal": "lose"})
    assert small.calories == 1200  # never recommend below the safety floor
    assert compute_targets(None).calories == 2000
    assert compute_targets({"calorie_override": 1800}).calories == 1800
