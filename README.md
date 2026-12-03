# 🥗 Health Tracker with Machine Learning

A personal health tracker with a **photo calorie tracker**: take a picture of your meal, a deep-learning model
trained in a Jupyter notebook recognises the dish, and the app logs its calories and macros.

## Features

- **📷 Scan food**: take a photo or upload one. The model shows its top 3 guesses with confidence, you pick the right one and
  set the portion (½×, 1×, 1½×, 2× or any amount), and it's logged with calories, protein, carbs and fat.
- **Calorie budget**: your daily target is calculated from your profile (Mifflin-St Jeor BMR × activity level ± your goal).
  The dashboard shows Goal − Food + Exercise = Remaining, plus macro progress.
- **Manual logging**: search the food database, or add a custom food (e.g. home-cooked dishes) with your own values.
- **Health tracking**: weight, water intake, steps, sleep and exercise calories, with BMI.
- **History**: 7- and 30-day charts of calories and weight, plus a daily table.
- Works on a phone browser: the scan button opens the camera.

## How the calorie estimation works

```
photo ──► image classifier (EfficientNet, trained in the notebook) ──► "ramen" (87%)
                                                                          │
                     data/nutrition.json: ramen = 1 bowl ≈ 550 g ≈ 550 kcal ◄┘
                                                                          │
                           you confirm the dish + servings ──► 1.5 × 550 = 825 kcal logged
```

The model recognises **what** the dish is; calories come from a typical serving of that dish in `data/nutrition.json`.
A single photo can't reliably measure portion size or hidden ingredients like oil, so the app always lets you confirm
the dish and adjust the servings. Treat the numbers as good estimates, not lab measurements.

## Project layout

```
notebooks/train_food_classifier.ipynb   train + evaluate the model, export it to ONNX
models/                                 trained model files land here (food_classifier.onnx, labels.json, preprocess.json)
data/nutrition.json                     calories & macros per serving (101 Food-101 dishes + common staples)
healthtracker/                          Flask web app
  classifier.py                         runs the ONNX model (numpy + Pillow + onnxruntime, no PyTorch needed)
  health.py                             BMI, BMR, TDEE, calorie/macro/water targets
  nutrition.py                          nutrition lookup & search
  db.py                                 SQLite storage
  views.py                              pages + JSON API (/api/predict, /api/foods)
tests/                                  pytest suite
run.py                                  start the app
```

## Quick start

### 1. Run the app

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py                                          # open http://127.0.0.1:5000
```

Set up your **Profile** first to get a personal calorie target. Your data is stored in `instance/health.db`.

To use it from your phone on the same Wi-Fi: `python run.py --host 0.0.0.0`, then open `http://<your-computer-ip>:5000`
and tap **📷 Scan → Take photo**.

### 2. Train the food recognition model

Training needs a GPU. The easiest free option is **Google Colab**:

1. Upload `notebooks/train_food_classifier.ipynb` to [Colab](https://colab.research.google.com) and choose
   *Runtime → Change runtime type → T4 GPU*.
2. Optionally upload `data/nutrition.json` and set `NUTRITION_PATH` so the demo cell shows calories.
3. *Runtime → Run all*. It downloads Food-101 (~5 GB), trains for ~1–2 hours, and downloads `food_model.zip`.
4. Unzip it into this repo's `models/` folder and restart the app.

Locally with an NVIDIA GPU:

```bash
pip install -r requirements-train.txt
cd notebooks && jupyter notebook train_food_classifier.ipynb
```

The notebook writes straight to `../models/`.

**What the notebook does:** loads Food-101 (or your own photos), applies data augmentation, fine-tunes an
ImageNet-pre-trained EfficientNet-B0 in two phases (head only, then the whole network) with mixed precision, reports
top-1/top-3 accuracy, the hardest dishes and the most common mix-ups, runs a photo → dish → calories demo, then exports to ONNX
and checks the ONNX output matches PyTorch.

### Add your own dishes

Food-101 is mostly Western and Asian restaurant food. To recognise dishes you eat (e.g. chicken adobo, sinigang, pancit):

1. Collect photos in `notebooks/my_foods/<dish_name>/*.jpg` (100+ varied photos per dish is a good start).
2. In the notebook set `DATASET = "both"` (Food-101 + yours) or `"folder"` (yours only) and re-run it.
3. Add each new dish to `data/nutrition.json` with the same key as the folder name:
   ```json
   "chicken_adobo": {"name": "Chicken adobo", "serving": "1 cup with sauce", "grams": 240,
                     "kcal": 450, "protein_g": 35, "carbs_g": 8, "fat_g": 30, "source": "custom"}
   ```
   If a dish has no entry, the app still recognises it and asks you to type in the calories.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests build a tiny ONNX model on the fly, so they exercise the full photo → prediction → nutrition path without a
trained model.

## Notes

- Single-user app meant to run on your own computer. There are no accounts, so don't expose it to the internet as is.
- Nutrition values are approximate typical servings. Edit `data/nutrition.json` to match your portions.
- Calorie targets are general estimates, not medical advice.
