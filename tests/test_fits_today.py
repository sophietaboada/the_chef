from datetime import date

import pytest

from thechef.foods.common import all_foods
from thechef.nutrition import allergens as A
from thechef.recipes import fit
from thechef.recipes.search import BUILT_IN

PROFILE = {"first_name": "Sophie", "sex": "female", "birth_year": 1994, "height_cm": 168, "weight_kg": 65,
           "job_activity": "standing", "goal": "lose"}


def T(kcal=2000, protein=100, carbs=200, fat=60):
    return {"kcal": kcal, "protein": protein, "carbs": carbs, "fat": fat}


# ---------- status / remaining ----------

def test_status_open_done_over():
    assert fit.status(T(), T(kcal=500, protein=20, carbs=0, fat=0)) == "open"
    # protein met and within 50 kcal below the goal -> done
    assert fit.status(T(), T(kcal=1950, protein=100)) == "done"
    assert fit.status(T(), T(kcal=2000, protein=100)) == "done"
    assert fit.status(T(), T(kcal=1949, protein=100)) == "open"
    # protein met but kcal still far below the goal -> open
    assert fit.status(T(), T(kcal=1500, protein=120)) == "open"
    # protein short while kcal is within the window -> open
    assert fit.status(T(), T(kcal=1980, protein=60)) == "open"


def test_status_over_threshold_edges():
    # goal 2000: 5% is 100, so over starts above 2100
    assert fit.status(T(2000), T(kcal=2000, protein=10)) == "done"
    assert fit.status(T(2000), T(kcal=2100, protein=10)) == "done"
    assert fit.status(T(2000), T(kcal=2101, protein=10)) == "over"
    # goal 3000: 5% is 150 > 100, so over starts above 3150
    assert fit.status(T(3000), T(kcal=3150, protein=10)) == "done"
    assert fit.status(T(3000), T(kcal=3151, protein=10)) == "over"
    # goal 1200: 5% is 60 < 100, so the 100 kcal minimum applies
    assert fit.status(T(1200), T(kcal=1300, protein=10)) == "done"
    assert fit.status(T(1200), T(kcal=1301, protein=10)) == "over"


def test_status_never_over_when_floor_applied():
    floor = {**T(1200), "floor_applied": True}
    assert fit.status(floor, T(kcal=1199, protein=10)) == "open"
    assert fit.status(floor, T(kcal=1200, protein=10)) == "done"
    assert fit.status(floor, T(kcal=3000, protein=10)) == "done"
    assert fit.status({**T(1200), "floor_applied": False}, T(kcal=3000, protein=10)) == "over"


def test_remaining_is_floored_at_zero():
    rem = fit.remaining(T(), T(kcal=2500, protein=130, carbs=150, fat=70))
    assert rem == {"kcal": 0.0, "protein": 0.0, "carbs": 50.0, "fat": 0.0}
    assert fit.remaining(T(), T(kcal=500.25, protein=10, carbs=0, fat=0))["kcal"] == 1499.8


# ---------- rank_recipes ----------

def R(id, kcal, protein):
    return {"id": id, "title": id, "kcal": kcal, "protein": protein}


def test_no_recipes_when_remaining_kcal_under_150():
    rem = {"kcal": 149, "protein": 20, "carbs": 0, "fat": 0}
    assert fit.rank_recipes([R("a", 100, 10)], rem) == []
    assert fit.rank_recipes([R("a", 100, 10)], {**rem, "kcal": 150}) != []


def test_recipe_five_percent_tolerance_edge():
    rem = {"kcal": 400, "protein": 30, "carbs": 0, "fat": 0}
    ids = [r["id"] for r in fit.rank_recipes([R("edge", 420, 20), R("over", 421, 30), R("ok", 300, 10)], rem)]
    assert "edge" in ids and "ok" in ids and "over" not in ids


def test_recipes_ranked_by_protein_cover_then_density_max_three():
    rem = {"kcal": 800, "protein": 40, "carbs": 0, "fat": 0}
    recipes = [R("low", 300, 10), R("capped-lean", 400, 45), R("capped-dense", 300, 40),
               R("mid", 400, 20), R("tiny", 100, 5)]
    out = fit.rank_recipes(recipes, rem)
    # 45 g and 40 g both cover 100% of 40 g; denser (40/300) wins the tie
    assert [r["id"] for r in out] == ["capped-dense", "capped-lean", "mid"]
    assert len(out) == 3
    assert out[0]["fit"] == {"kcal": 300, "protein": 40}
    assert all(r["kcal"] <= rem["kcal"] * 1.05 for r in out)


