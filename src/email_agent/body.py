"""Turn an email's body into short plain text."""
from email.message import EmailMessage
from html.parser import HTMLParser

MAX_CHARS = 3000


class _TextOnly(HTMLParser):
    """Collect the visible text of an HTML page."""

    HIDDEN = ("script", "style", "title")

    def __init__(self) -> None:
        """Start with no text collected.

        Returns:
            None.
        """
        super().__init__()
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag: str, attrs: list) -> None:
        """Note when hidden content begins.

        Args:
            tag: Name of the opening tag.
            attrs: Tag attributes, ignored.

        Returns:
            None.
        """
        if tag in self.HIDDEN:
            self.hidden += 1

    def handle_endtag(self, tag: str) -> None:
        """Note when hidden content ends.

        Args:
            tag: Name of the closing tag.

        Returns:
            None.
        """
        if tag in self.HIDDEN and self.hidden:
            self.hidden -= 1

    def handle_data(self, data: str) -> None:
        """Keep text that a reader would see.

        Args:
            data: A piece of text between tags.

        Returns:
            None.
        """
        if not self.hidden:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    """Remove tags, scripts and styles from HTML.

    Args:
        html: The HTML source.

    Returns:
        The visible text.
    """
    parser = _TextOnly()
    parser.feed(html)
    parser.close()
    return " ".join(parser.parts)


def extract_body(message: EmailMessage, limit: int = MAX_CHARS) -> str:
    """Get the readable text of an email, preferring the plain version.

    Args:
        message: A parsed email.
        limit: Most characters to return.

    Returns:
        The text with extra spaces removed, or "" if there is none.
    """
    for kind in ("plain", "html"):
        part = message.get_body(preferencelist=(kind,))
        if part is None:
            continue
        try:
            text = part.get_content()
        except LookupError:  # the email names a charset Python doesn't know
            text = part.get_payload(decode=True).decode("utf-8", errors="replace")
        if kind == "html":
            text = html_to_text(text)
        text = " ".join(text.split())
        if text:
            return text[:limit]
    return ""
