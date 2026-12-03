# models/

The trained food classifier goes here. Create it by running `notebooks/train_food_classifier.ipynb`:

| File | Description |
|---|---|
| `food_classifier.onnx` | trained network (~16 MB for EfficientNet-B0) |
| `labels.json` | class names in output order, e.g. `["apple_pie", "baby_back_ribs", ...]` |
| `preprocess.json` | image size + normalisation used during training |

If these files are missing the app still works; the **Scan** page just tells you to train the model first,
and you can log food manually.
