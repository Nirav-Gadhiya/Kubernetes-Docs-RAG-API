
import requests
from urllib.parse import urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser


USER_AGENT = "KubernetesDocumentationBot/1.0"


class RobotsChecker:
    """
    Checks whether our crawler is allowed to access a URL
    according to the website's robots.txt rules.
    """

    def __init__(self):
        self.parsers = {}
        self.session = requests.Session()

        self.session.headers.update({
            "User-Agent": USER_AGENT
        })

    def get_robots_url(self, page_url):
        """
        Converts a page URL into its robots.txt URL.
        """

        parsed = urlsplit(page_url)

        return f"{parsed.scheme}://{parsed.netloc}/robots.txt"

    def get_parser(self, page_url):
        """
        Downloads and caches robots.txt for each domain.
        """

        robots_url = self.get_robots_url(page_url)

        if robots_url in self.parsers:
            return self.parsers[robots_url]

        parser = RobotFileParser()
        parser.set_url(robots_url)

        try:
            response = self.session.get(
                robots_url,
                timeout=10
            )

            if response.status_code == 200:
                parser.parse(response.text.splitlines())

            elif response.status_code == 404:
                # No robots.txt file means no published
                # robots rules for this website.
                parser.parse([])

            else:
                raise RuntimeError(
                    f"Cannot verify robots.txt: "
                    f"{robots_url} returned "
                    f"{response.status_code}"
                )

        except requests.RequestException as exc:
            raise RuntimeError(
                f"Could not retrieve robots.txt: {exc}"
            ) from exc

        self.parsers[robots_url] = parser

        return parser

    def can_fetch(self, page_url):
        """
        Returns True if crawling is permitted.
        Fails closed if robots.txt cannot be verified.
        """

        parser = self.get_parser(page_url)

        return parser.can_fetch(USER_AGENT, page_url)
