"""Tests for the fetch script. No real mailbox is used."""
import imaplib
import json
import logging
from pathlib import Path

import pytest

import fetch_new as script

EMAILS = [{"Body": "secret text"}, {"Body": ""}]
STATE = {"uidvalidity": "1", "last_uid": 2}


def use(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, outcomes: list
) -> list[dict]:
    """Fake the mailbox, files, login details and waiting.

    Args:
        monkeypatch: pytest tool for temporary replacements.
        tmp_path: Temporary folder from pytest.
        outcomes: One per call: an error to raise, or a result to return.

    Returns:
        A list that records the state passed into each call.
    """
    calls = []

    def fake(address: str, password: str, state: dict) -> tuple:
        """Return or raise the next outcome.

        Args:
            address: Ignored.
            password: Ignored.
            state: Recorded.

        Returns:
            Emails and state.
        """
        calls.append(state)
        outcome = outcomes[len(calls) - 1]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(script, "fetch_new", fake)
    monkeypatch.setattr(script, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(script, "LOG_FILE", tmp_path / "agent.log")
    monkeypatch.setattr(script.time, "sleep", lambda seconds: None)
    monkeypatch.setenv("YAHOO_ADDRESS", "me@example.com")
    monkeypatch.setenv("YAHOO_APP_PASSWORD", "pw")
    return calls


def test_success_prints_counts_and_saves(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Check the printed counts and the saved position.

    Args:
        monkeypatch: pytest tool for temporary replacements.
        tmp_path: Temporary folder from pytest.
        capsys: pytest tool that captures printed text.

    Returns:
        None.
    """
    use(monkeypatch, tmp_path, [(EMAILS, STATE)])

    assert script.main() == 0
    assert capsys.readouterr().out == "New emails: 2\nWith body text: 1\n"
    assert json.loads((tmp_path / "state.json").read_text()) == STATE


def test_temporary_error_is_retried(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Check that one dropped connection does not fail the run.

    Args:
        monkeypatch: pytest tool for temporary replacements.
        tmp_path: Temporary folder from pytest.

    Returns:
        None.
    """
    outcomes = [imaplib.IMAP4.abort("dropped"), (EMAILS, STATE)]
    calls = use(monkeypatch, tmp_path, outcomes)

    assert script.main() == 0
    assert len(calls) == 2


@pytest.mark.parametrize(
    "error, tries",
    [(TimeoutError("me@example.com"), 3), (imaplib.IMAP4.error("me@example.com"), 1)],
)
def test_failure_keeps_position_and_privacy(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
    tries: int,
) -> None:
    """Check retries, the saved position and what gets logged.

    Args:
        monkeypatch: pytest tool for temporary replacements.
        tmp_path: Temporary folder from pytest.
        caplog: pytest tool that captures log messages.
        error: Error raised on every call.
        tries: How many calls should be made.

    Returns:
        None.
    """
    caplog.set_level(logging.INFO)
    calls = use(monkeypatch, tmp_path, [error] * 3)

    assert script.main() == 1
    assert len(calls) == tries
    assert not (tmp_path / "state.json").exists()
    assert "me@example.com" not in caplog.text
