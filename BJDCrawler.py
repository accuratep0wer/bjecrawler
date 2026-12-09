#!/usr/bin/env python3
"""Download page PDFs and merge daily 京报网 editions."""

import argparse
from datetime import date, datetime
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from zoneinfo import ZoneInfo

import img2pdf
import pikepdf

from bjd_sources import PAPERS, issue_url, load_issue
from crawler_http import fetch


DOWNLOAD_ERRORS = (OSError, ValueError, img2pdf.ImageOpenError, pikepdf.PdfError)


def download_page(page):
    if page.pdf_url:
        try:
            url, contents = fetch(page.pdf_url, attempts=3)
            with pikepdf.Pdf.open(BytesIO(contents), attempt_recovery=False) as pdf:
                if len(pdf.pages) != 1:
                    raise ValueError("Expected a single-page PDF")
        except HTTPError as error:
            if not page.image_url or error.code == 429:
                raise
        except DOWNLOAD_ERRORS:
            if not page.image_url:
                raise
        else:
            return url, "pdf", contents

    url, image = fetch(page.image_url)
    return url, "image", img2pdf.convert(image)


def download_issue(paper_id, issue_date, output_dir):
    paper = PAPERS[paper_id]
    day_dir = output_dir / str(issue_date)
    issue_dir = day_dir / paper_id
    filename = f"{paper_id}_{issue_date:%Y%m%d}.pdf"
    merged_file = issue_dir / filename
    if merged_file.is_file():
        print(f"Already downloaded {paper.name} {issue_date}: {merged_file}")
        return merged_file

    pages = load_issue(paper, issue_date)
    if not pages:
        print(f"No {paper.name} edition available for {issue_date}.")
        return None

    day_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=day_dir) as temporary:
        staged_issue = Path(temporary) / paper_id
        staged_pages = staged_issue / "pages"
        staged_pages.mkdir(parents=True)
        sources = {
            "paper": paper.name,
            "date": str(issue_date),
            "edition_url": issue_url(paper, issue_date),
            "merged_pdf": filename,
            "pages": [],
        }
        with pikepdf.Pdf.new() as merged:
            for page in pages:
                page_file = staged_pages / f"{page.number}.pdf"
                try:
                    url, kind, contents = download_page(page)
                    page_file.write_bytes(contents)
                    with pikepdf.Pdf.open(page_file) as pdf:
                        merged.pages.extend(pdf.pages)
                except DOWNLOAD_ERRORS as error:
                    raise ValueError(f"Page {page.number}: {error}") from error
                sources["pages"].append({
                    "page": page.number,
                    "source_url": url,
                    "source_type": kind,
                    "page_pdf": f"pages/{page_file.name}",
                })
            merged.docinfo["/Title"] = f"{paper.name} {issue_date}"
            merged.save(staged_issue / filename)

        (staged_issue / "sources.json").write_text(
            json.dumps(sources, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        try:
            staged_issue.rename(issue_dir)
        except OSError:
            if not merged_file.is_file():
                raise

    print(f"Saved {len(pages)} pages for {paper.name} {issue_date}: {merged_file}")
    return merged_file


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--date", type=date.fromisoformat, help="issue date (defaults to today in Beijing)"
    )
    parser.add_argument("--output-dir", type=Path, default=Path.cwd(), help="destination directory")
    parser.add_argument(
        "--paper", choices=PAPERS, action="append", help="repeat for multiple papers (defaults to all five)"
    )
    args = parser.parse_args()
    issue_date = args.date or datetime.now(ZoneInfo("Asia/Shanghai")).date()

    exit_code = 0
    for paper_id in dict.fromkeys(args.paper or PAPERS):
        try:
            download_issue(paper_id, issue_date, args.output_dir)
        except DOWNLOAD_ERRORS as error:
            print(
                f"Could not download {PAPERS[paper_id].name} for {issue_date}: {error}",
                file=sys.stderr,
            )
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
