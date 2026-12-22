"""'What fits today': pure ranking of recipes and simple food portions against what is left of
today's goals. No DB, no HTTP, no AI. Callers pass in already allergy-adapted recipes; foods go
through `safe_foods` first."""

from __future__ import annotations

import re

MIN_RECIPE_KCAL = 150     # below this remaining budget nothing is suggested
KCAL_TOLERANCE = 1.05     # recipes may exceed the remaining kcal by 5%
DONE_KCAL_WINDOW = 50     # "done" means within this many kcal of the goal
OVER_MIN_KCAL = 100       # "over" needs kcal above goal + max(100, 5% of goal)
OVER_FRACTION = 0.05
MIN_PORTION_G = 30
MIN_PORTION_KCAL = 50
MIN_PORTION_PROTEIN = 3   # a portion that adds under 3 g protein isn't worth suggesting
SAVED_BONUS = 1.15        # saved foods rank slightly higher
LOW_PROTEIN_LEFT = 10     # below this many grams left, match the P:C:F split instead
MAX_RECIPES, MAX_FOODS = 3, 4

_NON_MEAL = re.compile(
    r"\b(drink|juice|cola|soda|beer|wine|coffee|tea|latte|cappuccino|water|lemonade|smoothie|"
    r"oil|sauce|ketchup|mayo|mayonnaise|dressing|jam|honey|syrup|sugar|spread|sprinkles|butter)\b", re.I)
_UNPREPARED = re.compile(r"\((?:raw|dry)\)", re.I)


def status(targets: dict, totals: dict) -> str:
    """'over' only when kcal > goal + max(100, 5% of goal) (never when the calorie floor raised the
    goal). Between the goal and that, or with protein met and kcal within 50 of the goal: 'done'."""
    goal, eaten = targets["kcal"], totals["kcal"]
    if eaten >= goal:
        if targets.get("floor_applied") or eaten <= goal + max(OVER_MIN_KCAL, OVER_FRACTION * goal):
            return "done"
        return "over"
    if totals["protein"] >= targets["protein"] and goal - eaten <= DONE_KCAL_WINDOW:
        return "done"
    return "open"


def remaining(targets: dict, totals: dict) -> dict:
    return {k: max(0.0, round(targets[k] - totals[k], 1)) for k in ("kcal", "protein", "carbs", "fat")}


def safe_foods(foods: list[dict], avoid, saved_foods: list[dict] = ()) -> list[dict]:
    """Allergen filter (fail safe). `avoid` has .allergens, .empty and .conflicts(name).
    - A common food needs `allergens` tags: dropped if they hit the user's allergens, if the name
      conflicts, or if it has no tags (None) while the user has any allergen set.
    - Saved foods are free text and can't be classified: left out whenever the avoid list is set."""
    out = []
    user = set(avoid.allergens)
    for f in foods:
        tags = f.get("allergens")
        if (tags is None and user) or (tags and user & set(tags)) or avoid.conflicts(f["name"]):
            continue
        if f.get("composite") and avoid.other:   # unknown ingredients: unsafe
            continue
        out.append(f)
    if avoid.empty:
        out += list(saved_foods)
    return out


def _split(p: float, c: float, f: float) -> tuple[float, float, float] | None:
    """Energy share of protein, carbs and fat (4/4/9 kcal per gram)."""
    e = (p * 4, c * 4, f * 9)
    total = sum(e)
    return tuple(x / total for x in e) if total > 0 else None


def split_match(item: tuple[float, float, float], rem: dict) -> float:
    """1.0 when the item's P:C:F energy split equals what's left, 0.0 when opposite."""
    a, b = _split(*item), _split(rem["protein"], rem["carbs"], rem["fat"])
    if not a or not b:
        return 0.0
    return 1 - sum(abs(x - y) for x, y in zip(a, b)) / 2


