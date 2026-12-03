import io

from conftest import image_bytes


def post_image(client, data):
    return client.post("/api/predict", data={"image": (io.BytesIO(data), "food.jpg")},
                       content_type="multipart/form-data")


def test_predict_returns_nutrition(app_with_model):
    client = app_with_model.test_client()
    res = post_image(client, image_bytes((230, 30, 30)))
    body = res.get_json()
    assert res.status_code == 200, body
    top = body["predictions"][0]
    assert top["key"] == "pizza"
    assert top["nutrition"]["kcal"] == 570
    assert body["low_confidence"] is False
    assert abs(sum(p["confidence"] for p in body["predictions"]) - 1) < 1e-3


def test_unknown_label_has_no_nutrition(app_with_model):
    body = post_image(app_with_model.test_client(), image_bytes((20, 230, 20), fmt="PNG")).get_json()
    assert body["predictions"][0]["key"] == "mystery_dish"
    assert body["predictions"][0]["nutrition"] is None


def test_bad_upload(app_with_model):
    client = app_with_model.test_client()
    assert post_image(client, b"not an image").status_code == 400
    assert client.post("/api/predict").status_code == 400


def test_preprocess_shape_and_tall_images(app_with_model):
    from PIL import Image
    clf = app_with_model.extensions["classifier"]
    assert clf.available
    x = clf.preprocess(Image.new("RGB", (300, 1200), "white"))
    assert x.shape == (1, 3, 224, 224) and x.dtype.name == "float32"
