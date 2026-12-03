"""Food image classifier.

Runs the ONNX model exported by ``notebooks/train_food_classifier.ipynb``. Only needs
numpy, Pillow and onnxruntime at runtime (no PyTorch), so the web app stays lightweight.

Expected files in the model directory:
    food_classifier.onnx   the network, input [N, 3, H, W] float32, output logits [N, C]
    labels.json            list of C class names, in output order
    preprocess.json        {"image_size": 224, "resize": 256, "mean": [...], "std": [...]}
"""
from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

DEFAULT_PREPROCESS = {
    "image_size": 224,
    "resize": 256,
    "mean": [0.485, 0.456, 0.406],
    "std": [0.229, 0.224, 0.225],
}


class ModelNotAvailable(RuntimeError):
    pass


class FoodClassifier:
    def __init__(self, model_dir: str | Path):
        self.model_dir = Path(model_dir)
        self.model_path = self.model_dir / "food_classifier.onnx"
        self._session = None
        self.labels: list[str] = []
        self.preprocess_cfg = dict(DEFAULT_PREPROCESS)
        self.error: str | None = None

    @property
    def available(self) -> bool:
        return self._load()

    def _load(self) -> bool:
        if self._session is not None:
            return True
        if not self.model_path.exists():
            self.error = (f"No trained model found at {self.model_path}. "
                          "Run notebooks/train_food_classifier.ipynb to create it.")
            return False
        try:
            import onnxruntime as ort
        except ImportError:
            self.error = "onnxruntime is not installed (pip install onnxruntime)."
            return False
        try:
            with open(self.model_dir / "labels.json", encoding="utf-8") as f:
                self.labels = json.load(f)
            cfg_path = self.model_dir / "preprocess.json"
            if cfg_path.exists():
                with open(cfg_path, encoding="utf-8") as f:
                    self.preprocess_cfg.update(json.load(f))
            self._session = ort.InferenceSession(str(self.model_path),
                                                 providers=["CPUExecutionProvider"])
            self._input_name = self._session.get_inputs()[0].name
            self.error = None
            return True
        except Exception as exc:  # corrupt / mismatched files
            self.error = f"Failed to load model: {exc}"
            self._session = None
            return False

    def preprocess(self, image: Image.Image) -> np.ndarray:
        """Same transform as the notebook's validation pipeline: resize -> center crop -> normalize."""
        cfg = self.preprocess_cfg
        image = ImageOps.exif_transpose(image).convert("RGB")  # respect phone photo rotation
        w, h = image.size
        scale = cfg["resize"] / min(w, h)
        image = image.resize((max(1, round(w * scale)), max(1, round(h * scale))),
                             Image.Resampling.BILINEAR)
        w, h = image.size
        s = cfg["image_size"]
        left, top = (w - s) // 2, (h - s) // 2
        image = image.crop((left, top, left + s, top + s))
        arr = np.asarray(image, dtype=np.float32) / 255.0
        arr = (arr - np.array(cfg["mean"], dtype=np.float32)) / np.array(cfg["std"], dtype=np.float32)
        return arr.transpose(2, 0, 1)[np.newaxis].astype(np.float32)

    def predict(self, image_bytes: bytes, top_k: int = 3) -> list[tuple[str, float]]:
        """Return the top-k (label, probability) pairs for an image."""
        if not self._load():
            raise ModelNotAvailable(self.error)
        image = Image.open(io.BytesIO(image_bytes))
        logits = self._session.run(None, {self._input_name: self.preprocess(image)})[0][0]
        logits = logits.astype(np.float64)
        probs = np.exp(logits - logits.max())
        probs /= probs.sum()
        idx = np.argsort(probs)[::-1][:top_k]
        return [(self.labels[i], float(probs[i])) for i in idx]
