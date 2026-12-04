# extract article title, canonical URL, headings, links, and clean article text while excluding navigation and boilerplate.
from typing import Optional

from bs4 import BeautifulSoup
from pydantic import BaseModel, Field

from app.scraper.config import ScraperSettings
from app.scraper.wiki_client import WikiClient

class PageParserError(Exception):
    """The wiki payload did not contain a parsed article."""

class ParsedPage(BaseModel):
    title: str = Field(min_length=1)
    url: str = Field(min_length=1)
    headings: list[str]
    links: list[str]
    text: str 

def fetch_and_parse(title: str, settings: ScraperSettings) -> ParsedPage:
    """Fetch one cached article and return its cleaned page."""
    with WikiClient(settings) as client:
        payload = client.fetch_parse(title)
        return parse_api_response(payload, client.article_url(title))

def parse_api_response(payload: dict, url: str) -> ParsedPage:
    """Read a formatversion=2 action=parse response."""
    parse = payload.get("parse")
    if not isinstance(parse, dict):
        raise PageParserError("response did not include a parsed page")
    
    raw_title = parse.get("displaytitle") or parse.get("title")
    if not isinstance(parse, dict):
        raise PageParserError("parsed page did not include a title")
    
    return ParsedPage(
        title=_plain_text(raw_title),
        url=url,
        headings=_headings(parse.get("sections", [])),
        links=_article_links(parse.get("links", [])),
        text=html_to_text(parse.get("text", "")),
    )

def html_to_text(html: str) -> str:
    """Keep the prose and infobox, and drop wiki chrome."""
    soup = BeautifulSoup(html, "html.parser")
    for node in soup.select("script, style, .mw-editsection, .toc, .navbox, .catlinks, sup.reference"):
        node.decompose()
    
    lines = [line.strip() for line in soup.get_text("\n").splitlines()]
    compact: list[str] = []
    for line in lines:
        if line == "" and (not compact or compact[-1] == ""):
            continue
        compact.append(line)
    return "\n".join(compact).strip()

def _plain_text(value: str) -> str:
    return BeautifulSoup(value, "html.parser").get_text(" ", strip=True)

def _headings(sections: object) -> list[str]:
    if not isinstance(sections, list):
        return []
    headings: list[str] = []
    for section in sections:
        if not isinstance(section, dict) or not isinstance(section.get("line"), str):
            continue
        heading = _plain_text(section["line"])
        if heading:
            headings.append(heading)
    return headings

def _article_links(links: object) -> list[str]:
    if not isinstance(links, list):
        return []
    titles: list[str] = []
    seen: set[str] = set()
    for link in links:
        title = _main_article_title(link)
        if title is None or title in seen:
            continue 
        seen.add(title)
        titles.append(title)
    return titles

def _main_article_title(link: object) -> Optional[str]:  # noqa: UP045
    if not isinstance(link, dict) or link.get("ns") != 0 or link.get("exists") is False:
        return None
    title = link.get("title")
    if not isinstance(title, str) or not title:
        return None
    return title