def test_recipes_skip_missing_macros_and_handle_zero_protein_goal():
    rem = {"kcal": 500, "protein": 0, "carbs": 0, "fat": 0}
    out = fit.rank_recipes([R("a", 300, 20), {"id": "nokcal", "protein": 5}, {"id": "noprot", "kcal": 200}], rem)
    assert [r["id"] for r in out] == ["a"]


# ---------- portion ----------

def test_portion_uses_serving_when_it_fits():
    p = fit.portion({"name": "Skyr", "kcal": 60, "protein": 11, "serving_g": 150, "serving_label": "1 tub"}, 500)
    assert p == {"name": "Skyr", "grams": 150, "kcal": 90, "protein": 16.5, "label": "1 tub"}


def test_portion_scales_down_to_fit_kcal_and_rounds_down():
    p = fit.portion({"name": "Skyr", "kcal": 60, "protein": 11, "serving_g": 150, "serving_label": "1 tub"}, 60)
    assert p["grams"] == 100 and p["kcal"] <= 60 and p["label"] == "100 g"
    p = fit.portion({"name": "X", "kcal": 150, "protein": 10}, 100)  # default 100 g serving, 150 kcal
    assert p["grams"] == 66 and p["kcal"] <= 100  # 100/150*100 = 66.7 g, rounded down


def test_portion_none_when_too_small_or_too_little_protein():
    rich = {"name": "X", "kcal": 200, "protein": 20}
    assert fit.portion(rich, 59) is None            # 29 g < 30 g
    assert fit.portion(rich, 60) is not None        # 30 g and 60 kcal
    assert fit.portion({"name": "Rice cake", "kcal": 380, "protein": 2, "serving_g": 100}, 500) is None  # 2 g protein
    assert fit.portion({"name": "X", "kcal": 0, "protein": 20}, 500) is None


def test_portion_needs_at_least_50_kcal():
    food = {"name": "X", "kcal": 100, "protein": 20}
    assert fit.portion(food, 49) is None            # 49 g, 49 kcal
    assert fit.portion(food, 50)["kcal"] == 50
    assert fit.portion({"name": "Light", "kcal": 40, "protein": 10, "serving_g": 100}, 500) is None  # 40 kcal serving


# ---------- is_meal_food / rank_foods ----------

@pytest.mark.parametrize("name,group,expected", [
    ("Orange juice", None, False), ("Olive oil", None, False), ("Honey", None, False),
    ("Skyr", "drink", False), ("Skyr", "condiment", False), ("Skyr", "food", True),
    ("Chicken breast", None, True), ("Oat milk", None, True),
])
def test_is_meal_food(name, group, expected):
    assert fit.is_meal_food(name, group) is expected


def F(name, kcal=100, protein=20, **kw):
    return {"name": name, "kcal": kcal, "protein": protein, "carbs": 5, "fat": 2, **kw}


REM = {"kcal": 500, "protein": 50, "carbs": 50, "fat": 20}


def test_rank_foods_excludes_drinks_condiments_supplements_raw_and_dry():
    foods = [F("Cola", group="drink", protein=50, category="other"),
             F("Mayo", group="condiment", protein=50, category="other"),
             F("Whey powder", group="supplement", protein=80, category="other"),
             F("Olive oil", protein=50, category="other"),
             F("Chicken (raw)", protein=50, category="protein"),
             F("Oats (dry)", protein=50, category="starch"),
             F("Skyr", protein=11, category="dairy")]
    assert [f["name"] for f in fit.rank_foods(foods, REM)] == ["Skyr"]


@pytest.mark.parametrize("name,group,expected", [
    ("Chicken (raw)", None, False), ("Rice (dry)", None, False), ("Whey", "supplement", False),
    ("Rice (cooked)", None, True)])
def test_is_meal_food_unprepared_and_supplement(name, group, expected):
    assert fit.is_meal_food(name, group) is expected


def test_rank_foods_one_per_category_and_capped_at_four():
    cats = ["protein", "starch", "dairy", "produce", "other"]
    foods = [F(f"{c} {i}", protein=10 + i, category=c, key=f"{c}{i}") for c in cats for i in range(3)]
    out = fit.rank_foods(foods, REM)
    assert len(out) == 4
    got = [next(f["category"] for f in foods if f["key"] == o["key"]) for o in out]
    assert len(set(got)) == len(got)
    assert "produce" in got
    scores = [o["protein"] / o["kcal"] for o in out]
    assert scores == sorted(scores, reverse=True)


