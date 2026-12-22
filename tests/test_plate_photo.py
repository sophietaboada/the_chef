import base64
from dataclasses import replace

import pytest

from thechef import app as app_module
from thechef.app import create_app
from thechef.foods.ai import PlateEstimate, PlateItem

TINY_JPEG = base64.b64encode(b"\xff\xd8\xff\xe0fake-jpeg-bytes").decode()


class FakeLLM:
    """Stands in for Claude: records the request and returns a fixed plate."""
    calls = []

    def __init__(self, model):
        self.model = model

    async def parse(self, content, schema, effort="medium"):
        FakeLLM.calls.append((content, schema, effort))
        return PlateEstimate(
            items=[PlateItem(name="Grilled chicken", grams=150, kcal=248, protein=46, carbs=0, fat=5),
                   PlateItem(name="White rice", grams=180, kcal=234, protein=4.9, carbs=51, fat=0.5)],
            confidence="medium", notes="Assumed no oil on the rice.")


@pytest.fixture
async def ai_client(settings, monkeypatch):
    FakeLLM.calls = []
    monkeypatch.setattr(app_module, "make_llm", lambda s: FakeLLM(s.model))
    app = create_app(replace(settings, ai_provider="anthropic"), name="TheChefPlate")
    c = app.asgi_client
    _, resp = await c.post("/api/auth/signup", json={"username": "plate", "password": "correct-horse"})
    c.cookies = {"thechef_session": resp.cookies["thechef_session"]}
    return c


async def test_plate_photo_returns_items_per_portion(ai_client):
    _, resp = await ai_client.post("/api/foods/plate", json={"image": TINY_JPEG, "media_type": "image/jpeg",
                                                            "hint": "chicken with rice"})
    assert resp.status == 200, resp.text
    assert [i["name"] for i in resp.json["items"]] == ["Grilled chicken", "White rice"]
    assert resp.json["items"][0]["grams"] == 150
    content, schema, _ = FakeLLM.calls[0]
    assert schema is PlateEstimate
    assert content[0]["type"] == "image" and content[0]["source"]["data"] == TINY_JPEG
    assert "<hint>chicken with rice</hint>" in content[1]["text"]


async def test_plate_photo_rejects_bad_image(ai_client):
    _, resp = await ai_client.post("/api/foods/plate", json={"image": "not base64!", "media_type": "image/jpeg"})
    assert resp.status == 400


async def test_plate_photo_needs_ai(client):
    _, resp = await client.post("/api/foods/plate", json={"image": TINY_JPEG, "media_type": "image/jpeg"})
    assert resp.status == 503
