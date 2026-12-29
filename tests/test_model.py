"""Tests for the model call. No real model is used."""
import httpx
import ollama
import pytest

from email_agent import model


def use(monkeypatch: pytest.MonkeyPatch, outcome: object) -> dict:
    """Swap the Ollama client for a fake one.

    Args:
        monkeypatch: pytest tool for temporary replacements.
        outcome: A reply to return, or an error to raise.

    Returns:
        A dict recording what the client was given.
    """
    seen = {}

    class FakeClient:
        """Stand-in for ollama.Client."""

        def __init__(self, timeout: float) -> None:
            """Record the timeout.

            Args:
                timeout: Seconds to wait.

            Returns:
                None.
            """
            seen["timeout"] = timeout

        def chat(self, **kwargs: object) -> dict:
            """Record the request and give the outcome.

            Args:
                **kwargs: Arguments sent to the model.

            Returns:
                A response shaped like Ollama's.
            """
            seen.update(kwargs)
            if isinstance(outcome, Exception):
                raise outcome
            return {"message": {"content": outcome}}

    monkeypatch.setenv("OLLAMA_MODEL", "fake-model")
    monkeypatch.setattr(model.ollama, "Client", FakeClient)
    return seen


def test_sends_settings_and_returns_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check the model name, settings, messages and reply.

    Args:
        monkeypatch: pytest tool for temporary replacements.

    Returns:
        None.
    """
    seen = use(monkeypatch, "read")

    assert model.ask_ollama("rules", "email") == "read"
    assert seen["timeout"] == model.TIMEOUT
    assert seen["model"] == "fake-model"
    assert seen["options"] == {"temperature": 0}
    assert [m["content"] for m in seen["messages"]] == ["rules", "email"]


@pytest.mark.parametrize(
    "error, expected",
    [
        (httpx.ReadTimeout("slow"), model.ModelTimeout),
        (ConnectionError("down"), model.ModelUnavailable),
        (ollama.ResponseError("no model", 404), model.ModelUnavailable),
    ],
)
def test_errors_are_translated(
    monkeypatch: pytest.MonkeyPatch, error: Exception, expected: type
) -> None:
    """Check that library errors become our two errors.

    Args:
        monkeypatch: pytest tool for temporary replacements.
        error: Error the fake client raises.
        expected: Error the caller should see.

    Returns:
        None.
    """
    use(monkeypatch, error)
    with pytest.raises(expected):
        model.ask_ollama("rules", "email")