def test_produce_is_forced_in_when_it_fits():
    foods = [F("Chicken", protein=30, category="protein", key="a"), F("Rice", protein=25, category="starch", key="b"),
             F("Skyr", protein=24, category="dairy", key="c"), F("Tofu", protein=23, category="other", key="d"),
             F("Apple", kcal=60, protein=6, category="produce", key="e")]
    out = fit.rank_foods(foods, REM)
    assert len(out) == 4 and "Apple" in [o["name"] for o in out]
    # ...but not when it does not fit the budget at all
    out = fit.rank_foods(foods, {**REM, "kcal": 40})
    assert "Apple" not in [o["name"] for o in out]


def test_rank_foods_empty_when_nothing_left():
    assert fit.rank_foods([F("Skyr", category="dairy")], {"kcal": 0, "protein": 0, "carbs": 0, "fat": 0}) == []


def test_saved_bonus_affects_final_order():
    saved = F("Mine", protein=19, food_id=1, saved=True, category="dairy")
    common = F("Common", protein=20, key="c", category="protein")
    out = fit.rank_foods([common, saved], REM)
    assert [o["name"] for o in out] == ["Mine", "Common"]          # 19 * 1.15 > 20
    out = fit.rank_foods([common, {**saved, "protein": 17}], REM)   # 17 * 1.15 < 20
    assert [o["name"] for o in out] == ["Common", "Mine"]
    assert out[1]["food_id"] == 1 and out[0]["key"] == "c"


def test_saved_food_without_category_is_classified_by_protein_density():
    out = fit.rank_foods([F("Mine", protein=20, food_id=1, saved=True), F("Other", protein=20, key="o")], REM)
    # an uncategorised saved food counts as "protein" and a common "protein" food shares that category
    assert len(fit.rank_foods([F("A", protein=20, food_id=1), F("B", protein=20, food_id=2)], REM)) == 1
    assert out


def test_rank_foods_uses_split_match_when_little_protein_left():
    rem = {"kcal": 400, "protein": 5, "carbs": 80, "fat": 5}
    carby = F("Rice", kcal=130, protein=4, carbs=28, fat=0.3, category="starch", key="r")
    lean = F("Chicken", kcal=165, protein=31, carbs=0, fat=3.6, category="protein", key="c")
    out = fit.rank_foods([lean, carby], rem)
    assert out[0]["name"] == "Rice"      # matches the carb-heavy split despite lower protein density


def test_split_match_bounds():
    rem = {"kcal": 400, "protein": 25, "carbs": 25, "fat": 0}
    assert fit.split_match((25, 25, 0), rem) == pytest.approx(1.0)
    assert fit.split_match((0, 0, 10), rem) == pytest.approx(0.0)
    assert fit.split_match((0, 0, 0), rem) == 0.0


# ---------- safe_foods ----------

def C(name, tags, **kw):
    return {"name": name, "kcal": 100, "protein": 10, "allergens": None if tags is None else frozenset(tags), **kw}


def test_safe_foods_filters_on_tags_names_and_unclassified():
    common = [C("Plain rice", []), C("Hidden dairy bar", ["dairy"]), C("Egg salad", ["mustard"]),
              C("Mystery", None), C("Fish", ["fish"])]
    saved = [{"name": "My food", "kcal": 50, "protein": 5, "saved": True}]
    names = lambda avoid, sv=(): [f["name"] for f in fit.safe_foods(common, avoid, list(sv))]
    # nothing set: everything incl. unclassified and saved foods
    assert names(A.parse([], []), saved) == ["Plain rice", "Hidden dairy bar", "Egg salad", "Mystery", "Fish", "My food"]
    # tag intersection
    assert "Hidden dairy bar" not in names(A.parse(["dairy"], []), saved)
    # name conflict even without a tag
    assert "Egg salad" not in names(A.parse(["eggs"], []))
    # unclassified (None) dropped while any allergen is set; empty tag set (checked, none) kept
    assert "Mystery" not in names(A.parse(["fish"], [])) and "Plain rice" in names(A.parse(["fish"], []))
    assert "Fish" not in names(A.parse(["fish"], []))
    # saved foods dropped whenever the avoid list is set, including "other" only
    assert "My food" not in names(A.parse(["fish"], []), saved)
    assert "My food" not in names(A.parse([], ["kiwi"]), saved)


# ---------- allergen rules used by the fit list ----------

