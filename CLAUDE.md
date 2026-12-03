# Project notes for Claude

Health tracker with photo-based calorie tracking: a Flask web app (`healthtracker/`), a training notebook
(`notebooks/train_food_classifier.ipynb`) that exports an ONNX food classifier to `models/`, and a nutrition
database (`data/nutrition.json`, keys = classifier labels).

- Run the app: `python run.py` · tests: `pytest` (requirements in `requirements*.txt`)
- **Pending work is planned in `NEXT_STEPS.md`** (train the real model, then build the Android app).
  Read it before starting.
