from datetime import date

from conftest import image_bytes

TODAY = date.today().isoformat()


def test_pages_render(client):
    for url in ["/", "/profile", "/scan", "/add", "/history", "/history?range=30"]:
        assert client.get(url).status_code == 200, url


def test_scan_without_model_explains_training(client):
    html = client.get("/scan").get_data(as_text=True)
    assert "train_food_classifier.ipynb" in html
    res = client.post("/api/predict", data={"image": (__import__("io").BytesIO(image_bytes("red")), "a.jpg")})
    assert res.status_code == 503
    assert res.get_json()["model_ready"] is False


def test_profile_sets_targets(client):
    client.post("/profile", data={"name": "Sam", "sex": "male", "age": "30", "height_cm": "175",
                                  "weight_kg": "70", "activity": "moderate", "goal": "lose"})
    html = client.get("/").get_data(as_text=True)
    assert str(round(1648.75 * 1.55 - 500)) in html


def test_log_known_food_uses_server_side_nutrition(client):
    # A tampered kcal value must be ignored for foods in the database.
    client.post("/log/food", data={"day": TODAY, "meal": "lunch", "food_key": "pizza",
                                   "servings": "1.5", "kcal": "1", "source": "search"})
    html = client.get("/").get_data(as_text=True)
    assert "Pizza" in html and "855 kcal" in html  # 570 * 1.5


def test_log_custom_food_and_delete(client, app):
    client.post("/log/food", data={"day": TODAY, "meal": "dinner", "name": "Chicken adobo",
                                   "kcal": "450", "protein_g": "30", "servings": "2", "source": "custom"})
    with app.app_context():
        from healthtracker import db
        foods = db.foods_for_day(TODAY)
    assert foods[0]["kcal"] == 900 and foods[0]["protein_g"] == 60
    client.post(f"/log/food/{foods[0]['id']}/delete")
    with app.app_context():
        assert db.foods_for_day(TODAY) == []


def test_invalid_food_rejected(client, app):
    client.post("/log/food", data={"day": TODAY, "meal": "lunch", "name": "", "kcal": "100"})
    client.post("/log/food", data={"day": TODAY, "meal": "lunch", "food_key": "pizza", "servings": "-1"})
    with app.app_context():
        from healthtracker import db
        assert db.foods_for_day(TODAY) == []


def test_metrics_and_water(client, app):
    client.post("/log/metrics", data={"day": TODAY, "weight_kg": "71.5", "steps": "8000", "sleep_hours": "7.5"})
    client.post("/log/water", data={"day": TODAY, "ml": "250"})
    client.post("/log/water", data={"day": TODAY, "ml": "500"})
    client.post("/log/water", data={"day": TODAY, "ml": "-1000"})  # never below zero
    client.post("/log/water", data={"day": TODAY, "ml": "250"})
    with app.app_context():
        from healthtracker import db
        m = db.get_metrics(TODAY)
    assert (m["weight_kg"], m["steps"], m["sleep_hours"], m["water_ml"]) == (71.5, 8000, 7.5, 250)


def test_food_search(client):
    foods = client.get("/api/foods?q=ram").get_json()["foods"]
    assert foods[0]["key"] == "ramen"
    assert client.get("/api/foods?q=").get_json()["foods"] == []
    assert client.get("/api/foods/sushi").get_json()["kcal"] > 0
    assert client.get("/api/foods/nope").status_code == 404