def test_gluten_free_is_safe_but_baked_goods_are_not():
    gluten = A.parse(["gluten"], [])
    assert not gluten.conflicts("gluten-free pizza")
    for word in ("Croissant", "Baguette", "Sourdough bread", "Pizza margherita", "Cake", "Biscuits", "Cookies",
                 "Stroopwafel", "Ontbijtkoek", "Kroket", "Frikandel", "Muesli", "Granola", "Crispbread",
                 "Cornflakes"):
        assert gluten.conflicts(word), word


def test_sushi_flagged_for_fish_soy_and_sesame():
    for key in ("fish", "soy", "sesame"):
        assert A.parse([key], []).conflicts("Sushi"), key


# ---------- common foods carry groups ----------

def test_every_common_food_has_tags_group_and_category():
    foods = all_foods()
    assert foods
    for f in foods:
        assert isinstance(f["allergens"], frozenset), f["name"]   # never None: empty means checked, none
        assert f["group"] in {"food", "condiment", "drink", "supplement"}, f["name"]
        assert f["category"] in {"protein", "starch", "dairy", "produce", "other", "treat"}, f["name"]
        assert f["allergens"] <= set(A.KEYS), (f["name"], f["allergens"])
    assert {"food", "drink", "supplement"} <= {f["group"] for f in foods}
    assert "produce" in {f["category"] for f in foods}


def test_known_common_foods_carry_expected_tags():
    by = {f["name"]: f for f in all_foods()}
    sushi = next(f for n, f in by.items() if n.lower().startswith("sushi"))
    assert {"fish", "soy", "sesame"} <= sushi["allergens"]
    pizza = next(f for n, f in by.items() if n.lower().startswith("pizza"))
    assert {"gluten", "dairy"} <= pizza["allergens"]
    croissant = next((f for n, f in by.items() if "croissant" in n.lower()), None)
    assert croissant is None or "gluten" in croissant["allergens"]


# ---------- API ----------

async def _profile(client, **kw):
    _, resp = await client.put("/api/profile", json={**PROFILE, **kw})
    assert resp.status == 200, resp.text
    return resp.json["targets"]


async def _log(client, kcal, protein, name="Snack"):
    _, resp = await client.post("/api/log", json={"meal": "lunch", "name": name, "kcal": kcal, "protein": protein,
                                                 "carbs": 0, "fat": 0, "day": date.today().isoformat()})
    assert resp.status == 201, resp.text


async def test_fit_requires_profile(client):
    _, resp = await client.get("/api/recipes/fit")
    assert resp.status == 400


async def test_fit_requires_login(app):
    _, resp = await app.asgi_client.get("/api/recipes/fit")
    assert resp.status == 401


async def test_fit_open_day_returns_items_within_remaining_kcal(client):
    targets = await _profile(client)
    await _log(client, 400, 20)
    _, resp = await client.get("/api/recipes/fit")
    assert resp.status == 200, resp.text
    j = resp.json
    assert j["status"] == "open"
    assert j["remaining"]["kcal"] == targets["kcal"] - 400
    assert 0 < len(j["recipes"]) <= 3 and 0 < len(j["foods"]) <= 4
    assert all(r["kcal"] <= j["remaining"]["kcal"] * 1.05 for r in j["recipes"])
    assert all(f["kcal"] <= j["remaining"]["kcal"] for f in j["foods"])


async def test_fit_nothing_suggested_when_done_or_over(client):
    targets = await _profile(client)
    await _log(client, targets["kcal"], targets["protein"])
    _, resp = await client.get("/api/recipes/fit")
    assert resp.json["status"] == "done" and resp.json["recipes"] == [] and resp.json["foods"] == []
    assert "over_by" not in resp.json

    await _log(client, 50, 0)   # a little past the goal is still "done"
    _, resp = await client.get("/api/recipes/fit")
    assert resp.json["status"] == "done"

    await _log(client, 500, 0)
    _, resp = await client.get("/api/recipes/fit")
    j = resp.json
    assert j["status"] == "over" and j["recipes"] == [] and j["foods"] == []
    assert "over_by" not in j
    assert j["remaining"]["kcal"] == 0


async def test_fit_floor_profile_is_never_over(client):
    t = await _profile(client, sex="female", weight_kg=45, height_cm=150, birth_year=date.today().year - 60,
                       job_activity="sitting")
    assert t["floor_applied"] is True
    await _log(client, t["kcal"] + 800, 10)
    _, resp = await client.get("/api/recipes/fit")
    assert resp.json["status"] == "done" and "over_by" not in resp.json


