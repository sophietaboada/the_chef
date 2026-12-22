"""Allergies and intolerances: swap or hide recipe ingredients the user must avoid.

For each allergen we list ingredient patterns (regex, matched on whole words) and, where a safe
everyday substitute exists, replacement options. A recipe whose conflicting ingredients can all be
swapped is shown with the swaps applied; a recipe with a conflict that can't be swapped is hidden.
Free-text "other" foods are hidden, never swapped.

This is a helper, not a guarantee: packaged products can contain traces, so the UI tells the user
to check labels.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Allergen:
    label: str
    spoonacular: str | None  # Spoonacular's `intolerances` value
    # pattern -> replacement options (first one that doesn't clash with another avoid wins);
    # an empty tuple means "no good swap: hide the recipe".
    rules: dict[str, tuple[str, ...]] = field(default_factory=dict)
    # Ingredient names matching this are already safe ("gluten-free pasta", "lactose-free milk").
    safe: str | None = None


_NOT_PLANT = r"(?<!coconut )(?<!oat )(?<!almond )(?<!soy )(?<!rice )(?<!peanut )(?<!nut )(?<!cocoa )"

ALLERGENS: dict[str, Allergen] = {
    "gluten": Allergen("Gluten", "gluten", {
        r"pasta|spaghetti|penne|macaroni|lasagne|lasagna": ("gluten-free pasta",),
        r"noodles?": ("rice noodles",),
        r"oat milk|oat cream": ("soy milk", "rice milk"),
        r"oats?|oatmeal|porridge": ("certified gluten-free oats",),
        r"soy sauce": ("tamari (gluten-free soy sauce)", "coconut aminos"),
        r"bread|toast|bagels?|buns?|rolls?|pita": ("gluten-free bread",),
        r"wraps?|tortillas?": ("corn tortillas",),
        r"flour": ("gluten-free flour mix",),
        r"couscous|bulgur": ("quinoa",),
        r"breadcrumbs|panko": ("gluten-free breadcrumbs",),
        r"barley|freekeh": ("brown rice",),
        r"spelt|rye|semolina": ("gluten-free flour mix",),
        r"seitan|beer|wheat": (),
        # Everyday foods that are made with wheat: no swap, so they are hidden.
        r"croissants?|baguettes?|sourdough|pizza|cakes?|biscuits?|cookies?|stroopwafels?|ontbijtkoek"
        r"|kroket|frikandel|muesli|granola|crispbread|cornflakes"
        r"|pancakes?|waffles?|crackers?|pastry|pies?|brioche|naan|chapati|pretzels?|gnocchi|dumplings?|malt": (),
    }, safe=r"gluten-free|rice noodles|corn tortillas"),
    "dairy": Allergen("Dairy (milk allergy)", "dairy", {
        _NOT_PLANT + r"milk": ("oat milk", "soy milk", "rice milk"),
        r"greek yogurt|yogurt|yoghurt|skyr|quark": ("unsweetened soy yogurt", "coconut yogurt"),
        r"cottage cheese|ricotta": ("dairy-free cottage cheese (or blended silken tofu)",),
        r"parmesan": ("nutritional yeast",),
        r"feta|mozzarella|cheddar|cheese": ("dairy-free cheese",),
        _NOT_PLANT + r"butter": ("olive oil",),
        r"cream|creme fraiche": ("oat cream", "coconut cream"),
        r"(?:whey )?protein powder": ("plant protein powder",),
        r"ghee": ("olive oil",),
    }, safe=r"dairy-free|vegan|plant|soy yogurt|coconut yogurt|oat cream|coconut cream"),
    "lactose": Allergen("Lactose", None, {  # we swap instead of excluding all dairy
        _NOT_PLANT + r"milk": ("lactose-free milk",),
        r"greek yogurt|yogurt|yoghurt|skyr|quark": ("lactose-free yogurt",),
        r"cottage cheese|ricotta": ("lactose-free cottage cheese",),
        r"cream|creme fraiche": ("lactose-free cream",),
        r"mozzarella": ("lactose-free mozzarella",),
        r"(?:whey )?protein powder": ("lactose-free or plant protein powder",),
        # Parmesan, feta and other aged cheeses are naturally (almost) lactose-free.
    }, safe=r"lactose-free|dairy-free|vegan|plant|soy yogurt|coconut yogurt|oat cream|coconut cream"),
    "eggs": Allergen("Eggs", "egg", {
        r"eggs?|egg whites?|egg yolks?": (),
        r"mayonnaise|mayo": ("vegan mayonnaise",),
    }, safe=r"vegan|egg-free"),
    "peanuts": Allergen("Peanuts", "peanut", {
        r"peanut butter": ("sunflower seed butter",),
        r"peanuts?": ("pumpkin seeds",),
        r"satay": (),
    }),
    "tree_nuts": Allergen("Tree nuts", "tree nut", {
        r"almond milk|cashew milk": ("oat milk", "soy milk", "rice milk"),
        r"almond butter|cashew butter|nut butter": ("sunflower seed butter",),
        r"almonds?|walnuts?|cashews?|hazelnuts?|pecans?|pistachios?|macadamias?|nuts": ("pumpkin seeds",),
        r"pesto": ("nut-free pesto",),
    }, safe=r"nut-free"),
    "fish": Allergen("Fish", "seafood", {
        r"fish sauce": ("soy sauce",),
        r"salmon(?: fillet)?|tuna|canned tuna|cod|haddock|mackerel|sardines?|anchov(?:y|ies)|herring|trout|fish": (),
        r"sushi": (),
    }),
    "shellfish": Allergen("Shellfish", "shellfish", {
        r"shrimps?|prawns?": ("chicken breast pieces", "firm tofu"),
        r"crab|lobster|mussels|clams|oysters|scallops|squid": (),
    }),
    "soy": Allergen("Soy", "soy", {
        r"soy sauce|tamari": ("coconut aminos",),
        r"soy milk": ("oat milk",),
        r"soy yogurt": ("coconut yogurt",),
        r"(?:firm |silken )?tofu|tempeh|edamame|soy(?:beans?)?": (),
        r"sushi": (),
    }),
    "sesame": Allergen("Sesame", "sesame", {
        r"sesame oil": ("olive oil",),
        r"sesame seeds?": ("pumpkin seeds",),
        r"tahini": ("sunflower seed butter",),
        r"hummus": (),
        r"sushi": (),
    }),
    "mustard": Allergen("Mustard", None, {r"mustard": ()}),
    "celery": Allergen("Celery", None, {r"celery|celeriac": ()}),
}

KEYS = tuple(ALLERGENS)
MAX_OTHER = 10


def options() -> list[dict]:
    return [{"key": k, "label": a.label} for k, a in ALLERGENS.items()]


def _compile(pattern: str) -> re.Pattern:
    return re.compile(rf"\b(?:{pattern})\b", re.I)


_RULES = {k: [(_compile(p), subs) for p, subs in a.rules.items()] for k, a in ALLERGENS.items()}
_SAFE = {k: re.compile(a.safe, re.I) for k, a in ALLERGENS.items() if a.safe}


@dataclass(frozen=True)
class Hit:
    key: str  # allergen key, or the "other" word itself
    label: str
    subs: tuple[str, ...]


@dataclass
class Avoid:
    allergens: list[str]
    other: list[str]

    @property
    def empty(self) -> bool:
        return not self.allergens and not self.other

    def conflicts(self, name: str, ignore: frozenset[str] = frozenset()) -> list[Hit]:
        """Every avoid rule this ingredient name breaks (one hit per allergen at most)."""
        hits = []
        for key in self.allergens:
            if key in ignore or (key in _SAFE and _SAFE[key].search(name)):
                continue
            for rx, subs in _RULES[key]:
                if rx.search(name):
                    hits.append(Hit(key, ALLERGENS[key].label, subs))
                    break
        for word in self.other:
            if _compile(re.escape(word) + r"s?").search(name):
                hits.append(Hit(word, word, ()))
        return hits

    def labels(self) -> list[str]:
        return [ALLERGENS[k].label for k in self.allergens] + self.other

    def spoonacular(self) -> list[str]:
        return sorted({ALLERGENS[k].spoonacular for k in self.allergens if ALLERGENS[k].spoonacular})


def parse(allergens, other) -> Avoid:
    """Clean user input: known allergen keys only; other foods as short lowercase words."""
    keys = [k for k in KEYS if k in set(allergens or [])]
    if isinstance(other, str):
        other = re.split(r"[,;\n]", other)
    words = []
    for w in other or []:
        w = re.sub(r"\s+", " ", str(w)).strip().lower()[:40]
        if len(w) >= 2 and w not in words:
            words.append(w)
    return Avoid(keys, words[:MAX_OTHER])


def _pick(hits: list[Hit], avoid: Avoid) -> str | None:
    """A replacement that fixes every hit. An option listed under allergen X is safe for X by
    design, so it only has to pass the user's other avoids."""
    if not all(h.subs for h in hits):
        return None
    for h in hits:
        for option in h.subs:
            if not avoid.conflicts(option, ignore=frozenset({h.key})):
                return option
    return None


def adapt(recipe: dict, avoid: Avoid) -> dict | None:
    """The recipe with swaps applied (and listed under `swaps`), or None if it can't be made safe."""
    if avoid.empty:
        return recipe
    ingredients, swaps = [], []
    for ing in recipe.get("ingredients") or []:
        hits = avoid.conflicts(ing["name"])
        if not hits:
            ingredients.append(ing)
            continue
        replacement = _pick(hits, avoid)
        if replacement is None:
            return None
        ingredients.append({**ing, "name": replacement, "was": ing["name"]})
        swaps.append({"from": ing["name"], "to": replacement, "because": ", ".join(h.label for h in hits)})
    if not swaps:
        return recipe
    return {**recipe, "ingredients": ingredients, "swaps": swaps}


def adapt_all(recipes: list[dict], avoid: Avoid) -> list[dict]:
    return [r for r in (adapt(r, avoid) for r in recipes) if r is not None]
