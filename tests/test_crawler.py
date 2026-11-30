
import pytest

import app.scraper.crawler as crawler_module
from app.scraper.crawler import DocumentationCrawler


# --------------------------------------------------
# 1. URL NORMALIZATION
# --------------------------------------------------

def test_normalize_url():
    """Test URL normalization and fragment removal."""

    url = (
        "https://v1-33.docs.kubernetes.io/"
        "docs/concepts/workloads/pods/#section"
    )

    normalized = DocumentationCrawler.normalize_url(url)

    assert normalized == (
        "https://v1-33.docs.kubernetes.io/"
        "docs/concepts/workloads/pods"
    )


def test_normalize_url_removes_trailing_slash():
    """Test removal of trailing slash."""

    url = (
        "https://v1-33.docs.kubernetes.io/"
        "docs/concepts/workloads/pods/"
    )

    normalized = DocumentationCrawler.normalize_url(url)

    assert normalized == (
        "https://v1-33.docs.kubernetes.io/"
        "docs/concepts/workloads/pods"
    )


def test_normalize_url_removes_fragment():
    """Test URL fragment removal."""

    url = (
        "https://v1-33.docs.kubernetes.io/"
        "docs/concepts/services-networking/service/"
        "#defining-a-service"
    )

    normalized = DocumentationCrawler.normalize_url(url)

    assert normalized == (
        "https://v1-33.docs.kubernetes.io/"
        "docs/concepts/services-networking/service"
    )


def test_normalize_root_url():
    """Ensure root URL retains its slash."""

    url = "https://v1-33.docs.kubernetes.io/"

    normalized = DocumentationCrawler.normalize_url(url)

    assert normalized == "https://v1-33.docs.kubernetes.io/"


def test_normalize_url_lowercases_domain():
    """Test scheme and domain normalization."""

    url = (
        "HTTPS://V1-33.DOCS.KUBERNETES.IO/"
        "docs/concepts/workloads/pods"
    )

    normalized = DocumentationCrawler.normalize_url(url)

    assert normalized == (
        "https://v1-33.docs.kubernetes.io/"
        "docs/concepts/workloads/pods"
    )


def test_normalize_url_rejects_invalid_scheme():
    """Only HTTP and HTTPS URLs should be accepted."""

    with pytest.raises(ValueError):
        DocumentationCrawler.normalize_url(
            "ftp://v1-33.docs.kubernetes.io/docs"
        )


def test_normalize_url_rejects_invalid_url():
    """Test invalid URL handling."""

    with pytest.raises(ValueError):
        DocumentationCrawler.normalize_url(
            "https:///docs/concepts/workloads"
        )


# --------------------------------------------------
# 2. DUPLICATE URL HANDLING
# --------------------------------------------------

def test_read_urls_removes_duplicates(tmp_path, monkeypatch):
    """Test duplicate URL removal."""

    urls_file = tmp_path / "urls.txt"

    urls_file.write_text(
        "\n".join([
            (
                "https://v1-33.docs.kubernetes.io/"
                "docs/concepts/workloads/pods/"
            ),
            (
                "https://v1-33.docs.kubernetes.io/"
                "docs/concepts/workloads/pods"
            ),
            (
                "https://v1-33.docs.kubernetes.io/"
                "docs/concepts/services-networking/"
            )
        ]),
        encoding="utf-8"
    )

    monkeypatch.setattr(
        crawler_module,
        "URLS_FILE",
        urls_file
    )

    crawler = DocumentationCrawler()

    urls = crawler.read_urls()

    assert len(urls) == 2
    assert crawler.stats["total_input_urls"] == 3
    assert crawler.stats["unique_urls"] == 2
    assert crawler.stats["duplicates"] == 1

    assert (
        "https://v1-33.docs.kubernetes.io/"
        "docs/concepts/workloads/pods"
    ) in urls


def test_read_urls_ignores_empty_lines_and_comments(
    tmp_path,
    monkeypatch
):
    """Test that blank lines and comments are ignored."""

    urls_file = tmp_path / "urls.txt"

    urls_file.write_text(
        "\n".join([
            (
                "https://v1-33.docs.kubernetes.io/"
                "docs/concepts/workloads/pods"
            ),
            "",
            "# Kubernetes documentation URL",
            (
                "https://v1-33.docs.kubernetes.io/"
                "docs/concepts/services-networking"
            )
        ]),
        encoding="utf-8"
    )

    monkeypatch.setattr(
        crawler_module,
        "URLS_FILE",
        urls_file
    )

    crawler = DocumentationCrawler()

    urls = crawler.read_urls()

    assert len(urls) == 2
    assert crawler.stats["total_input_urls"] == 2
    assert crawler.stats["unique_urls"] == 2


