#!/usr/bin/env python3
"""Download the Beijing News (新京报) e-paper as a single PDF."""

import argparse
from datetime import date, datetime
from http.client import HTTPException
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import img2pdf


PUBLISHER = "https://epaper.bjnews.com.cn"
IMAGE_HOSTS = {"epaper.bjnews.com.cn", "epfile.bjnews.com.cn"}
RETRYABLE_STATUS = {408, 500, 502, 503, 504}


def fetch(url):
    request = Request(url, headers={"User-Agent": "bjecrawler/1.0"})
    for attempt in range(4):
        try:
            with urlopen(request, timeout=20) as response:
                return response.geturl(), response.read()
        except HTTPError as error:
            if error.code not in RETRYABLE_STATUS or attempt == 3:
                raise
        except (URLError, TimeoutError, HTTPException):
            if attempt == 3:
                raise
        sleep(2 ** attempt)


def load_issue(issue_date):
    manifest_url = f"{PUBLISHER}/html/{issue_date:%Y}/{issue_date:%Y%m%d}/data.json"
    try:
        response_url, body = fetch(manifest_url)
    except HTTPError as error:
        if error.code in {404, 410}:
            return []
        raise

    # The publisher redirects dates without an edition to its homepage.
    response = urlsplit(response_url)
    if response.hostname == urlsplit(PUBLISHER).hostname and response.path in {
        "", "/", "/index.html"
    }:
        return []

    issue = json.loads(body)
    if not isinstance(issue, list) or not issue:
        raise ValueError(f"Unexpected issue data at {manifest_url}")
    return issue


def download_newspaper(issue_date, output_dir):
    output = output_dir / f"XinJingBao_{issue_date:%Y%m%d}.pdf"
    if output.is_file():
        print(f"Already downloaded: {output}")
        return output

    issue = load_issue(issue_date)
    if not issue:
        print(f"No 新京报 edition published for {issue_date}.")
        return None

    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_dir) as work_dir:
        work_dir = Path(work_dir)
        images = []
        for index, page in enumerate(issue, start=1):
            if not isinstance(page, dict) or page.get("issueDate") != str(issue_date):
                raise ValueError(f"Unexpected issue date on page {index}")

            image_url = page.get("pageImg")
            if not isinstance(image_url, str) or not image_url.strip():
                raise ValueError(f"Missing scan for page {page.get('pageNo', index)}")
            image_url = urlsplit(urljoin(PUBLISHER, image_url))
            if image_url.scheme not in {"http", "https"} or image_url.hostname not in IMAGE_HOSTS:
                raise ValueError(f"Unexpected scan URL for page {page.get('pageNo', index)}")

            image = work_dir / f"{index:03d}"
            _, data = fetch(image_url._replace(scheme="https").geturl())
            image.write_bytes(data)
            images.append(str(image))

        temporary_pdf = work_dir / output.name
        with temporary_pdf.open("wb") as file:
            img2pdf.convert(*images, outputstream=file, title=f"新京报 {issue_date}")
        temporary_pdf.replace(output)

    print(f"Saved {len(images)} pages: {output}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--date", type=date.fromisoformat,
        help="issue date (YYYY-MM-DD, defaults to today in Beijing)",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=Path.cwd(),
        help="destination directory (defaults to the current directory)",
    )
    args = parser.parse_args()
    issue_date = args.date or datetime.now(ZoneInfo("Asia/Shanghai")).date()

    try:
        download_newspaper(issue_date, args.output_dir)
    except (OSError, ValueError, HTTPException, img2pdf.ImageOpenError) as error:
        print(f"Could not download 新京报 for {issue_date}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
