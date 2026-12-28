"""Tests for the local model classifier. No real model is called."""
import pytest

from email_agent import classify as module


def fake_reply(monkeypatch: pytest.MonkeyPatch, text: str) -> list[dict]:
    """Replace the model with one that always gives the same reply.

    Args:
        monkeypatch: pytest tool for temporary replacements.
        text: Reply the fake model should give.

    Returns:
        A list that records the arguments of each model call.
    """
    calls = []

    def chat(**kwargs: object) -> dict:
        """Record the call and return the fixed reply.

        Args:
            **kwargs: Arguments sent to the model.

        Returns:
            A response shaped like Ollama's.
        """
        calls.append(kwargs)
        return {"message": {"content": text}}

    monkeypatch.setenv("OLLAMA_MODEL", "fake-model")
    monkeypatch.setattr(module.ollama, "chat", chat)
    return calls


@pytest.mark.parametrize(
    "reply, expected",
    [
        ("action", "action"),
        ("read", "read"),
        ("promo", "promo"),
        ("bin", "bin"),
        (" Promo.\n", "promo"),
        ("I think it is promo", "action"),
        ("", "action"),
    ],
)
def test_reply_becomes_label(
    monkeypatch: pytest.MonkeyPatch, reply: str, expected: str
) -> None:
    """Check that replies are tidied and unusable ones become action.

    Args:
        monkeypatch: pytest tool for temporary replacements.
        reply: Text the fake model returns.
        expected: Label that should come back.

    Returns:
        None.
    """
    fake_reply(monkeypatch, reply)
    assert module.classify("a@example.com", "Hello") == expected


def test_model_receives_the_email(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check the model name, settings and email text that are sent.

    Args:
        monkeypatch: pytest tool for temporary replacements.

    Returns:
        None.
    """
    calls = fake_reply(monkeypatch, "read")
    module.classify("shop@example.com", "Big sale")

    assert calls[0]["model"] == "fake-model"
    assert calls[0]["options"] == {"temperature": 0}
    system, user = calls[0]["messages"]
    assert system["content"] == module.PROMPT
    assert "shop@example.com" in user["content"]
    assert "Big sale" in user["content"]


@pytest.mark.parametrize(
    "subject", ["Changes to Your Rent PAYMENT DETAILS", "Bank Detail Change"]
)
def test_payment_changes_are_always_action(
    monkeypatch: pytest.MonkeyPatch, subject: str
) -> None:
    """Check that payment detail emails are action without using the model.

    Args:
        monkeypatch: pytest tool for temporary replacements.
        subject: Subject containing one of the money phrases.

    Returns:
        None.
    """
    calls = fake_reply(monkeypatch, "bin")

    assert module.classify("a@example.com", subject) == "action"
    assert calls == []
