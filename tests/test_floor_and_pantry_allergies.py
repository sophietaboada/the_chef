from datetime import date

from thechef.nutrition import allergens as A
from thechef.nutrition import compute_targets
from thechef.recipes.search import BUILT_IN, by_pantry

TODAY = date(2026, 6, 1)


def _profile(**kw):
    base = {"sex": "female", "weight_kg": 45, "height_cm": 150, "birth_year": 1966,
            "job_activity": "sitting", "goal": "lose"}
    return {**base, **kw}


def test_floor_applied_when_goal_formula_falls_below_minimum():
    t = compute_targets(_profile(), [], TODAY)
    assert t.tdee == 1112
    assert t.kcal == 1200
    assert t.floor_applied is True
    assert t.as_dict()["floor_applied"] is True


def test_floor_not_applied_for_typical_adult_losing_weight():
    t = compute_targets(_profile(weight_kg=65, height_cm=168, birth_year=1994, job_activity="standing"), [], TODAY)
    assert t.floor_applied is False
    assert 1200 < t.kcal < t.tdee


def test_maintain_is_tdee_without_floor():
    t = compute_targets(_profile(weight_kg=65, height_cm=168, birth_year=1994, job_activity="standing",
                                 goal="maintain"), [], TODAY)
    assert t.floor_applied is False
    assert t.kcal == t.tdee


def test_floor_applied_on_gain_goal_when_floor_exceeds_tdee():
    t = compute_targets(_profile(weight_kg=40, height_cm=145, birth_year=1956, goal="gain"), [], TODAY)
    assert t.tdee == 954
    assert t.kcal == 1200
    assert t.floor_applied is True
    assert t.kcal > t.tdee  # the floor lifts her above maintenance, so gain happens gradually


async def test_floor_applied_in_api(client):
    p = {"first_name": "Sophie", "sex": "female", "birth_year": date.today().year - 60, "height_cm": 150,
         "weight_kg": 45, "job_activity": "sitting", "goal": "lose"}
    _, resp = await client.put("/api/profile", json=p)
    assert resp.status == 200, resp.text
    assert resp.json["targets"]["floor_applied"] is True
    assert resp.json["targets"]["kcal"] == 1200
    _, resp = await client.get("/api/profile")
    assert resp.json["targets"]["floor_applied"] is True
    _, resp = await client.get(f"/api/log?day={date.today().isoformat()}")
    assert resp.json["targets"]["floor_applied"] is True
    _, resp = await client.put("/api/profile", json={**p, "goal": "maintain", "weight_kg": 70, "height_cm": 170})
    assert resp.json["targets"]["floor_applied"] is False


async def test_pantry_fallback_respects_allergies(client):
    avoid = {"allergens": ["eggs"], "other": "mushroom, garlic"}
    _, resp = await client.put("/api/profile/avoid", json=avoid)
    assert resp.status == 200
    parsed = A.parse(avoid["allergens"], ["mushroom", "garlic"])

    # One weak match: no safe recipe is within 2 missing, so the fallback path must be the one running.
    _, resp = await client.post("/api/recipes/pantry", json={"ingredients": ["chicken"]})
    assert resp.status == 200
    recipes = resp.json["recipes"]
    assert recipes, "fallback should still offer the closest recipes"
    assert all(len(r["missing"]) > 2 for r in recipes), "expected the fallback path, not close matches"

    for r in recipes:
        for name in [i["name"] for i in r["ingredients"]] + r["missing"] + r["have"]:
            assert not parsed.conflicts(name), (r["id"], name)
            assert "egg" not in name.lower() and "mushroom" not in name.lower() and "garlic" not in name.lower()

    ids = {r["id"] for r in recipes}
    adapted_ids = {r["id"] for r in A.adapt_all(BUILT_IN, parsed)}
    assert ids <= adapted_ids  # nothing unsafe sneaks in
    dropped = {r["id"] for r in BUILT_IN} - adapted_ids
    assert not (ids & dropped)
    # Without the filter the fallback offers three chicken recipes; those needing garlic cannot be made
    # safe (garlic is not swappable), so they must be absent rather than shown with it.
    unfiltered = {r["id"] for r in by_pantry(BUILT_IN, ["chicken"], min_results=99)}
    assert {"chicken-stir-fry", "chicken-caesar-light"} <= unfiltered
    assert not ({"chicken-stir-fry", "chicken-caesar-light"} & ids)
