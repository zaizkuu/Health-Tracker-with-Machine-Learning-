"""Health calculations: BMI, BMR, TDEE, daily calorie / macro / water targets."""
from __future__ import annotations

from dataclasses import dataclass

ACTIVITY_LEVELS = {
    "sedentary": (1.2, "Sedentary (little or no exercise)"),
    "light": (1.375, "Lightly active (1-3 days/week)"),
    "moderate": (1.55, "Moderately active (3-5 days/week)"),
    "active": (1.725, "Very active (6-7 days/week)"),
    "very_active": (1.9, "Extra active (physical job + training)"),
}

GOALS = {
    "lose": (-500, "Lose weight (~0.5 kg / week)"),
    "maintain": (0, "Maintain weight"),
    "gain": (300, "Gain weight (lean bulk)"),
}

# Share of calories from each macro (protein, carbs, fat).
MACRO_SPLIT = {"protein": 0.25, "carbs": 0.45, "fat": 0.30}
KCAL_PER_GRAM = {"protein": 4, "carbs": 4, "fat": 9}


@dataclass
class Targets:
    bmi: float | None
    bmi_category: str | None
    bmr: int | None
    tdee: int | None
    calories: int
    protein_g: int
    carbs_g: int
    fat_g: int
    water_ml: int


def bmi(weight_kg: float, height_cm: float) -> float:
    m = height_cm / 100
    return round(weight_kg / (m * m), 1)


def bmi_category(value: float) -> str:
    if value < 18.5:
        return "Underweight"
    if value < 25:
        return "Healthy"
    if value < 30:
        return "Overweight"
    return "Obese"


def bmr_mifflin_st_jeor(sex: str, weight_kg: float, height_cm: float, age: int) -> float:
    """Basal metabolic rate (kcal/day) using the Mifflin-St Jeor equation."""
    base = 10 * weight_kg + 6.25 * height_cm - 5 * age
    return base + 5 if sex == "male" else base - 161


def compute_targets(profile: dict | None) -> Targets:
    """Derive daily targets from a profile dict. Falls back to 2000 kcal if incomplete."""
    p = profile or {}
    weight, height, age, sex = p.get("weight_kg"), p.get("height_cm"), p.get("age"), p.get("sex")
    complete = all([weight, height, age, sex])

    bmi_v = bmi(weight, height) if weight and height else None
    bmr_v = tdee_v = None
    if complete:
        bmr_v = bmr_mifflin_st_jeor(sex, weight, height, age)
        factor = ACTIVITY_LEVELS.get(p.get("activity") or "sedentary", ACTIVITY_LEVELS["sedentary"])[0]
        tdee_v = bmr_v * factor
        adjust = GOALS.get(p.get("goal") or "maintain", GOALS["maintain"])[0]
        floor = 1500 if sex == "male" else 1200  # don't recommend very-low-calorie diets
        calories = max(tdee_v + adjust, floor)
    else:
        calories = 2000

    if p.get("calorie_override"):
        calories = p["calorie_override"]

    macros = {k: round(calories * share / KCAL_PER_GRAM[k]) for k, share in MACRO_SPLIT.items()}
    water = round((weight or 60) * 35 / 50) * 50  # ~35 ml per kg, rounded to 50 ml

    return Targets(
        bmi=bmi_v,
        bmi_category=bmi_category(bmi_v) if bmi_v else None,
        bmr=round(bmr_v) if bmr_v else None,
        tdee=round(tdee_v) if tdee_v else None,
        calories=round(calories),
        protein_g=macros["protein"],
        carbs_g=macros["carbs"],
        fat_g=macros["fat"],
        water_ml=water,
    )
