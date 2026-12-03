"""Health tracker with a photo-based calorie tracker."""
from __future__ import annotations

import os
from pathlib import Path

from flask import Flask

from . import db
from .classifier import FoodClassifier
from .nutrition import NutritionDB

ROOT = Path(__file__).resolve().parent.parent


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        # Only used to sign flash messages; set SECRET_KEY if you deploy this anywhere.
        SECRET_KEY=os.environ.get("SECRET_KEY") or os.urandom(24).hex(),
        DATABASE=os.environ.get("HEALTH_DB", str(Path(app.instance_path) / "health.db")),
        MODEL_DIR=os.environ.get("MODEL_DIR", str(ROOT / "models")),
        NUTRITION_PATH=os.environ.get("NUTRITION_PATH", str(ROOT / "data" / "nutrition.json")),
        MAX_CONTENT_LENGTH=15 * 1024 * 1024,  # photo uploads up to 15 MB
        # Predictions below this probability are flagged so the user double-checks them.
        LOW_CONFIDENCE=0.5,
    )
    if test_config:
        app.config.update(test_config)

    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    db.init_db(app.config["DATABASE"])
    app.teardown_appcontext(db.close_db)

    app.extensions["nutrition"] = NutritionDB(app.config["NUTRITION_PATH"])
    app.extensions["classifier"] = FoodClassifier(app.config["MODEL_DIR"])

    @app.template_filter("qty")
    def qty(value) -> str:
        """1.0 -> '1', 1.5 -> '1.5', 0.333 -> '0.33'"""
        return f"{value:.2f}".rstrip("0").rstrip(".")

    from .views import bp
    app.register_blueprint(bp)
    return app
