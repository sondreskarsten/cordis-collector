"""CORDIS bulk data download client.

Downloads zip archives from ``cordis.europa.eu/data/`` containing
CSV tables (project, organization, euroSciVoc, legalBasis, topics,
webLink, projectDeliverables, projectPublications, reportSummaries).

Each framework programme has its own zip at a predictable URL pattern::

    https://cordis.europa.eu/data/cordis-{PROGRAMME}projects-csv.zip

where PROGRAMME is one of HORIZON, h2020, fp7, fp6, fp5, fp4.

This module handles only network I/O.  It does not parse CSV, manage
state, or interact with GCS.
"""

import hashlib
import time
import requests


BASE = "https://cordis.europa.eu/data"

PROGRAMMES = [
    "HORIZON",
    "h2020",
    "fp7",
    "fp6",
    "fp5",
    "fp4",
]


class CordisClient:
    """HTTP client for CORDIS bulk downloads.

    Args:
        delay: Seconds between requests.  Default ``1.0``.

    Attributes:
        request_count: Running total of HTTP requests made.
    """

    def __init__(self, delay=1.0):
        self.delay = delay
        self.request_count = 0
        self._session = requests.Session()

    def download_zip(self, programme):
        """Download a programme's CSV zip archive.

        Args:
            programme: One of HORIZON, h2020, fp7, fp6, fp5, fp4.

        Returns:
            Tuple of ``(zip_bytes, sha256_hex, url)`` or
            ``(None, None, url)`` if 404.
        """
        url = f"{BASE}/cordis-{programme}projects-csv.zip"
        self.request_count += 1
        r = self._session.get(url, timeout=300)
        time.sleep(self.delay)

        if r.status_code == 404:
            return None, None, url
        r.raise_for_status()

        sha = hashlib.sha256(r.content).hexdigest()
        return r.content, sha, url

    def head_zip(self, programme):
        """HEAD request for a programme's zip to get last-modified and size.

        Args:
            programme: Programme code string.

        Returns:
            Dict with ``last_modified``, ``content_length``, ``url``.
        """
        url = f"{BASE}/cordis-{programme}projects-csv.zip"
        self.request_count += 1
        r = self._session.head(url, timeout=30)
        time.sleep(self.delay)

        return {
            "url": url,
            "status": r.status_code,
            "last_modified": r.headers.get("Last-Modified"),
            "content_length": r.headers.get("Content-Length"),
        }
