from __future__ import annotations

from datetime import date, datetime, timedelta

from flask import (Blueprint, abort, current_app, flash, jsonify, redirect, render_template,
                   request, url_for)

from . import db
from .classifier import ModelNotAvailable
from .health import ACTIVITY_LEVELS, GOALS, compute_targets
from .nutrition import NutritionDB

bp = Blueprint("main", __name__)

MEALS = ["breakfast", "lunch", "dinner", "snack"]


# ---- helpers -----------------------------------------------------------------

def nutrition() -> NutritionDB:
    return current_app.extensions["nutrition"]


def classifier():
    return current_app.extensions["classifier"]


def parse_day(value: str | None) -> str:
    try:
        return date.fromisoformat(value).isoformat() if value else date.today().isoformat()
    except ValueError:
        return date.today().isoformat()


def to_float(value, default=None):
    try:
        return float(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default


def to_int(value, default=None):
    f = to_float(value)
    return round(f) if f is not None else default


def default_meal(now: datetime | None = None) -> str:
    h = (now or datetime.now()).hour
    if h < 11:
        return "breakfast"
    if h < 16:
        return "lunch"
    if h < 21:
        return "dinner"
    return "snack"


@bp.app_context_processor
def inject_globals():
    return {"today": date.today().isoformat(), "meals": MEALS}


# ---- pages -------------------------------------------------------------------

@bp.get("/")
def dashboard():
    day = parse_day(request.args.get("day"))
    profile = db.get_profile()
    targets = compute_targets(profile)
    foods = db.foods_for_day(day)
    metrics = db.get_metrics(day)

    totals = {k: sum(f[k] for f in foods) for k in ("kcal", "protein_g", "carbs_g", "fat_g")}
    exercise = metrics.get("exercise_kcal") or 0
    budget = targets.calories + exercise
    by_meal = {m: [f for f in foods if f["meal"] == m] for m in MEALS}

    d = date.fromisoformat(day)
    return render_template(
        "dashboard.html", day=day, profile=profile, targets=targets, totals=totals,
        budget=budget, remaining=budget - totals["kcal"], exercise=exercise,
        by_meal=by_meal, metrics=metrics,
        prev_day=(d - timedelta(days=1)).isoformat(),
        next_day=(d + timedelta(days=1)).isoformat(),
    )


@bp.route("/profile", methods=["GET", "POST"])
def profile():
    if request.method == "POST":
        f = request.form
        data = {
            "name": f.get("name", "").strip() or None,
            "sex": f.get("sex") if f.get("sex") in ("male", "female") else None,
            "age": to_int(f.get("age")),
            "height_cm": to_float(f.get("height_cm")),
            "weight_kg": to_float(f.get("weight_kg")),
            "activity": f.get("activity") if f.get("activity") in ACTIVITY_LEVELS else "sedentary",
            "goal": f.get("goal") if f.get("goal") in GOALS else "maintain",
            "calorie_override": to_int(f.get("calorie_override")),
        }
        db.save_profile(data)
        if data["weight_kg"]:
            db.save_metrics(date.today().isoformat(), {"weight_kg": data["weight_kg"]})
        flash("Profile saved.")
        return redirect(url_for("main.profile"))
    p = db.get_profile() or {}
    return render_template("profile.html", p=p, targets=compute_targets(p),
                           activity_levels=ACTIVITY_LEVELS, goals=GOALS)


@bp.get("/scan")
def scan():
    clf = classifier()
    return render_template("scan.html", model_ready=clf.available, model_error=clf.error,
                           day=parse_day(request.args.get("day")), meal=default_meal())


@bp.get("/add")
def add_manual():
    return render_template("add.html", day=parse_day(request.args.get("day")),
                           meal=request.args.get("meal") or default_meal())


@bp.get("/history")
def history():
    n = 30 if request.args.get("range") == "30" else 7
    end = date.today()
    start = end - timedelta(days=n - 1)
    totals = db.daily_totals(start.isoformat(), end.isoformat())
    metrics = db.metrics_range(start.isoformat(), end.isoformat())
    target = compute_targets(db.get_profile()).calories

    days = []
    for i in range(n):
        d = (start + timedelta(days=i)).isoformat()
        t, m = totals.get(d, {}), metrics.get(d, {})
        days.append({
            "day": d,
            "kcal": t.get("kcal") or 0,
            "protein_g": round(t.get("protein_g") or 0),
            "carbs_g": round(t.get("carbs_g") or 0),
            "fat_g": round(t.get("fat_g") or 0),
            "weight_kg": m.get("weight_kg"),
            "water_ml": m.get("water_ml") or 0,
            "steps": m.get("steps"),
            "sleep_hours": m.get("sleep_hours"),
        })
    logged = [d for d in days if d["kcal"]]
    avg = round(sum(d["kcal"] for d in logged) / len(logged)) if logged else None
    return render_template("history.html", days=days, n=n, target=target, avg_kcal=avg)


# ---- actions -----------------------------------------------------------------

@bp.post("/log/food")
def log_food():
    f = request.form
    day = parse_day(f.get("day"))
    meal = f.get("meal") if f.get("meal") in MEALS else default_meal()
    servings = to_float(f.get("servings"), 1.0)
    if servings is None or servings <= 0 or servings > 50:
        flash("Servings must be between 0 and 50.", "error")
        return redirect(request.referrer or url_for("main.dashboard"))

    food = nutrition().get(f.get("food_key", ""))
    if food:
        # Known food: compute nutrition server-side from the database.
        entry = {"food_key": food["key"], "name": food["name"], **NutritionDB.scale(food, servings)}
    else:
        name = (f.get("name") or "").strip()
        kcal = to_float(f.get("kcal"))
        if not name or kcal is None or kcal < 0:
            flash("Custom foods need a name and calories per serving.", "error")
            return redirect(request.referrer or url_for("main.dashboard"))
        per_serving = {"kcal": kcal, "protein_g": to_float(f.get("protein_g"), 0),
                       "carbs_g": to_float(f.get("carbs_g"), 0), "fat_g": to_float(f.get("fat_g"), 0)}
        entry = {"food_key": None, "name": name, **NutritionDB.scale(per_serving, servings)}

    source = f.get("source") if f.get("source") in ("photo", "search", "custom") else "custom"
    entry.update(day=day, meal=meal, servings=servings, source=source,
                 confidence=to_float(f.get("confidence")) if source == "photo" else None)
    db.add_food(entry)
    flash(f"Added {entry['name']} ({entry['kcal']} kcal) to {meal}.")
    return redirect(url_for("main.dashboard", day=day))


@bp.post("/log/food/<int:entry_id>/delete")
def delete_food(entry_id: int):
    db.delete_food(entry_id)
    return redirect(request.referrer or url_for("main.dashboard"))


@bp.post("/log/metrics")
def log_metrics():
    f = request.form
    day = parse_day(f.get("day"))
    values = {
        "weight_kg": to_float(f.get("weight_kg")),
        "steps": to_int(f.get("steps")),
        "sleep_hours": to_float(f.get("sleep_hours")),
        "exercise_kcal": to_int(f.get("exercise_kcal")),
    }
    db.save_metrics(day, values)
    # Keep the profile weight current so calorie targets follow your progress.
    p = db.get_profile()
    if values["weight_kg"] and p and day == date.today().isoformat():
        p["weight_kg"] = values["weight_kg"]
        db.save_profile(p)
    flash("Health metrics saved.")
    return redirect(url_for("main.dashboard", day=day))


@bp.post("/log/water")
def log_water():
    day = parse_day(request.form.get("day"))
    db.add_water(day, to_int(request.form.get("ml"), 0))
    return redirect(url_for("main.dashboard", day=day))


# ---- JSON API ----------------------------------------------------------------

@bp.post("/api/predict")
def api_predict():
    """Classify a food photo and return the top predictions with their nutrition."""
    file = request.files.get("image")
    if not file or not file.filename:
        return jsonify(error="No image uploaded."), 400
    try:
        preds = classifier().predict(file.read(), top_k=3)
    except ModelNotAvailable as exc:
        return jsonify(error=str(exc), model_ready=False), 503
    except Exception:
        return jsonify(error="Could not read that image. Try a JPEG or PNG photo."), 400

    results = []
    for label, prob in preds:
        food = nutrition().get(label)
        results.append({
            "key": label,
            "name": food["name"] if food else label.replace("_", " ").capitalize(),
            "confidence": round(prob, 4),
            "nutrition": food,  # None if the label isn't in nutrition.json
        })
    low = not results or results[0]["confidence"] < current_app.config["LOW_CONFIDENCE"]
    return jsonify(model_ready=True, predictions=results, low_confidence=low)


@bp.get("/api/foods")
def api_foods():
    return jsonify(foods=nutrition().search(request.args.get("q", "")))


@bp.get("/api/foods/<key>")
def api_food(key: str):
    food = nutrition().get(key)
    if not food:
        abort(404)
    return jsonify(food)
