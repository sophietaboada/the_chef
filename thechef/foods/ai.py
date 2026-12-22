"""AI food lookups: read a nutrition label photo, estimate a plate from a photo, or estimate
macros from a description.
Only the image or description is sent to the model, never the user's profile.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ..libs.llm import StructuredLLM


class FoodDraft(BaseModel):
    name: str
    brand: str | None = None
    kcal: float = Field(description="kcal per 100 g (or 100 ml)")
    protein: float = Field(description="grams per 100 g")
    carbs: float = Field(description="grams per 100 g")
    fat: float = Field(description="grams per 100 g")
    fiber: float | None = Field(default=None, description="grams per 100 g")
    sugar: float | None = Field(default=None, description="grams per 100 g")
    serving_g: float | None = Field(default=None, description="typical serving size in grams")
    confidence: Literal["high", "medium", "low"]
    notes: str = Field(description="One short sentence on assumptions or anything unreadable")


LABEL_PROMPT = """Read the nutrition facts label in this photo and return values per 100 g (or 100 ml).
If the label only shows per-serving values, convert using the serving weight printed on the label.
If a value is not printed, estimate it from the product type and say so in notes.
Use kcal (convert from kJ by dividing by 4.184 if only kJ is shown).
If the image isn't a nutrition label, return your best guess with confidence "low" and explain in notes.
{hint}"""

ESTIMATE_PROMPT = """Estimate the nutrition per 100 g for this food, as eaten:

<food>{description}</food>

Use typical values from standard food composition tables. If it's a composite dish, estimate the
whole dish per 100 g. Set serving_g to a typical portion. Be honest about uncertainty in confidence."""


class PlateItem(BaseModel):
    name: str = Field(description="Short food name, e.g. 'Grilled chicken breast'")
    grams: float = Field(description="Estimated weight of this food on the plate, in grams")
    kcal: float = Field(description="kcal for this portion (not per 100 g)")
    protein: float = Field(description="grams of protein in this portion")
    carbs: float = Field(description="grams of carbohydrate in this portion")
    fat: float = Field(description="grams of fat in this portion")
    fiber: float | None = Field(default=None, description="grams of fiber in this portion")


class PlateEstimate(BaseModel):
    items: list[PlateItem] = Field(description="Each distinct food visible, including sauces and drinks")
    confidence: Literal["high", "medium", "low"]
    notes: str = Field(description="One short sentence on assumptions (hidden ingredients, portion size)")


PLATE_PROMPT = """This is a photo of a meal someone is about to eat. List each distinct food you can see
(including sauces, dressings, oils you can see, and drinks), estimate how many grams of each are on the
plate, and give the nutrition for that portion, not per 100 g.

Judge portion size from the plate, cutlery and hands for scale. Use typical values from standard food
composition tables and assume ordinary home cooking when you can't tell (for example a little oil for
fried food). If something is hidden or unclear, make a sensible guess and mention it in notes.
If the photo doesn't show food, return no items, confidence "low", and say so in notes.
{hint}"""


async def estimate_plate(llm: StructuredLLM, image_b64: str, media_type: str, hint: str = "") -> dict:
    hint_text = f"Extra context from the user: <hint>{hint}</hint>" if hint else ""
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": image_b64}},
        {"type": "text", "text": PLATE_PROMPT.format(hint=hint_text)},
    ]
    plate = await llm.parse(content, PlateEstimate, effort="medium")
    return plate.model_dump()


async def read_label(llm: StructuredLLM, image_b64: str, media_type: str, hint: str = "") -> dict:
    hint_text = f"Extra context from the user: <hint>{hint}</hint>" if hint else ""
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": image_b64}},
        {"type": "text", "text": LABEL_PROMPT.format(hint=hint_text)},
    ]
    draft = await llm.parse(content, FoodDraft, effort="low")
    return {**draft.model_dump(), "source": "label_photo"}


async def estimate(llm: StructuredLLM, description: str) -> dict:
    draft = await llm.parse(ESTIMATE_PROMPT.format(description=description), FoodDraft, effort="medium")
    return {**draft.model_dump(), "source": "ai_estimate"}
