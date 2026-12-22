import pytest
from sanic.exceptions import BadRequest

from thechef.libs.validation import choice, day, image, int_id
from thechef.recipes.search import BUILT_IN, by_pantry

PROFILE = {"first_name": "Sophie", "sex": "female", "birth_year": 1994, "height_cm": 168, "weight_kg": 65,
           "job_activity": "standing", "goal": "lose"}
WRONG = [["x"], {"a": 1}, 5, 1.5, True]


@pytest.mark.parametrize("bad", WRONG)
def test_validators_reject_wrong_types(bad):
    with pytest.raises(BadRequest):
        choice({"k": bad}, "k", {"a", "b"})
    with pytest.raises(BadRequest):
        day(bad if bad is not True else ["x"])
    with pytest.raises(BadRequest):
        image({"image": bad})
    with pytest.raises(BadRequest):
        image({"image": "aGk=", "media_type": bad})


@pytest.mark.parametrize("bad", [None, "abc", "", "-1", "1.5", ["1"], {"a": 1}, True, 1.5])
def test_int_id_rejects(bad):
    with pytest.raises(BadRequest):
        int_id({"id": bad}, "id")


def test_int_id_accepts():
    assert int_id({"id": 7}, "id") == 7
    assert int_id({"id": "7"}, "id") == 7


@pytest.mark.parametrize("bad", WRONG)
async def test_log_wrong_types_are_400(client, bad):
    for payload in ({"meal": bad, "kcal": 100, "protein": 1, "carbs": 1, "fat": 1, "name": "x"},
                    {"meal": "lunch", "day": bad, "food_id": 1, "grams": 100},
                    {"meal": "lunch", "food_id": bad, "grams": 100} if bad != 5 else {"meal": "lunch", "food_id": "5x"}):
        _, resp = await client.post("/api/log", json=payload)
        assert resp.status == 400, (payload, resp.status, resp.text)


async def test_log_string_food_id_is_clean(client):
    _, resp = await client.post("/api/foods", json={"name": "Skyr", "kcal": 63, "protein": 11, "carbs": 4, "fat": 0.2})
    fid = resp.json["id"]
    _, resp = await client.post("/api/log", json={"food_id": "abc", "grams": 100, "meal": "lunch"})
    assert resp.status == 400
    _, resp = await client.post("/api/log", json={"food_id": str(fid), "grams": 100, "meal": "lunch"})
    assert resp.status == 201
    _, resp = await client.post("/api/log", json={"food_id": 99999, "grams": 100, "meal": "lunch"})
    assert resp.status == 404


async def test_get_day_bad_string_is_400(client):
    _, resp = await client.get("/api/log?day=notaday")
    assert resp.status == 400


@pytest.mark.parametrize("bad", WRONG)
async def test_weight_wrong_day_is_400(client, bad):
    _, resp = await client.post("/api/weight", json={"weight_kg": 65, "day": bad})
    assert resp.status == 400


@pytest.mark.parametrize("bad", WRONG)
async def test_profile_wrong_choice_is_400(client, bad):
    for field in ("sex", "job_activity", "goal"):
        _, resp = await client.put("/api/profile", json={**PROFILE, field: bad})
        assert resp.status == 400, (field, resp.status, resp.text)


@pytest.mark.parametrize("bad", WRONG)
async def test_sport_wrong_intensity_is_400(client, bad):
    _, resp = await client.post("/api/sports", json={"name": "Run", "sessions_per_week": 3,
                                                    "minutes_per_session": 45, "intensity": bad})
    assert resp.status == 400


@pytest.mark.parametrize("bad", ["peanut", {"a": 1}, 5, True])
async def test_avoid_allergens_must_be_list(client, bad):
    _, resp = await client.put("/api/profile/avoid", json={"allergens": bad})
    assert resp.status == 400, resp.text


@pytest.mark.parametrize("bad", [{"a": 1}, 5, 1.5, True])
async def test_avoid_other_must_be_text_or_list(client, bad):
    _, resp = await client.put("/api/profile/avoid", json={"allergens": [], "other": bad})
    assert resp.status == 400, resp.text


async def test_avoid_valid_shapes_still_work(client):
    for payload in ({}, {"allergens": [], "other": None}, {"allergens": ["peanut"], "other": "kiwi, lupin"},
                    {"allergens": ["peanut"], "other": ["kiwi"]}):
        _, resp = await client.put("/api/profile/avoid", json=payload)
        assert resp.status == 200, (payload, resp.text)


@pytest.mark.parametrize("bad", [["manual"], {"a": 1}, 5, "bogus"])
async def test_food_source_wrong_type_falls_back_to_manual(client, bad):
    _, resp = await client.post("/api/foods", json={"name": "Skyr", "kcal": 63, "protein": 11, "carbs": 4,
                                                   "fat": 0.2, "source": bad})
    assert resp.status == 201, resp.text
    assert resp.json["source"] == "manual"


# ---------- pantry: closest recipes ----------

def test_pantry_close_matches_are_kept_when_enough():
    pantry = ["chicken", "broccoli", "bell pepper", "onion", "garlic", "ginger"]
    res = by_pantry(BUILT_IN, pantry, min_results=1)
    assert res and all(len(r["missing"]) <= 2 for r in res)


def test_pantry_fallback_shows_closest_first_up_to_min_results():
    res = by_pantry(BUILT_IN, ["chicken"], max_missing=0, min_results=2)
    assert len(res) == 2
    keys = [(len(r["missing"]), -len(r["have"])) for r in res]
    assert keys == sorted(keys)
    everything = by_pantry(BUILT_IN, ["chicken"], max_missing=99, min_results=0)
    assert [r["id"] for r in res] == [r["id"] for r in everything[:2]]


def test_pantry_fallback_orders_by_missing_then_have_then_protein():
    res = by_pantry(BUILT_IN, ["chicken", "broccoli", "rice"], max_missing=0, min_results=99)
    keys = [(len(r["missing"]), -len(r["have"]), -(r.get("protein_per_100kcal") or 0)) for r in res]
    assert keys == sorted(keys)
    assert all(r["have"] for r in res)


def test_pantry_never_returns_recipes_with_nothing_in_common():
    assert by_pantry(BUILT_IN, ["xx"], min_results=99) == []
    assert by_pantry(BUILT_IN, ["", "  "]) == []


def test_pantry_close_matches_not_padded_beyond_close_set():
    pantry = ["chicken", "broccoli", "bell pepper", "onion", "garlic", "ginger"]
    close = by_pantry(BUILT_IN, pantry, max_missing=2, min_results=1)
    assert len(close) >= 1
    assert by_pantry(BUILT_IN, pantry, max_missing=2, min_results=0) == close
