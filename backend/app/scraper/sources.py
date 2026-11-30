# curated starting URLs and source/canon metadata for Dance of the Dragons pages.
import json
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

class SourcePage(BaseModel):
    title: str = Field(min_length=1)
    category: Optional[str] = None 

def load_source_pages(path: Path) -> list[SourcePage]:
    document = json.loads(path.read_text(encoding="utf-8"))
    return [SourcePage.model_validate(page) for page in document["pages"]]