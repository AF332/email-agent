"""Tests for reading email bodies, using made-up emails."""
from email import message_from_bytes, policy
from email.message import EmailMessage

from email_agent.body import extract_body


def parse(message: EmailMessage) -> EmailMessage:
    """Send an email through bytes and back, as a real one would arrive.

    Args:
        message: A built email.

    Returns:
        The parsed email.
    """
    return message_from_bytes(message.as_bytes(), policy=policy.default)


def make(text: str, subtype: str = "plain") -> EmailMessage:
    """Build a one-part email.

    Args:
        text: The body.
        subtype: plain or html.

    Returns:
        The email.
    """
    message = EmailMessage()
    message.set_content(text, subtype=subtype)
    return message


def test_plain_text_is_preferred() -> None:
    """Check that the plain version wins over the HTML one.

    Returns:
        None.
    """
    message = make("Plain  words\n\nhere")
    message.add_alternative("<p>Fancy words</p>", subtype="html")
    assert extract_body(parse(message)) == "Plain words here"


def test_html_is_stripped() -> None:
    """Check that tags, styles and scripts are removed.

    Returns:
        None.
    """
    html = "<style>p {}</style><p>Pay &amp; save £5</p><script>x()</script>"
    assert extract_body(parse(make(html, "html"))) == "Pay & save £5"


def test_empty_plain_part_falls_back_to_html() -> None:
    """Check that a blank plain part does not hide the HTML text.

    Returns:
        None.
    """
    message = make(" ")
    message.add_alternative("<p>Real text</p>", subtype="html")
    assert extract_body(parse(message)) == "Real text"


def test_attachment_only_email_is_empty() -> None:
    """Check that an email with no readable text gives nothing.

    Returns:
        None.
    """
    message = EmailMessage()
    message.add_attachment(
        b"123", maintype="application", subtype="pdf", filename="a.pdf"
    )
    assert extract_body(parse(message)) == ""


def test_unknown_charset_does_not_crash() -> None:
    """Check that a wrongly labelled email is still read.

    Returns:
        None.
    """
    raw = b"Content-Type: text/plain; charset=nonsense\r\n\r\nHello"
    assert extract_body(message_from_bytes(raw, policy=policy.default)) == "Hello"


def test_long_body_is_cut() -> None:
    """Check the length limit.

    Returns:
        None.
    """
    assert len(extract_body(parse(make("a" * 50)), limit=10)) == 10