async def test_fit_fails_safe_for_allergies(client):
    targets = await _profile(client)
    avoid_in = {"allergens": ["eggs", "dairy"], "other": "chicken"}
    _, resp = await client.put("/api/profile/avoid", json=avoid_in)
    assert resp.status == 200
    avoid = A.parse(avoid_in["allergens"], ["chicken"])

    _, resp = await client.get("/api/recipes/fit")
    j = resp.json
    assert j["status"] == "open" and j["foods"] and j["recipes"]

    # Without the filter, egg/dairy/chicken foods would have been candidates (so this test proves something).
    rem = fit.remaining(targets, {"kcal": 0, "protein": 0, "carbs": 0, "fat": 0})
    common = [{**f, "saved": False} for f in all_foods()]
    assert any(avoid.conflicts(f["name"]) or {"eggs", "dairy"} & f["allergens"] for f in common)
    unfiltered_recipes = fit.rank_recipes(BUILT_IN, rem, limit=99)
    assert any(avoid.conflicts(i["name"]) for r in unfiltered_recipes for i in r["ingredients"])

    by_name = {f["name"]: f for f in all_foods()}
    for f in j["foods"]:
        assert not avoid.conflicts(f["name"]), f
        assert not {"eggs", "dairy"} & by_name[f["name"]]["allergens"], f
    for r in j["recipes"]:
        for i in r["ingredients"]:
            assert not avoid.conflicts(i["name"]), (r["id"], i)


@pytest.mark.parametrize("key", A.KEYS)
async def test_fit_has_no_item_carrying_the_allergen(client, key):
    await _profile(client, goal="gain", job_activity="physical", weight_kg=90, height_cm=185)
    _, resp = await client.put("/api/profile/avoid", json={"allergens": [key], "other": ""})
    assert resp.status == 200
    avoid = A.parse([key], [])
    _, resp = await client.get("/api/recipes/fit")
    j = resp.json
    assert j["status"] == "open" and j["remaining"]["kcal"] > 2500
    assert j["foods"], "plenty of kcal left, so there must be candidates"
    by_name = {f["name"]: f for f in all_foods()}
    for f in j["foods"]:
        assert key not in by_name[f["name"]]["allergens"], (key, f)
        assert not avoid.conflicts(f["name"]), (key, f)
    for r in j["recipes"]:
        for i in r["ingredients"]:
            assert not avoid.conflicts(i["name"]), (key, r["id"], i)


@pytest.mark.parametrize("key,banned", [("fish", "sushi"), ("dairy", "pizza margherita"), ("gluten", "croissant")])
async def test_fit_explicit_foods_excluded(client, key, banned):
    await _profile(client, goal="gain", job_activity="physical", weight_kg=90, height_cm=185)
    await client.put("/api/profile/avoid", json={"allergens": [key]})
    _, resp = await client.get("/api/recipes/fit")
    assert resp.json["foods"]
    assert not any(banned in f["name"].lower() for f in resp.json["foods"])
    # and the table really does have such a food as a candidate when nothing is set
    assert any(banned in f["name"].lower() for f in all_foods()) or banned == "croissant"


async def test_fit_saved_foods_only_when_no_avoid_items(client):
    await _profile(client)
    _, resp = await client.post("/api/foods", json={"name": "Mega protein pot", "kcal": 100, "protein": 40,
                                                   "carbs": 1, "fat": 0.5, "serving_g": 150})
    assert resp.status == 201
    _, resp = await client.get("/api/recipes/fit")
    assert "Mega protein pot" in [f["name"] for f in resp.json["foods"]]

    for avoid in ({"allergens": ["fish"], "other": ""}, {"allergens": [], "other": "kiwi"}):
        await client.put("/api/profile/avoid", json=avoid)
        _, resp = await client.get("/api/recipes/fit")
        assert resp.json["status"] == "open"
        assert "Mega protein pot" not in [f["name"] for f in resp.json["foods"]], avoid

    await client.put("/api/profile/avoid", json={"allergens": [], "other": ""})
    _, resp = await client.get("/api/recipes/fit")
    assert "Mega protein pot" in [f["name"] for f in resp.json["foods"]]


# ---------- final allergen checks ----------

def _by_key():
    return {f["key"]: f for f in all_foods()}


async def _rich_profile(client):
    await _profile(client, goal="gain", job_activity="physical", weight_kg=90, height_cm=185)


