"""Find the official EIA releases and load a pair of workbooks."""
import asyncio
import httpx
import re
from calendar import month_name
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

RELEASE_URL = "https://www.eia.gov/electricity/data/eia860m/"
EIA_HOSTS = {"www.eia.gov", "eia.gov"}
MONTH_NUMBERS = {name.lower(): i for i, name in enumerate(month_name) if i}
MONTH_PATTERN = "|".join(MONTH_NUMBERS)
RELEASE_FILE = re.compile(rf"({MONTH_PATTERN})[_ -]+generator[_ -]*(\d{{4}})\.xlsx?$", re.I)


@dataclass(frozen=True)
class Release:
    month: str
    source: str


class _ReleaseLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a" and (href := dict(attrs).get("href")):
            self.links.append(urljoin(RELEASE_URL, href))


def source_month(source: str) -> str | None:
    path = unquote(urlsplit(source).path) if source.lower().startswith(("http://", "https://")) else source
    filename = path.replace("\\", "/").rsplit("/", 1)[-1]
    if match := RELEASE_FILE.fullmatch(filename):
        month, year = match.groups()
        return f"{year}-{MONTH_NUMBERS[month.lower()]:02d}"
    if match := re.search(r"(?<!\d)(\d{4})[-_](0[1-9]|1[0-2])(?!\d)", filename):
        return "-".join(match.groups())
    return None


def discover_releases(html: str) -> list[Release]:
    parser = _ReleaseLinks()
    parser.feed(html)
    releases = {}
    for link in parser.links:
        url = urlsplit(link)
        if (url.scheme == "https" and url.hostname in EIA_HOSTS
                and url.path.startswith("/electricity/data/eia860m/")
                and RELEASE_FILE.fullmatch(unquote(url.path.rsplit("/", 1)[-1]))):
            month = source_month(link)
            releases.setdefault(month, Release(month, link))
    return [releases[month] for month in sorted(releases, reverse=True)]


async def select_releases(client, options: dict) -> tuple[Release, Release]:
    sources = options.get("current_source"), options.get("previous_source")
    months = options.get("current_month"), options.get("previous_month")
    if any(sources) or any(months):
        if not all(sources):
            raise ValueError("Provide both current_source and previous_source for a manual comparison.")
        resolved = [month or source_month(source) for source, month in zip(sources, months)]
        if not all(month and re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month) for month in resolved):
            raise ValueError("Specify current_month and previous_month as YYYY-MM for undated filenames.")
        if resolved[0] <= resolved[1]:
            raise ValueError("current_month must be later than previous_month.")
        return Release(resolved[0], sources[0]), Release(resolved[1], sources[1])

    offset = int(options.get("target_months_back", 0))
    if offset < 0:
        raise ValueError("target_months_back must be nonnegative.")
    html = (await client.get_bytes(RELEASE_URL)).decode("utf-8-sig")
    releases = discover_releases(html)
    if offset + 1 >= len(releases):
        raise ValueError("The official EIA page does not list two releases at this offset.")
    candidates = releases[offset:]
    failures = []
    for index in range(len(candidates) - 1):
        current, previous = candidates[index], candidates[index + 1]
        try:
            # Confirm the newest workbook is actually published and reachable before selecting it.
            await client.get_bytes(current.source)
            return current, previous
        except (httpx.HTTPError, ValueError) as error:
            failures.append(f"{current.month}: {type(error).__name__}: {error}")
    if failures:
        raise RuntimeError("No downloadable EIA-860M release pair found; " + "; ".join(failures))
    raise ValueError("The official EIA page does not list two releases at this offset.")


async def load_workbook(client, release: Release, *, at_home: bool = False) -> bytes:
    url = urlsplit(release.source)
    if url.scheme in {"http", "https"}:
        if at_home:
            if (url.scheme != "https" or url.hostname not in EIA_HOSTS
                    or url.username is not None or url.port not in {None, 443}
                    or not url.path.startswith("/electricity/data/eia860m/")):
                raise ValueError("Apify cloud runs accept only official EIA-860M workbook URLs.")
            if not RELEASE_FILE.fullmatch(unquote(url.path.rsplit("/", 1)[-1])):
                raise ValueError("Expected an official EIA-860M workbook filename.")
        return await client.get_bytes(release.source)
    if at_home:
        raise ValueError("Local workbook paths are only available in local runs.")
    return await asyncio.to_thread(Path(release.source).read_bytes)
