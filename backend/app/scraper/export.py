import json
from pathlib import Path

from app.scraper.config import ScraperSettings
from app.scraper.schemas import ValidationResult

def export_result(result: ValidationResult, settings: ScraperSettings) -> None:
    """write accepted claims and review items as stable json"""
    _write(settings.staging_path, result.accepted.model_dump(mode="json"))
    _write(
        settings.review_path,
        [item.model_dump(mode="json") for item in result.review],
    )

def _write(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True)
    path.write_text(text + "\n", encoding="utf-8")