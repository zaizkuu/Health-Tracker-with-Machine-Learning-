"""Nutrition database: maps food labels (the classifier's classes) to calories and macros."""
from __future__ import annotations

import json
from pathlib import Path


class NutritionDB:
    def __init__(self, path: str | Path):
        with open(path, encoding="utf-8") as f:
            self.foods: dict[str, dict] = json.load(f)["foods"]

    def get(self, key: str) -> dict | None:
        food = self.foods.get(key)
        return {"key": key, **food} if food else None

    def search(self, query: str, limit: int = 15) -> list[dict]:
        q = query.strip().lower().replace("_", " ")
        if not q:
            return []
        hits = []
        for key, food in self.foods.items():
            name = food["name"].lower()
            if q in name or q in key.replace("_", " "):
                # Prefer names that start with the query.
                hits.append((0 if name.startswith(q) else 1, food["name"], key))
        hits.sort()
        return [self.get(key) for _, _, key in hits[:limit]]

    @staticmethod
    def scale(food: dict, servings: float) -> dict:
        """Nutrition for a number of servings."""
        return {
            "kcal": round(food["kcal"] * servings),
            "protein_g": round(food["protein_g"] * servings, 1),
            "carbs_g": round(food["carbs_g"] * servings, 1),
            "fat_g": round(food["fat_g"] * servings, 1),
        }