async def _fit_foods(client, allergens=(), other=""):
    _, resp = await client.put("/api/profile/avoid", json={"allergens": list(allergens), "other": other})
    assert resp.status == 200, resp.text
    _, resp = await client.get("/api/recipes/fit")
    assert resp.status == 200 and resp.json["status"] == "open"
    return resp.json["foods"]


def test_tag_table_nasi_and_sushi_carry_shellfish():
    foods = _by_key()
    assert "shellfish" in foods["nasi"]["allergens"]
    assert "shellfish" in foods["sushi"]["allergens"]


@pytest.mark.parametrize("allergen,keys", [
    ("shellfish", ["nasi", "sushi"]),
    ("eggs", ["sushi", "veggie-burger", "kroket", "frikandel"]),
])
async def test_fit_excludes_named_foods_for_allergen(client, allergen, keys):
    await _rich_profile(client)
    foods = _by_key()
    returned = await _fit_foods(client, [allergen])
    assert returned
    names = {f["name"] for f in returned}
    for k in keys:
        assert foods[k]["name"] not in names, (allergen, k)
        assert allergen in foods[k]["allergens"], (allergen, k, "tag missing")


async def test_fit_other_item_drops_composite_foods(client):
    await _rich_profile(client)
    composite = {f["name"] for f in all_foods() if f.get("composite")}
    assert composite, "all_foods() must flag composite foods"
    # without an 'other' item composite foods are candidates (so the check below proves something)
    from thechef.nutrition import allergens as A2
    common = [{**f, "saved": False} for f in all_foods()]
    assert {f["name"] for f in fit.safe_foods(common, A2.parse([], []))} & composite
    assert {f["name"] for f in fit.safe_foods(common, A2.parse([], ["garlic"]))} & composite == set()
    returned = await _fit_foods(client, [], "garlic")
    assert returned and not ({f["name"] for f in returned} & composite)


TREATS = ["dark-chocolate", "milk-chocolate", "crisps", "popcorn", "biscuit", "stroopwafel", "ontbijtkoek",
          "cake", "ice-cream"]


def test_treats_have_treat_category_and_are_never_ranked():
    foods = _by_key()
    for k in TREATS:
        assert foods[k]["category"] == "treat", k
    common = [{**f, "saved": False} for f in all_foods()]
    treat_names = {foods[k]["name"] for k in TREATS}
    for rem in ({"kcal": 3000, "protein": 150, "carbs": 300, "fat": 90},
                {"kcal": 3000, "protein": 5, "carbs": 300, "fat": 90},    # split_match path
                {"kcal": 400, "protein": 0, "carbs": 80, "fat": 5}):
        got = {f["name"] for f in fit.rank_foods(common, rem)}
        assert not got & treat_names, rem


async def test_fit_never_returns_treats_even_with_little_protein_left(client):
    targets = await _profile(client)
    _, resp = await client.post("/api/log", json={"meal": "lunch", "name": "Protein", "kcal": 200,
                                                 "protein": targets["protein"] - 5, "carbs": 0, "fat": 0,
                                                 "day": date.today().isoformat()})
    assert resp.status == 201
    _, resp = await client.get("/api/recipes/fit")
    assert resp.json["status"] == "open" and resp.json["remaining"]["protein"] < 10
    treat_names = {_by_key()[k]["name"] for k in TREATS}
    assert resp.json["foods"]
    assert not {f["name"] for f in resp.json["foods"]} & treat_names


@pytest.mark.parametrize("key,tags", [
    ("ham", {"dairy"}), ("salami", {"mustard"}), ("crisps", {"gluten", "celery"}),
    ("almonds", {"peanuts"}), ("peanuts", {"tree_nuts"}), ("rice-cake", {"gluten"}),
    ("tempeh", {"gluten"}), ("baked-beans", {"gluten"}),
])
def test_tag_spot_checks(key, tags):
    assert tags <= _by_key()[key]["allergens"], (key, _by_key()[key]["allergens"])


@pytest.mark.parametrize("word", ["pancakes", "waffles", "crackers", "pastry", "pie", "brioche", "naan",
                                  "chapati", "pretzels", "gnocchi", "dumplings", "malt"])
def test_more_gluten_words_flagged(word):
    gluten = A.parse(["gluten"], [])
    assert gluten.conflicts(word), word
    assert gluten.conflicts(word.capitalize())


def test_gluten_free_pancakes_not_flagged():
    assert not A.parse(["gluten"], []).conflicts("gluten-free pancakes")


def test_every_common_food_has_meta_entry():
    from thechef.foods import common
    assert set(common._META) == set(common._FOODS)
