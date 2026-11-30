
import hashlib
import json
import logging
import time

from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import requests

from app.scraper.robots import RobotsChecker, USER_AGENT
from app.scraper.cleaner import clean_html


# --------------------------------------------------
# PROJECT DIRECTORIES
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[2]

URLS_FILE = BASE_DIR / "data" / "urls.txt"
CACHE_DIR = BASE_DIR / "data" / "cache"
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"


# --------------------------------------------------
# CRAWLER CONFIGURATION
# --------------------------------------------------

REQUEST_DELAY = 1.5
MAX_RETRIES = 3

RETRY_STATUS_CODES = {429, 500, 502, 503, 504}


# --------------------------------------------------
# LOGGING
# --------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# DOCUMENTATION CRAWLER
# --------------------------------------------------

class DocumentationCrawler:

    def __init__(self, refresh=False):

        self.refresh = refresh

        self.session = requests.Session()

        self.session.headers.update({
            "User-Agent": USER_AGENT,
            "Accept": "text/html"
        })

        self.robots = RobotsChecker()

        self.last_request_time = {}

        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

        self.stats = {
            "total_input_urls": 0,
            "unique_urls": 0,
            "duplicates": 0,
            "successful": 0,
            "broken": 0,
            "blocked": 0,
            "failed": 0,
            "cached": 0,
            "updated": 0
        }

    # --------------------------------------------------
    # URL NORMALIZATION
    # --------------------------------------------------

    @staticmethod
    def normalize_url(url):
        """
        Normalize URLs to avoid indexing the same page twice.

        - Removes URL fragments.
        - Removes trailing slashes except for root URLs.
        - Converts scheme and domain to lowercase.
        """

        parsed = urlsplit(url.strip())

        if parsed.scheme not in ("http", "https"):
            raise ValueError(
                "Only HTTP and HTTPS URLs are allowed"
            )

        if not parsed.netloc:
            raise ValueError("Invalid URL")

        # Remove trailing slash while preserving root URL.
        path = parsed.path.rstrip("/") or "/"

        return urlunsplit((
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            path,
            parsed.query,
            ""
        ))

    # --------------------------------------------------
    # CACHE FILE IDENTIFIER
    # --------------------------------------------------

    @staticmethod
    def get_file_id(url):
        """
        Generate a stable filename from a URL.
        """

        return hashlib.sha256(
            url.encode("utf-8")
        ).hexdigest()

    # --------------------------------------------------
    # READ URLS AND REMOVE DUPLICATES
    # --------------------------------------------------

    def read_urls(self, file_path=None):
        """
        Read URLs and remove duplicates.

        Uses the current URLS_FILE when no file path
        is explicitly provided.
        """

        if file_path is None:
            file_path = URLS_FILE

        urls = []

        with open(file_path, "r", encoding="utf-8") as file:

            for line in file:

                url = line.strip()

                if not url or url.startswith("#"):
                    continue

                urls.append(url)

        self.stats["total_input_urls"] = len(urls)

        unique_urls = []
        seen = set()

        for original_url in urls:

            try:

                normalized = self.normalize_url(
                    original_url
                )

            except ValueError as exc:

                logger.warning(
                    "Invalid URL %s: %s",
                    original_url,
                    exc
                )

                self.stats["failed"] += 1

                continue

            if normalized in seen:

                logger.info(
                    "Duplicate URL skipped: %s",
                    original_url
                )

                self.stats["duplicates"] += 1

                continue

            seen.add(normalized)

            unique_urls.append(normalized)

        self.stats["unique_urls"] = len(unique_urls)

        return unique_urls

    # --------------------------------------------------
    # CACHE PATHS
    # --------------------------------------------------

    def get_cache_paths(self, url):

        file_id = self.get_file_id(url)

        html_path = CACHE_DIR / f"{file_id}.html"

        metadata_path = CACHE_DIR / f"{file_id}.json"

        return html_path, metadata_path

    # --------------------------------------------------
    # LOAD CACHE
    # --------------------------------------------------

    def load_cache(self, url):

        html_path, metadata_path = self.get_cache_paths(url)

        if not html_path.exists():
            return None

        if not metadata_path.exists():
            return None

        try:

            html = html_path.read_text(
                encoding="utf-8"
            )

            metadata = json.loads(
                metadata_path.read_text(
                    encoding="utf-8"
                )
            )

            return {
                "html": html,
                "metadata": metadata
            }

        except (OSError, ValueError) as exc:

            logger.warning(
                "Cache could not be read for %s: %s",
                url,
                exc
            )

            return None

    # --------------------------------------------------
    # SAVE CACHE
    # --------------------------------------------------

    def save_cache(self, url, html, metadata):

        html_path, metadata_path = self.get_cache_paths(url)

        html_path.write_text(
            html,
            encoding="utf-8"
        )

        metadata_path.write_text(
            json.dumps(metadata, indent=2),
            encoding="utf-8"
        )

    # --------------------------------------------------
    # RATE LIMITING
    # --------------------------------------------------

    def rate_limit(self, url):
        """
        Maintain a delay between requests to the same host.
        """

        host = urlsplit(url).netloc

        previous_request = self.last_request_time.get(host)

        if previous_request is not None:

            elapsed = time.monotonic() - previous_request

            remaining = REQUEST_DELAY - elapsed

            if remaining > 0:
                time.sleep(remaining)

        self.last_request_time[host] = time.monotonic()

    # --------------------------------------------------
    # DOWNLOAD PAGE
    # --------------------------------------------------

    def download_page(self, url, cached=None):
        """
        Download a page with caching, conditional requests
        and retry handling.
        """

        headers = {}

        if cached and not self.refresh:

            metadata = cached["metadata"]

            etag = metadata.get("etag")

            last_modified = metadata.get("last_modified")

            if etag:
                headers["If-None-Match"] = etag

            if last_modified:
                headers["If-Modified-Since"] = last_modified

            # Reuse cache when the server does not provide
            # ETag or Last-Modified validators.
            if not etag and not last_modified:

                logger.info(
                    "Using existing cache: %s",
                    url
                )

                return cached["html"], metadata, "cached"

        for attempt in range(MAX_RETRIES):

            try:

                self.rate_limit(url)

                response = self.session.get(
                    url,
                    headers=headers,
                    timeout=(10, 30),
                    allow_redirects=True
                )

                # Page has not changed.
                if response.status_code == 304:

                    logger.info(
                        "Page unchanged: %s",
                        url
                    )

                    return (
                        cached["html"],
                        cached["metadata"],
                        "cached"
                    )

                # Retry temporary server failures.
                if response.status_code in RETRY_STATUS_CODES:

                    if attempt == MAX_RETRIES - 1:
                        response.raise_for_status()

                    retry_after = response.headers.get(
                        "Retry-After"
                    )

                    try:
                        wait_time = float(retry_after)

                    except (TypeError, ValueError):
                        wait_time = 2 ** attempt

                    time.sleep(min(wait_time, 30))

                    continue

                response.raise_for_status()

                content_type = response.headers.get(
                    "Content-Type", ""
                ).lower()

                if "text/html" not in content_type:

                    raise ValueError(
                        f"Unexpected content type: {content_type}"
                    )

                html = response.text

                metadata = {
                    "url": url,
                    "final_url": response.url,
                    "etag": response.headers.get("ETag"),
                    "last_modified": response.headers.get(
                        "Last-Modified"
                    ),
                    "content_type": content_type,
                    "status_code": response.status_code,
                    "fetched_at": time.time()
                }

                self.save_cache(
                    url,
                    html,
                    metadata
                )

                return html, metadata, "downloaded"

            except requests.HTTPError as exc:

                status = (
                    exc.response.status_code
                    if exc.response is not None
                    else None
                )

                if status == 404:
                    raise

                if status not in RETRY_STATUS_CODES:
                    raise

                if attempt == MAX_RETRIES - 1:
                    raise

                time.sleep(2 ** attempt)

            except (
                requests.ConnectionError,
                requests.Timeout
            ):

                if attempt == MAX_RETRIES - 1:
                    raise

                time.sleep(2 ** attempt)

        raise RuntimeError(
            f"Could not download {url}"
        )

    # --------------------------------------------------
    # SCRAPE INDIVIDUAL PAGE
    # --------------------------------------------------

    def scrape_page(self, url):

        logger.info(
            "Processing: %s",
            url
        )

        # Check robots.txt before accessing the page.
        if not self.robots.can_fetch(url):

            logger.warning(
                "Robots.txt disallows: %s",
                url
            )

            self.stats["blocked"] += 1

            return None

        cached = self.load_cache(url)

        try:

            html, metadata, status = self.download_page(
                url,
                cached
            )

            if status == "cached":

                self.stats["cached"] += 1

            elif cached:

                self.stats["updated"] += 1

            # Extract structured content.
            document = clean_html(
                html=html,
                url=url
            )

            if not document["blocks"]:

                raise ValueError(
                    "No documentation content could be extracted"
                )

            # Calculate content hash for change detection.
            content_json = json.dumps(
                document["blocks"],
                ensure_ascii=False,
                sort_keys=True
            )

            content_hash = hashlib.sha256(
                content_json.encode("utf-8")
            ).hexdigest()

            document["content_hash"] = content_hash

            document["crawl_metadata"] = {
                "fetch_status": status,
                "http_status": metadata.get("status_code"),
                "fetched_at": metadata.get("fetched_at")
            }

            file_id = self.get_file_id(url)

            output_path = PROCESSED_DIR / f"{file_id}.json"

            # Avoid rewriting unchanged processed content.
            existing_hash = None

            if output_path.exists():

                try:

                    existing_document = json.loads(
                        output_path.read_text(
                            encoding="utf-8"
                        )
                    )

                    existing_hash = existing_document.get(
                        "content_hash"
                    )

                except (OSError, ValueError):
                    pass

            if existing_hash != content_hash:

                output_path.write_text(
                    json.dumps(
                        document,
                        indent=2,
                        ensure_ascii=False
                    ),
                    encoding="utf-8"
                )

                logger.info(
                    "Saved processed document: %s",
                    output_path
                )

            self.stats["successful"] += 1

            return document

        except requests.HTTPError as exc:

            status = (
                exc.response.status_code
                if exc.response is not None
                else None
            )

            if status == 404:

                self.stats["broken"] += 1

                logger.error(
                    "Broken URL (404): %s",
                    url
                )

            else:

                self.stats["failed"] += 1

                logger.exception(
                    "HTTP error: %s",
                    url
                )

            return None

        except Exception:

            self.stats["failed"] += 1

            logger.exception(
                "Failed to scrape: %s",
                url
            )

            return None

    # --------------------------------------------------
    # RUN CRAWLER
    # --------------------------------------------------

    def run(self):

        urls = self.read_urls()

        documents = []

        for url in urls:

            document = self.scrape_page(url)

            if document:
                documents.append(document)

        logger.info(
            "Scraping completed. Statistics: %s",
            json.dumps(self.stats, indent=2)
        )

        return documents


# --------------------------------------------------
# MAIN
# --------------------------------------------------

if __name__ == "__main__":

    crawler = DocumentationCrawler()

    documents = crawler.run()

    print("\n========== SCRAPING SUMMARY ==========")

    print(
        json.dumps(
            crawler.stats,
            indent=2
        )
    )

    print(
        f"\nSuccessfully extracted {len(documents)} documents."
    )
