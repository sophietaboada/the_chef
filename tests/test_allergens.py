from dataclasses import replace

import pytest

from thechef import app as app_module
from thechef.app import create_app
from thechef.nutrition import allergens as A
from thechef.recipes import ai
from thechef.recipes.search import BUILT_IN


def adapt(names, keys=(), other=()):
    recipe = {"title": "Test", "ingredients": [{"name": n, "amount": ""} for n in names]}
    return A.adapt(recipe, A.parse(list(keys), list(other)))


def test_swaps_unsafe_ingredients():
    r = adapt(["pasta", "soy sauce", "chicken breast"], ["gluten"])
    assert [i["name"] for i in r["ingredients"]] == ["gluten-free pasta", "tamari (gluten-free soy sauce)", "chicken breast"]
    assert r["swaps"][0] == {"from": "pasta", "to": "gluten-free pasta", "because": "Gluten"}
    assert r["ingredients"][0]["was"] == "pasta"


def test_hides_recipe_without_a_safe_swap():
    assert adapt(["eggs", "spinach"], ["eggs"]) is None
    assert adapt(["salmon fillet", "rice"], ["fish"]) is None
    assert adapt(["mushrooms", "rice"], other=["mushroom"]) is None


@pytest.mark.parametrize("keys, name, expected", [
    (["dairy", "lactose"], "milk", "oat milk"),          # strictest wins: lactose-free milk is still dairy
    (["dairy", "gluten"], "milk", "soy milk"),           # oat milk isn't gluten-safe
    (["dairy", "gluten", "soy"], "milk", "rice milk"),
    (["lactose"], "parmesan", "parmesan"),               # aged cheese is naturally lactose-free
    (["dairy"], "peanut butter", "peanut butter"),       # not dairy
    (["tree_nuts"], "coconut", "coconut"),               # not a tree nut
    (["gluten"], "gluten-free pasta", "gluten-free pasta"),  # already safe
    (["gluten"], "oat milk", "soy milk"),
])
def test_replacement_choice(keys, name, expected):
    assert adapt([name], keys)["ingredients"][0]["name"] == expected


def test_parse_cleans_input():
    a = A.parse(["gluten", "made-up", "gluten"], " Mushrooms , ,coriander;MUSHROOMS")
    assert a.allergens == ["gluten"] and a.other == ["mushrooms", "coriander"]
    assert A.parse(["lactose"], []).spoonacular() == []   # swapped, not excluded
    assert A.parse(["tree_nuts", "dairy"], []).spoonacular() == ["dairy", "tree nut"]


def test_every_builtin_recipe_is_safe_after_adapting():
    for key in A.KEYS:
        avoid = A.parse([key], [])
        for r in A.adapt_all(BUILT_IN, avoid):
            for ing in r["ingredients"]:
                assert not avoid.conflicts(ing["name"]), (key, r["title"], ing["name"])


async def test_avoid_settings_shape_recipes(client):
    _, resp = await client.get("/api/profile/avoid")
    assert resp.json["allergens"] == [] and {"key": "gluten", "label": "Gluten"} in resp.json["options"]
    _, all_recipes = await client.get("/api/recipes")

    _, resp = await client.put("/api/profile/avoid", json={"allergens": ["gluten", "eggs"], "other": "spinach"})
    assert resp.status == 200 and resp.json["other"] == ["spinach"]
    _, resp = await client.get("/api/recipes")
    assert 0 < len(resp.json) < len(all_recipes.json)
    names = [i["name"] for r in resp.json for i in r["ingredients"]]
    assert "pasta" not in names and "eggs" not in names and "spinach" not in names
    assert any(r.get("swaps") for r in resp.json)

    _, resp = await client.post("/api/recipes/pantry", json={"ingredients": ["eggs", "spinach", "oats"]})
    for r in resp.json["recipes"]:
        assert "eggs" not in [i["name"] for i in r["ingredients"]]

    _, resp = await client.get("/api/me/export")
    assert resp.json["food_avoid"][0]["allergens"] == '["gluten", "eggs"]'

    _, resp = await client.put("/api/profile/avoid", json={"allergens": "gluten"})
    assert resp.status == 400


async def test_ai_recipes_are_told_what_to_avoid(settings, monkeypatch):
    prompts = []

    class FakeLLM:
        async def parse(self, content, schema, effort="medium"):
            prompts.append(content)
            ingredients = [ai.RecipeIngredient(name="pasta", amount="80 g"),
                           ai.RecipeIngredient(name="eggs", amount="2")]
            return ai.AIRecipes(recipes=[ai.AIRecipe(title="Carbonara", minutes=20, servings=1, tags=[],
                                                     ingredients=ingredients, steps=["Cook."],
                                                     kcal=500, protein=30, carbs=60, fat=15)])

    monkeypatch.setattr(app_module, "make_llm", lambda s: FakeLLM())
    c = create_app(replace(settings, ai_provider="anthropic"), name="TheChefAvoidAI").asgi_client
    _, resp = await c.post("/api/auth/signup", json={"username": "avoid", "password": "correct-horse"})
    c.cookies = {"thechef_session": resp.cookies["thechef_session"]}
    await c.put("/api/profile/avoid", json={"allergens": ["gluten", "eggs"], "other": []})
    _, resp = await c.post("/api/recipes/ai", json={})
    assert "must avoid completely: Gluten, Eggs" in prompts[0]
    assert resp.json["recipes"] == []   # the model ignored it -> eggs can't be swapped -> dropped
