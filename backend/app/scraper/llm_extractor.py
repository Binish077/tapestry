from typing import Optional
from dotenv import load_dotenv
from openai import OpenAI 
from pydantic import BaseModel, Field

from app.scraper.config import ENV_FILE, ScraperSettings
from app.scraper.page_parser import ParsedPage
from app.scraper.prompts import extraction_input, extraction_instructions

class LooseEntity(BaseModel):
    type: str
    name: str
    house: Optional[str] = None  # noqa: UP045
    active_from: Optional[int] = None  # noqa: UP045
    active_to: Optional[int] = None  # noqa: UP045

class LooseRelationship(BaseModel):
    source_key: tuple[str, Optional[int]]
    target_key: tuple[str, Optional[int]]
    type: str
    strength: Optional[int] = None  # noqa: UP045
    valid_from: Optional[int] = None  # noqa: UP045
    valid_to: Optional[int] = None  # noqa: UP045

class LooseBattle(BaseModel):
    key: str
    name: str
    valid_from: Optional[int] = None  # noqa: UP045
    valid_to: Optional[int] = None  # noqa: UP045
    victor_key: Optional[tuple[str, Optional[int]]] = None  # noqa: UP045
    side_1_keys: list[tuple[str, Optional[int]]] = Field(default_factory=list)
    side_2_keys: list[tuple[str, Optional[int]]] = Field(default_factory=list)

class LooseResource(BaseModel):
    key: str
    owner_key: tuple[str, Optional[int]]
    name: str
    type: str
    value: str = ""
    strength: Optional[int] = None  # noqa: UP045

class LooseExtraction(BaseModel):
    entities: list[LooseEntity] = Field(default_factory=list)
    relationships: list[LooseRelationship] = Field(default_factory=list)
    battles: list[LooseBattle] = Field(default_factory=list)
    resources: list[LooseResource] = Field(default_factory=list)

class OpenAIClaimExtractor:
    def __init__(self, settings: ScraperSettings, client: Optional[object] = None) -> None:  # noqa: UP045
        self.settings = settings 
        if client is None:
            load_dotenv(ENV_FILE)
            client = OpenAI()
        self._client = client 
    
    def extract(self, page: ParsedPage) -> LooseExtraction:
        completion = self._client.chat.completions.parse(
            model=self.settings.llm_model,
            messages=[
                {"role": "system", "content": extraction_instructions()},
                {"role": "user", "content": extraction_input(page)}
            ],
            response_format=LooseExtraction,
        )
        parsed = completion.choices[0].messages.parsed 
        if parsed is None:
            raise RuntimeError("model returned no parsed claims")
        return parsed

def claim_lists(extraction: LooseExtraction) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    """Return JSON-ready lists for validate_claims"""
    payload = extraction.model_dump(mode="json")
    return (
        payload["entities"],
        payload["relationships"],
        payload["battles"],
        payload["resources"],
    )