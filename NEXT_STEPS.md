# Next steps: train the food model and build the Android app

Instructions for the next work session, meant to run on the owner's laptop. Do the tasks in order:
the Android app needs the trained model from task 1.

## Where things stand

- `healthtracker/` is a working Flask web app: profile targets, dashboard, photo scan, manual food add,
  health metrics and history charts. `pytest` passes (16 tests).
- `notebooks/train_food_classifier.ipynb` trains a Food-101 classifier (EfficientNet-B0 fine-tune) and exports
  `models/food_classifier.onnx`, `models/labels.json` and `models/preprocess.json`. The whole notebook has been
  run end to end on a tiny synthetic dataset, but **no real model has been trained yet**.
- `data/nutrition.json` holds calories and macros per serving for the 101 Food-101 classes plus 16 staples.
  Keys must match the classifier's labels.

## Task 1: train the real model

1. **Check the hardware first** (`nvidia-smi`, `torch.cuda.is_available()`, `torch.backends.mps.is_available()`,
   CPU cores, free disk; the dataset needs ~5 GB).
2. **Get Food-101.** `torchvision.datasets.Food101(download=True)` pulls from data.vision.ee.ethz.ch. If that
   host is blocked or slow, use the Hugging Face copy `ethz/food101` (parquet files under `data/`, same 101
   classes, train split 75,750 images, validation split 25,250).
3. **Choose how to train:**
   - **NVIDIA GPU:** run the notebook as is (`DATASET = "food101"`). Expect about 1–2 hours.
   - **Apple Silicon:** the notebook supports `mps`. It will be slower; consider `ARCH = "mobilenet_v3_large"`
     or the frozen-backbone route below.
   - **CPU only:** don't fine-tune. Freeze a strong pre-trained backbone, extract features once, and train only
     a linear head on them. A good candidate is DINOv2 ViT-S/14 via timm
     (`timm.create_model("vit_small_patch14_dinov2.lvd142m", pretrained=True, img_size=224, num_classes=0)`).
     Its paper reports about 89% linear-probe accuracy on Food-101. Benchmark images/second before committing
     to a backbone. A subset (e.g. 250 training images per class) is fine if the full set is too slow, but
     evaluate on the full validation split or a large stratified subset.
     Combine backbone + head into one module before export so the ONNX takes raw normalised images.
4. **Export** to `models/` with the same three files and the same input contract the app expects:
   input `[N, 3, H, W]` float32 named `input`, output logits `[N, 101]`, and `preprocess.json` with
   `image_size`, `resize`, `mean`, `std` (resize shorter side → center crop → normalise).
   Check ONNX Runtime output matches PyTorch.
5. **Report** top-1 and top-3 accuracy on the held-out split, the hardest classes and common mix-ups.
   Don't claim accuracy numbers that weren't measured.
6. **Check it in the web app:** `python run.py`, then scan a few real food photos.
7. **If the backbone route was used,** update the notebook (or add a second notebook) so the training is
   reproducible, and update the README.

## Task 2: native Android app

Build `android/` as a native app in **Kotlin + Jetpack Compose (Material 3)** with the same features as the
web app, working fully offline.

- **On-device recognition** with ONNX Runtime Android (`com.microsoft.onnxruntime:onnxruntime-android`).
  Put the model, `labels.json`, `preprocess.json` and `nutrition.json` in assets, and use the same
  preprocessing as `healthtracker/classifier.py`, including EXIF rotation. Run inference off the main thread.
- **Model size:** a ViT-S model is ~85 MB in fp32. Try ONNX dynamic int8 quantisation, measure the accuracy
  drop on the validation set, and ship int8 only if the drop is small. Report both numbers.
- **Photos:** `ActivityResultContracts.TakePicture` (via a FileProvider URI) and `PickVisualMedia`, so no camera
  permission is needed.
- **Storage:** Room (or SQLite) with the same three tables as `healthtracker/db.py`: profile, food_log and
  daily_metrics.
- **Screens:** Today dashboard (Goal − Food + Exercise = Remaining, macro bars, meals, water buttons, weight,
  steps, sleep, exercise); Scan (top 3 guesses with confidence, low-confidence warning, servings chips
  0.5/1/1.5/2 plus a custom amount, meal picker, search fallback); Add food (search + custom food); History
  (7/30-day calorie bars with a target line, weight line); Profile with calculated targets.
- **Health maths:** port `healthtracker/health.py` exactly (Mifflin-St Jeor, activity factors, goal
  adjustments, the 1200/1500 kcal floors, 25/45/30 macro split, 35 ml/kg water) and unit-test it with the same
  numbers as `tests/test_health.py`.
- **Checks:** unit tests for the maths and nutrition scaling; check the Kotlin preprocessing gives the same
  top-3 as the Python classifier for a couple of sample images; build a debug APK with `./gradlew assembleDebug`
  and install it with `adb install` if a phone is connected.

## Rules for both tasks

- Don't commit the dataset, checkpoints or model files. `models/*.onnx` is already git-ignored; add the
  Android assets copy of the model to `.gitignore` too, and have Gradle or a script copy it from `models/`.
- Keep the web app working and `pytest` passing.
- Update `README.md` with how to train, build the APK and install it.
