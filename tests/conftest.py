import io
import json

import numpy as np
import pytest
from PIL import Image

from healthtracker import create_app

LABELS = ["pizza", "ramen", "mystery_dish"]  # mystery_dish is not in nutrition.json


def make_tiny_model(model_dir):
    """A 3-class ONNX 'classifier' keyed on average colour: red->pizza, blue->ramen, green->mystery."""
    onnx = pytest.importorskip("onnx")
    from onnx import TensorProto, helper, numpy_helper

    w = numpy_helper.from_array(np.array([[5, 0, 0], [0, 0, 5], [0, 5, 0]], dtype=np.float32), "W")
    b = numpy_helper.from_array(np.zeros(3, dtype=np.float32), "B")
    graph = helper.make_graph(
        [helper.make_node("GlobalAveragePool", ["input"], ["pooled"]),
         helper.make_node("Flatten", ["pooled"], ["flat"]),
         helper.make_node("Gemm", ["flat", "W", "B"], ["logits"], transB=1)],
        "tiny",
        [helper.make_tensor_value_info("input", TensorProto.FLOAT, ["N", 3, 224, 224])],
        [helper.make_tensor_value_info("logits", TensorProto.FLOAT, ["N", 3])],
        initializer=[w, b],
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)])
    model.ir_version = 8
    onnx.save(model, model_dir / "food_classifier.onnx")
    (model_dir / "labels.json").write_text(json.dumps(LABELS))


def image_bytes(color, size=(400, 300), fmt="JPEG"):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, fmt)
    return buf.getvalue()


@pytest.fixture
def app(tmp_path):
    model_dir = tmp_path / "models"
    model_dir.mkdir()
    return create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db"),
                       "MODEL_DIR": str(model_dir), "SECRET_KEY": "test"})


@pytest.fixture
def app_with_model(app):
    from pathlib import Path
    make_tiny_model(Path(app.config["MODEL_DIR"]))
    return app


@pytest.fixture
def client(app):
    return app.test_client()
