"""The only file that knows which model is used. Swap models here."""
import os

import httpx
import ollama

TIMEOUT = 120  # seconds; the first call is slow while the model loads


class ModelTimeout(Exception):
    """The model took too long to answer."""


class ModelUnavailable(Exception):
    """The model cannot be used at all, so the run should stop."""


def ask_ollama(system: str, user: str) -> str:
    """Send one question to the local model.

    Args:
        system: Instructions for the model.
        user: The text to work on.

    Returns:
        The model's reply, unchanged.

    Raises:
        ModelTimeout: If there is no reply within TIMEOUT seconds.
        ModelUnavailable: If Ollama is not running or rejects the request.
    """
    client = ollama.Client(timeout=TIMEOUT)
    try:
        response = client.chat(
            model=os.environ["OLLAMA_MODEL"],
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            options={"temperature": 0},
        )
    except httpx.TimeoutException as error:
        raise ModelTimeout("The model took too long") from error
    except (ConnectionError, httpx.HTTPError) as error:
        raise ModelUnavailable("Cannot reach Ollama. Is it running?") from error
    except ollama.ResponseError as error:
        raise ModelUnavailable(
            f"Ollama rejected the request (status {error.status_code}). "
            "Check OLLAMA_MODEL."
        ) from error
    return response["message"]["content"] or ""
