"""Find edition pages in the five 京报网 newspaper archives."""

from dataclasses import dataclass
from html.parser import HTMLParser
import re
from time import time_ns
from typing import Optional
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit

from crawler_http import fetch


@dataclass(frozen=True)
class Paper:
    name: str
    archive: str


PAPERS = {
    "bjrb": Paper("北京日报", "https://www.bjd.com.cn/bjrb"),
    "bjwb": Paper("北京晚报", "https://bjrbdzb.bjd.com.cn/bjwb"),
    "fzxb": Paper("北京城市副中心报", "https://bjrbdzb.bjd.com.cn/fzxb"),
    "bjsb": Paper("北京商报", "https://bjsbdzb.bjd.com.cn/bjsb"),
    "bjqn": Paper("北京青年报", "https://bqbdzb.bjd.com.cn/bjqn"),
}


@dataclass(frozen=True)
class Page:
    number: str
    pdf_url: Optional[str]
    image_url: Optional[str]


class EditionParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pdf_links = []
        self.image_links = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        classes = (attrs.get("class") or "").split()
        if "nav-panel-heading" in classes:
            self.pdf_links.append(attrs.get("pdf_href"))
        if tag == "img" and "lazy-img" in classes:
            self.image_links.append(attrs.get("data-source"))


def read_page_links(edition_url, edition_date, links, *, pdf=False):
    edition = urlsplit(edition_url)
    issue_dir = edition.path.rsplit("/", 1)[0]
    asset_path = re.compile(rf"{re.escape(issue_dir)}/(\d{{8}})_(\d+)/[^/]+")
    pages = {}
    for link in links:
        if not link:
            continue

        link = link.strip()
        if pdf and link.startswith("../"):
            # The publisher's PDF button resolves these from inside the issue.
            link = "./" + link[3:]
        url = urljoin(edition_url, link)
        asset = urlsplit(url)
        match = asset_path.fullmatch(asset.path)
        if (
            asset.scheme != "https"
            or asset.netloc != edition.netloc
            or not match
            or match[1] != edition_date
        ):
            raise ValueError(f"Unexpected asset in edition {edition_date}: {url}")

        number = match[2]
        if number in pages and pages[number] != url:
            raise ValueError(f"Conflicting assets for page {number} in edition {edition_date}")
        pages[number] = url
    return pages


def issue_url(paper, issue_date):
    edition_date = f"{issue_date:%Y%m%d}"
    return f"{paper.archive}/mobile/{issue_date:%Y}/{edition_date}/{edition_date}_m.html"


def fetch_edition(edition_url):
    try:
        return fetch(edition_url)
    except HTTPError as error:
        if error.code not in {500, 502, 503, 504}:
            raise
        # The publisher links to the same edition with a timestamp query.
        return fetch(f"{edition_url}?v={time_ns() // 1_000_000}")


def load_issue(paper, issue_date):
    """Return a dated edition in publisher order, or an empty list for a missing issue."""
    edition_date = f"{issue_date:%Y%m%d}"
    edition_url = issue_url(paper, issue_date)
    expected = urlsplit(edition_url)
    try:
        response_url, body = fetch_edition(edition_url)
    except HTTPError as error:
        error_url = urlsplit(error.geturl())._replace(query="", fragment="")
        if error.code in {404, 410} and error_url == expected:
            return []
        raise

    if urlsplit(response_url)._replace(query="", fragment="") != expected:
        raise ValueError(f"{paper.name} redirected edition {issue_date} to {response_url}")

    parser = EditionParser()
    parser.feed(body.decode("utf-8-sig", errors="replace"))
    parser.close()
    images = read_page_links(response_url, edition_date, parser.image_links)
    pdfs = read_page_links(response_url, edition_date, parser.pdf_links, pdf=True)
    available = images.keys() | pdfs.keys()
    if not available or len(available) < max(len(parser.image_links), len(parser.pdf_links)):
        raise ValueError(f"{paper.name} edition {issue_date} is missing page assets")

    numbers = list(images or pdfs)
    # Place PDF-only pages by their number without moving any of the scans.
    for number in sorted(pdfs.keys() - numbers, key=int):
        position = next(
            (index for index, other in enumerate(numbers) if int(other) > int(number)),
            len(numbers),
        )
        numbers.insert(position, number)
    return [Page(number, pdfs.get(number), images.get(number)) for number in numbers]
