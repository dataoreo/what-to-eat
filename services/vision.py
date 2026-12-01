"""Transient Gemini-based recognition of ingredients in a grocery photo."""

from __future__ import annotations

import os
from io import BytesIO
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image, ImageOps
from pydantic import BaseModel, Field


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

MODEL_NAME = os.getenv("GEMINI_VISION_MODEL", "gemini-3.5-flash-lite")
MAX_IMAGE_BYTES = 12 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
MAX_IMAGE_EDGE = 1600
SUPPORTED_FORMATS = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}


class IngredientCandidate(BaseModel):
    name: str = Field(description="사진에서 식별한 식재료의 짧은 한국어 이름")


class IngredientRecognition(BaseModel):
    ingredients: list[IngredientCandidate] = Field(
        description="사진에서 실제로 확인할 수 있는 서로 다른 식재료 목록"
    )


def _prepare_image(image_bytes: bytes, declared_mime_type: str) -> bytes:
    if not image_bytes:
        raise ValueError("이미지 파일이 비어 있습니다.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise ValueError("사진은 12MB 이하로 올려 주세요.")

    try:
        with Image.open(BytesIO(image_bytes)) as source:
            detected_mime_type = SUPPORTED_FORMATS.get(source.format or "")
            if detected_mime_type is None:
                raise ValueError("JPEG, PNG, WebP 사진만 지원합니다.")
            if declared_mime_type not in ("", detected_mime_type):
                raise ValueError("파일 형식과 이미지 데이터가 일치하지 않습니다.")
            if source.width * source.height > MAX_IMAGE_PIXELS:
                raise ValueError("사진 해상도가 너무 큽니다. 더 작은 사진을 선택해 주세요.")

            image = ImageOps.exif_transpose(source).copy()
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError("읽을 수 있는 이미지 파일을 선택해 주세요.") from exc

    image.thumbnail((MAX_IMAGE_EDGE, MAX_IMAGE_EDGE), Image.Resampling.LANCZOS)
    if image.mode == "RGBA":
        background = Image.new("RGB", image.size, "white")
        background.paste(image, mask=image.getchannel("A"))
        image = background
    else:
        image = image.convert("RGB")

    output = BytesIO()
    image.save(output, format="JPEG", quality=85, optimize=True)
    return output.getvalue()


def recognize_ingredients(image_bytes: bytes, mime_type: str = "") -> list[str]:
    """Return candidate ingredient names; callers should ask users to confirm."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY가 설정되지 않았습니다.")

    prepared_image = _prepare_image(image_bytes, mime_type)
    prompt = """이 사진은 장을 본 식품을 펼쳐 놓은 사진일 수 있습니다.
사진에서 시각적으로 확인할 수 있는 식재료 후보만 한국어 일반명으로 나열하세요.
포장에 적힌 상품명보다 조리에 사용할 식재료 이름을 우선하세요.
같은 재료가 여러 개 보여도 이름은 한 번만 반환하세요.
사진에 보이지 않거나 식별이 불확실한 재료를 추측해서 추가하지 마세요.
그릇, 도구, 비식품은 제외하고, 수량이나 보유 여부는 추정하지 마세요."""

    client = genai.Client(api_key=api_key)
    try:
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=[
                prompt,
                types.Part.from_bytes(data=prepared_image, mime_type="image/jpeg"),
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=IngredientRecognition,
                temperature=0,
            ),
        )
        parsed = response.parsed
        if parsed is None:
            raise ValueError("사진에서 재료 후보를 읽지 못했습니다. 다른 사진으로 다시 시도해 주세요.")

        unique_names = []
        seen = set()
        for candidate in parsed.ingredients:
            name = " ".join(candidate.name.split())
            if name and name not in seen:
                unique_names.append(name)
                seen.add(name)
        return unique_names
    finally:
        client.close()
