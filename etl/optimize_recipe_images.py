"""Create local WebP thumbnails for oversized recipe images in MySQL."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
import hashlib
import json
from pathlib import Path
import random
import sys
import time

import requests
from PIL import Image, ImageOps

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from services.recommend import get_connection


OUTPUT_DIR = BASE_DIR / "data" / "processed" / "recipe_thumbnails"
MANIFEST_PATH = OUTPUT_DIR / "manifest.json"
MAX_EDGE = 1200
MAX_WORKERS = 4
MAX_RETRIES = 3


def load_recipe_images() -> list[dict[str, str]]:
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            """SELECT recipe_id, image_url
               FROM recipes
               WHERE image_url IS NOT NULL AND image_url <> ''"""
        )
        return cursor.fetchall()
    finally:
        cursor.close()
        connection.close()


def optimize_image(url: str) -> dict:
    filename = hashlib.sha256(url.encode("utf-8")).hexdigest()[:24] + ".webp"
    target = OUTPUT_DIR / filename
    if target.is_file():
        with Image.open(target) as image:
            return {
                "filename": filename,
                "source_dimensions": None,
                "thumbnail_dimensions": image.size,
                "source_bytes": None,
                "thumbnail_bytes": target.stat().st_size,
                "cached": True,
            }

    last_error = None
    for attempt in range(MAX_RETRIES):
        try:
            response = requests.get(url, timeout=(10, 45))
            response.raise_for_status()
            source_bytes = response.content

            with Image.open(BytesIO(source_bytes)) as source:
                source_dimensions = source.size
                image = ImageOps.exif_transpose(source)
                if max(image.size) <= MAX_EDGE:
                    return {
                        "filename": None,
                        "source_dimensions": source_dimensions,
                        "thumbnail_dimensions": source_dimensions,
                        "source_bytes": len(source_bytes),
                        "thumbnail_bytes": len(source_bytes),
                        "cached": False,
                    }

                if image.mode not in ("RGB", "RGBA"):
                    image = image.convert("RGBA" if "transparency" in image.info else "RGB")
                image.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
                temp_path = target.with_suffix(".tmp")
                image.save(temp_path, format="WEBP", quality=82, method=6)
                temp_path.replace(target)

            return {
                "filename": filename,
                "source_dimensions": source_dimensions,
                "thumbnail_dimensions": image.size,
                "source_bytes": len(source_bytes),
                "thumbnail_bytes": target.stat().st_size,
                "cached": False,
            }
        except (requests.RequestException, OSError, ValueError) as exc:
            last_error = str(exc)
            if attempt < MAX_RETRIES - 1:
                time.sleep((2 ** attempt) + random.uniform(0, 0.5))

    raise RuntimeError(last_error or "Image conversion failed")


def save_manifest(manifest: dict[str, str]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    temp_path = MANIFEST_PATH.with_suffix(".tmp")
    temp_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    temp_path.replace(MANIFEST_PATH)


def main() -> None:
    rows = load_recipe_images()
    ids_by_url: dict[str, list[str]] = {}
    for row in rows:
        ids_by_url.setdefault(row["image_url"], []).append(str(row["recipe_id"]))

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, str] = {}
    optimized = 0
    unchanged = 0
    failures: list[dict[str, str]] = []
    results = {}

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(optimize_image, url): url for url in ids_by_url}
        for completed, future in enumerate(as_completed(futures), start=1):
            url = futures[future]
            try:
                result = future.result()
                results[url] = result
                if result["filename"]:
                    optimized += 1
                    for recipe_id in ids_by_url[url]:
                        manifest[recipe_id] = result["filename"]
                else:
                    unchanged += len(ids_by_url[url])
            except Exception as exc:
                failures.append({"url": url, "error": str(exc)})

            if completed % 25 == 0 or completed == len(futures):
                save_manifest(manifest)
                print(
                    f"Processed {completed}/{len(futures)} unique images; "
                    f"optimized={optimized}, unchanged_recipes={unchanged}, "
                    f"failed={len(failures)}",
                    flush=True,
                )

    save_manifest(manifest)
    report = {
        "recipe_count": len(rows),
        "unique_image_count": len(ids_by_url),
        "optimized_unique_images": optimized,
        "unchanged_recipe_images": unchanged,
        "optimized_recipe_count": sum(
            len(ids_by_url[url]) for url, result in results.items() if result["filename"]
        ),
        "failure_count": len(failures),
        "failures": failures,
        "manifest": str(MANIFEST_PATH),
    }
    report_path = OUTPUT_DIR / "report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True))


if __name__ == "__main__":
    main()