def test_read_urls_skips_invalid_urls(tmp_path, monkeypatch):
    """Test that invalid URLs are skipped."""

    urls_file = tmp_path / "urls.txt"

    urls_file.write_text(
        "\n".join([
            (
                "https://v1-33.docs.kubernetes.io/"
                "docs/concepts/workloads/pods"
            ),
            "ftp://v1-33.docs.kubernetes.io/docs",
            (
                "https://v1-33.docs.kubernetes.io/"
                "docs/concepts/services-networking"
            )
        ]),
        encoding="utf-8"
    )

    monkeypatch.setattr(
        crawler_module,
        "URLS_FILE",
        urls_file
    )

    crawler = DocumentationCrawler()

    urls = crawler.read_urls()

    assert len(urls) == 2
    assert crawler.stats["failed"] == 1
    assert crawler.stats["unique_urls"] == 2


# --------------------------------------------------
# 3. ACTUAL ASSESSMENT URLS
# --------------------------------------------------

def test_actual_assessment_urls_file():
    """Verify duplicate handling in the supplied assessment URLs."""

    crawler = DocumentationCrawler()

    urls = crawler.read_urls()

    assert crawler.stats["total_input_urls"] == 13
    assert crawler.stats["duplicates"] == 1
    assert crawler.stats["unique_urls"] == 12
    assert len(urls) == 12

    # Fragments should be removed.
    assert all("#" not in url for url in urls)

    # No duplicate normalized URLs should remain.
    assert len(urls) == len(set(urls))


# --------------------------------------------------
# 4. CACHE IDENTIFIER TESTS
# --------------------------------------------------

def test_get_file_id_is_deterministic():
    """Same URL should generate the same cache ID."""

    url = (
        "https://v1-33.docs.kubernetes.io/"
        "docs/concepts/workloads/pods"
    )

    first_id = DocumentationCrawler.get_file_id(url)
    second_id = DocumentationCrawler.get_file_id(url)

    assert first_id == second_id


def test_get_file_id_is_unique():
    """Different URLs should generate different cache IDs."""

    first_id = DocumentationCrawler.get_file_id(
        "https://v1-33.docs.kubernetes.io/"
        "docs/concepts/workloads/pods"
    )

    second_id = DocumentationCrawler.get_file_id(
        "https://v1-33.docs.kubernetes.io/"
        "docs/concepts/services-networking"
    )

    assert first_id != second_id


# --------------------------------------------------
# 5. CACHE SAVE AND LOAD TESTS
# --------------------------------------------------

def test_save_and_load_cache(tmp_path, monkeypatch):
    """Test saving and loading cached HTML and metadata."""

    monkeypatch.setattr(
        crawler_module,
        "CACHE_DIR",
        tmp_path
    )

    crawler = DocumentationCrawler()

    url = (
        "https://v1-33.docs.kubernetes.io/"
        "docs/concepts/workloads/pods"
    )

    html = "<html><body>Kubernetes Pod</body></html>"

    metadata = {
        "url": url,
        "status_code": 200,
        "etag": "test-etag"
    }

    crawler.save_cache(url, html, metadata)

    cached = crawler.load_cache(url)

    assert cached is not None
    assert cached["html"] == html
    assert cached["metadata"]["url"] == url
    assert cached["metadata"]["status_code"] == 200


def test_load_cache_returns_none_when_missing(
    tmp_path,
    monkeypatch
):
    """Test missing cache handling."""

    monkeypatch.setattr(
        crawler_module,
        "CACHE_DIR",
        tmp_path
    )

    crawler = DocumentationCrawler()

    url = (
        "https://v1-33.docs.kubernetes.io/"
        "docs/concepts/workloads/pods"
    )

    cached = crawler.load_cache(url)

    assert cached is None


def test_load_cache_returns_none_for_invalid_metadata(
    tmp_path,
    monkeypatch
):
    """Test handling of corrupted cache metadata."""

    monkeypatch.setattr(
        crawler_module,
        "CACHE_DIR",
        tmp_path
    )

    crawler = DocumentationCrawler()

    url = (
        "https://v1-33.docs.kubernetes.io/"
        "docs/concepts/workloads/pods"
    )

    html_path, metadata_path = crawler.get_cache_paths(url)

    html_path.write_text(
        "<html>Cached page</html>",
        encoding="utf-8"
    )

    metadata_path.write_text(
        "{invalid json",
        encoding="utf-8"
    )

    cached = crawler.load_cache(url)

    assert cached is None
