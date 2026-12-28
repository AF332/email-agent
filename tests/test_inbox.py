"""Tests for reading new emails. No real mailbox is used."""
from pathlib import Path

import pytest

import fetch_new as script
from email_agent import inbox


class FakeMail:
    """Stand-in for the Yahoo connection."""

    def __init__(self, uids: list[int], validity: str = "1") -> None:
        """Set up a fake inbox.

        Args:
            uids: Numbers of the emails in the inbox.
            validity: The folder's UIDVALIDITY.

        Returns:
            None.
        """
        self.uids = uids
        self.validity = validity
        self.readonly = False
        self.fetch_queries: list[str] = []

    def __enter__(self) -> "FakeMail":
        """Start the with block.

        Returns:
            This object.
        """
        return self

    def __exit__(self, *args: object) -> None:
        """End the with block.

        Args:
            *args: Error details, ignored.

        Returns:
            None.
        """

    def login(self, address: str, password: str) -> None:
        """Accept any login.

        Args:
            address: Ignored.
            password: Ignored.

        Returns:
            None.
        """

    def select(self, folder: str, readonly: bool = False) -> tuple:
        """Record whether the folder was opened read-only.

        Args:
            folder: Ignored.
            readonly: The flag to record.

        Returns:
            An OK response.
        """
        self.readonly = readonly
        return "OK", [b""]

    def response(self, code: str) -> tuple:
        """Return the folder's UIDVALIDITY.

        Args:
            code: Ignored.

        Returns:
            A response shaped like imaplib's.
        """
        return code, [self.validity.encode()]

    def uid(self, command: str, *args: str) -> tuple:
        """Answer SEARCH and FETCH like Yahoo would.

        Args:
            command: SEARCH or FETCH.
            *args: Arguments of the command.

        Returns:
            A response shaped like imaplib's.
        """
        if command == "SEARCH":
            query = args[1]
            found = self.uids
            if query != "ALL":
                start = int(query.split()[1].split(":")[0])
                # Real servers include the newest email even if it is older.
                found = [u for u in self.uids if u >= start] or self.uids[-1:]
            return "OK", [" ".join(map(str, found)).encode()]
        self.fetch_queries.append(args[1])
        raw = f"From: a@example.com\r\nSubject: Email {args[0]}\r\n\r\n"
        return "OK", [(b"", raw.encode()), b")"]


def use(monkeypatch: pytest.MonkeyPatch, fake: FakeMail) -> FakeMail:
    """Swap the real connection for the fake one.

    Args:
        monkeypatch: pytest tool for temporary replacements.
        fake: The fake inbox.

    Returns:
        The same fake inbox.
    """
    monkeypatch.setattr(inbox.imaplib, "IMAP4_SSL", lambda *args: fake)
    return fake


def subjects(emails: list[dict]) -> list[str]:
    """List the subjects of some emails.

    Args:
        emails: Emails from fetch_new.

    Returns:
        Their subjects in order.
    """
    return [e["Subject"] for e in emails]


def test_first_run_takes_newest_without_marking_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Check the first run, read-only access and peeking.

    Args:
        monkeypatch: pytest tool for temporary replacements.

    Returns:
        None.
    """
    fake = use(monkeypatch, FakeMail([1, 2, 3]))
    emails, state = inbox.fetch_new("a", "p", {}, limit=2)

    assert subjects(emails) == ["Email 2", "Email 3"]
    assert state == {"uidvalidity": "1", "last_uid": 3}
    assert fake.readonly
    assert all("BODY.PEEK" in q for q in fake.fetch_queries)


@pytest.mark.parametrize(
    "uids, limit, expected, last",
    [
        ([1, 2, 3], 10, ["Email 3"], 3),
        ([1, 2], 10, [], 2),
        ([1, 2, 3, 4, 5], 2, ["Email 3", "Email 4"], 4),
    ],
)
def test_later_runs(
    monkeypatch: pytest.MonkeyPatch,
    uids: list[int],
    limit: int,
    expected: list[str],
    last: int,
) -> None:
    """Check that only unseen emails come back and none are skipped.

    Args:
        monkeypatch: pytest tool for temporary replacements.
        uids: Emails in the inbox.
        limit: Most emails per run.
        expected: Subjects that should come back.
        last: Position that should be saved.

    Returns:
        None.
    """
    use(monkeypatch, FakeMail(uids))
    state = {"uidvalidity": "1", "last_uid": 2}
    emails, new_state = inbox.fetch_new("a", "p", state, limit=limit)

    assert subjects(emails) == expected
    assert new_state["last_uid"] == last


def test_renumbered_folder_starts_again(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check that a new UIDVALIDITY ignores the old position.

    Args:
        monkeypatch: pytest tool for temporary replacements.

    Returns:
        None.
    """
    use(monkeypatch, FakeMail([1, 2], validity="9"))
    emails, state = inbox.fetch_new("a", "p", {"uidvalidity": "1", "last_uid": 50})

    assert len(emails) == 2
    assert state == {"uidvalidity": "9", "last_uid": 2}


def test_script_remembers_position(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Check that a second run finds nothing new.

    Args:
        monkeypatch: pytest tool for temporary replacements.
        tmp_path: Temporary folder from pytest.
        capsys: pytest tool that captures printed text.

    Returns:
        None.
    """
    use(monkeypatch, FakeMail([1, 2]))
    monkeypatch.setattr(script, "STATE_FILE", tmp_path / "data" / "state.json")
    monkeypatch.setenv("YAHOO_ADDRESS", "a")
    monkeypatch.setenv("YAHOO_APP_PASSWORD", "p")

    script.main()
    script.main()

    assert capsys.readouterr().out == (
        "New emails: 2\nWith body text: 0\nNew emails: 0\nWith body text: 0\n"
    )
