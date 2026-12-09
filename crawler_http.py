"""Fetch assets from the 京报网 e-paper publishers."""

from http.client import responses
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from urllib.error import HTTPError, URLError


def fetch(url, *, attempts=4):
    with TemporaryDirectory() as directory:
        destination = Path(directory) / "response"
        result = run(
            [
                "curl", "--silent", "--show-error", "--location", "--max-redirs", "5",
                "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "10",
                "--max-time", "20", "--retry", str(attempts - 1), "--retry-delay", "1",
                "--output", str(destination), "--write-out", "%{http_code} %{url_effective}",
                "--", url,
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode:
            raise URLError(result.stderr.strip())
        status_text, response_url = result.stdout.split(" ", 1)
        status = int(status_text)
        if not 200 <= status < 300:
            raise HTTPError(response_url, status, responses.get(status, "HTTP error"), None, None)
        return response_url, destination.read_bytes()
