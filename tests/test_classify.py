"""Tests for the classifier, using fake models."""
import logging

import pytest

from email_agent import classify as module
from email_agent.model import ModelTimeout, ModelUnavailable


def fake(*outcomes: object) -> tuple:
    """Build a fake model.

    Args:
        *outcomes: One per call: a reply to return, or an error to raise.

    Returns:
        The fake function and a list recording each call's arguments.
    """
    calls = []

    def ask(system: str, user: str) -> str:
        """Record the call and give the next outcome.

        Args:
            system: Instructions.
            user: Email text.

        Returns:
            The next reply.
        """
        calls.append((system, user))
        outcome = outcomes[len(calls) - 1]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    return ask, calls


@pytest.mark.parametrize(
    "reply, expected",
    [
        ("action", "action"),
        ("read", "read"),
        ("promo", "promo"),
        ("bin", "bin"),
        (" Promo.\n", "promo"),
        ("**bin**", "bin"),
        ("I think it is promo", "action"),
        ("", "action"),
    ],
)
def test_reply_becomes_label(reply: str, expected: str) -> None:
    """Check that replies are tidied and unusable ones become action.

    Args:
        reply: Text the fake model returns.
        expected: Label that should come back.

    Returns:
        None.
    """
    ask, _ = fake(reply)
    assert module.classify("a@example.com", "Hello", ask=ask) == expected


def test_model_receives_the_email() -> None:
    """Check the instructions and email text that are sent.

    Returns:
        None.
    """
    ask, calls = fake("read")
    module.classify("shop@example.com", "Big sale", ask=ask)

    system, user = calls[0]
    assert system == module.PROMPT
    assert "shop@example.com" in user
    assert "Big sale" in user


@pytest.mark.parametrize(
    "subject", ["Changes to Your Rent PAYMENT DETAILS", "Bank Detail Change"]
)
def test_payment_changes_skip_the_model(subject: str) -> None:
    """Check that payment detail emails are action without using the model.

    Args:
        subject: Subject containing one of the money phrases.

    Returns:
        None.
    """
    ask, calls = fake("bin")
    assert module.classify("a@example.com", subject, ask=ask) == "action"
    assert calls == []


def test_timeout_is_retried() -> None:
    """Check that one timeout is followed by a second try.

    Returns:
        None.
    """
    ask, calls = fake(ModelTimeout(), "read")
    assert module.classify("a", "Hello", ask=ask) == "read"
    assert len(calls) == 2


def test_repeated_timeouts_become_action(caplog: pytest.LogCaptureFixture) -> None:
    """Check the safe label and that no email text is logged.

    Args:
        caplog: pytest tool that captures log messages.

    Returns:
        None.
    """
    caplog.set_level(logging.WARNING)
    ask, calls = fake(ModelTimeout(), ModelTimeout())

    assert module.classify("me@example.com", "Secret", ask=ask) == "action"
    assert len(calls) == 2
    assert "Secret" not in caplog.text
    assert "me@example.com" not in caplog.text


def test_unavailable_model_stops_the_run() -> None:
    """Check that a model that is down is not hidden behind a label.

    Returns:
        None.
    """
    ask, _ = fake(ModelUnavailable("down"))
    with pytest.raises(ModelUnavailable):
        module.classify("a", "Hello", ask=ask)