def rank_recipes(recipes: list[dict], rem: dict, limit: int = MAX_RECIPES) -> list[dict]:
    """Recipes whose per-serving kcal fit the remaining kcal. Best protein cover first; when
    little protein is left, best P:C:F match first."""
    if rem["kcal"] < MIN_RECIPE_KCAL:
        return []
    low = rem["protein"] < LOW_PROTEIN_LEFT
    scored = []
    for r in recipes:
        kcal, protein = r.get("kcal"), r.get("protein")
        if not kcal or protein is None or kcal > rem["kcal"] * KCAL_TOLERANCE:
            continue
        if low:
            key = (split_match((protein, r.get("carbs") or 0, r.get("fat") or 0), rem),)
        else:
            key = (min(protein, rem["protein"]) / rem["protein"], protein / kcal)
        scored.append((key, {**r, "fit": {"kcal": round(kcal), "protein": round(protein, 1)}}))
    scored.sort(key=lambda s: s[0], reverse=True)
    return [r for _, r in scored[:limit]]


def is_meal_food(name: str, group: str | None = None) -> bool:
    """False for drinks, condiments, supplements and raw/dry ingredients (by group when known,
    else by name)."""
    if group in ("drink", "condiment", "supplement") or _UNPREPARED.search(name):
        return False
    return not _NON_MEAL.search(name)


def portion(food: dict, kcal_left: float, with_macros: bool = False) -> dict | None:
    """One simple portion of a food (per-100 g values), scaled down to fit kcal_left."""
    per100_kcal = food.get("kcal") or 0
    if per100_kcal <= 0:
        return None
    serving = food.get("serving_g") or 100
    grams = serving
    if per100_kcal * grams / 100 > kcal_left:
        grams = kcal_left / per100_kcal * 100
    scaled = grams < serving
    grams = int(grams) if scaled else round(grams)   # round down so kcal never exceeds budget
    if grams < MIN_PORTION_G:
        return None
    kcal = per100_kcal * grams / 100
    protein = (food.get("protein") or 0) * grams / 100
    if kcal < MIN_PORTION_KCAL or protein < MIN_PORTION_PROTEIN:
        return None
    label = f"{grams} g" if scaled or not food.get("serving_label") else food["serving_label"]
    out = {"name": food["name"], "grams": grams, "kcal": round(kcal),
           "protein": round(protein, 1), "label": label}
    if with_macros:   # internal: used for the P:C:F match, not returned to the client
        out["carbs"] = round((food.get("carbs") or 0) * grams / 100, 1)
        out["fat"] = round((food.get("fat") or 0) * grams / 100, 1)
    return out


def _category(f: dict, p: dict) -> str:
    if f.get("category"):
        return f["category"]
    return "protein" if p["protein"] / max(p["kcal"], 1) >= 0.08 else "other"   # saved foods


def rank_foods(foods: list[dict], rem: dict, limit: int = MAX_FOODS) -> list[dict]:
    """foods: dicts with name, kcal, protein, carbs, fat (per 100 g), optional serving_g /
    serving_label, `saved` (bool), `food_id` or `key`, `group`, `category`.

    Score is protein per kcal (or the P:C:F split match when under 10 g protein is left), times a
    small bonus for saved foods. At most one item per category; a fruit or vegetable is included
    whenever one fits."""
    if rem["kcal"] <= 0:
        return []
    low = rem["protein"] < LOW_PROTEIN_LEFT
    scored = []
    for f in foods:
        if f.get("category") == "treat" or not is_meal_food(f["name"], f.get("group")):
            continue
        p = portion(f, rem["kcal"], with_macros=True)
        if not p:
            continue
        base = (split_match((p["protein"], p["carbs"], p["fat"]), rem) if low
                else p["protein"] / max(p["kcal"], 1))
        score = base * (SAVED_BONUS if f.get("saved") else 1)
        item = {"food_id": f.get("food_id"), "key": f.get("key"), **p}
        item.pop("carbs"), item.pop("fat")
        scored.append((score, _category(f, p), item))
    scored.sort(key=lambda s: s[0], reverse=True)

    picked, seen = [], set()
    for score, cat, item in scored:
        if cat not in seen:
            seen.add(cat)
            picked.append((score, cat, item))
    top = picked[:limit]
    if picked and not any(c == "produce" for _, c, _ in top):
        produce = next((x for x in picked if x[1] == "produce"), None)
        if produce:
            top = top[:limit - 1] + [produce]
    top.sort(key=lambda x: x[0], reverse=True)   # final order respects the saved bonus
    return [item for _, _, item in top]
