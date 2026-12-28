"""Tests for the export script. No real mailbox is contacted."""
import csv
from pathlib import Path

import pytest

import export_emails
from email_agent import inbox

HEADER = ["Date", "Sender", "Subject", "Label", "Note"]


class FakeMail:
    """Stand-in for the Yahoo connection holding three made-up emails."""

    last = None

    def __init__(self, host: str, port: int, timeout: float) -> None:
        """Remember this connection so a test can inspect it.

        Args:
            host: Server name.
            port: Server port.
            timeout: Seconds to wait.

        Returns:
            None.
        """
        self.readonly = None
        self.queries = []
        FakeMail.last = self

    def __enter__(self) -> "FakeMail":
        """Start the with block.

        Args:
            None.

        Returns:
            This fake connection.
        """
        return self

    def __exit__(self, *args: object) -> None:
        """End the with block.

        Args:
            *args: Error details, ignored.

        Returns:
            None.
        """

    def login(self, address: str, password: str) -> tuple:
        """Pretend to sign in.

        Args:
            address: Email address.
            password: App password.

        Returns:
            A success reply.
        """
        return "OK", []

    def select(self, folder: str, readonly: bool = False) -> tuple:
        """Record whether the folder was opened read-only.

        Args:
            folder: Folder name.
            readonly: True if nothing may be changed.

        Returns:
            A success reply with the email count.
        """
        self.readonly = readonly
        return "OK", [b"3"]

    def search(self, charset: None, criterion: str) -> tuple:
        """List the email numbers, oldest first.

        Args:
            charset: Not used.
            criterion: Search text.

        Returns:
            A success reply with three numbers.
        """
        return "OK", [b"1 2 3"]

    def fetch(self, number: bytes, query: str) -> tuple:
        """Return the headers of one made-up email.

        Args:
            number: Email number.
            query: What was asked for.

        Returns:
            A reply shaped like IMAP's.
        """
        self.queries.append(query)
        headers = (
            "Date: Mon, 28 Dec 2026 09:00:00 +0000\r\n"
            "From: Shop <shop@example.com>\r\n"
            f"Subject: =Email {number.decode()}\r\n\r\n"
        )
        return "OK", [(b"info", headers.encode()), b")"]


@pytest.mark.parametrize("value", ["=1+1", "+1", "-1", "@cmd"])
def test_safe_blocks_formulas(value: str) -> None:
    """Check that formula-like text is prefixed with an apostrophe.

    Args:
        value: Text a spreadsheet could run.

    Returns:
        None.
    """
    assert export_emails.safe(value) == "'" + value


def test_safe_leaves_normal_text() -> None:
    """Check that ordinary text is unchanged.

    Args:
        None.

    Returns:
        None.
    """
    assert export_emails.safe("Hello") == "Hello"


def test_fetch_is_read_only_and_newest_first(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check the order, the limit and that emails are not marked read.

    Args:
        monkeypatch: pytest tool for temporary replacements.

    Returns:
        None.
    """
    monkeypatch.setattr(inbox.imaplib, "IMAP4_SSL", FakeMail)
    rows = export_emails.fetch_headers("a@example.com", "x", limit=2)

    assert [r[2] for r in rows] == ["'=Email 3", "'=Email 2"]
    assert FakeMail.last.readonly is True
    assert all("BODY.PEEK" in q for q in FakeMail.last.queries)


def test_write_csv_keeps_text(tmp_path: Path) -> None:
    """Check the headings and that emojis survive.

    Args:
        tmp_path: Temporary folder from pytest.

    Returns:
        None.
    """
    path = tmp_path / "emails.csv"
    export_emails.write_csv([["d", "s", "Sale 🎄"]], str(path))

    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.reader(file))
    assert rows[0] == HEADER
    assert rows[1][:3] == ["d", "s", "Sale 🎄"]
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")


def test_write_csv_never_overwrites(tmp_path: Path) -> None:
    """Check that an existing labelled file is left alone.

    Args:
        tmp_path: Temporary folder from pytest.

    Returns:
        None.
    """
    path = tmp_path / "emails.csv"
    path.write_text("my labels")

    with pytest.raises(FileExistsError):
        export_emails.write_csv([], str(path))
    assert path.read_text() == "my labels"


def test_main_saves_emails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Check the whole export inside a temporary folder.

    Args:
        monkeypatch: pytest tool for temporary replacements.
        tmp_path: Temporary folder from pytest.

    Returns:
        None.
    """
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("YAHOO_ADDRESS", "a@example.com")
    monkeypatch.setenv("YAHOO_APP_PASSWORD", "x")
    monkeypatch.setattr(inbox.imaplib, "IMAP4_SSL", FakeMail)

    export_emails.main()

    with (tmp_path / "data" / "emails.csv").open(encoding="utf-8-sig") as file:
        assert len(list(csv.reader(file))) == 4
