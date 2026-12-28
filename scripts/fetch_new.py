"""Count the emails that arrived since the last run."""
import imaplib
import logging
import os
import sys
import time
from pathlib import Path

from email_agent.inbox import fetch_new, load_state, save_state

STATE_FILE = Path("data/state.json")
LOG_FILE = Path("data/agent.log")

# Network trouble that may fix itself. A wrong password is not in this list.
TEMPORARY = (OSError, imaplib.IMAP4.abort)

# Never log addresses, senders, subjects, bodies or error messages.
log = logging.getLogger("email_agent")


def fetch_with_retry(
    address: str, password: str, state: dict, attempts: int = 3, wait: float = 5
) -> tuple[list[dict], dict]:
    """Fetch new emails, trying again after a connection problem.

    Args:
        address: Yahoo email address.
        password: Yahoo app password.
        state: Result of the last run, or an empty dict.
        attempts: Most times to try.
        wait: Seconds before the second try. Later waits are longer.

    Returns:
        The emails and the new state.

    Raises:
        OSError: If the network fails on every try.
        imaplib.IMAP4.abort: If Yahoo drops the connection on every try.
        imaplib.IMAP4.error: If Yahoo rejects the login or a command.
    """
    for attempt in range(1, attempts + 1):
        try:
            return fetch_new(address, password, state)
        except TEMPORARY as error:
            log.warning(
                "Connection problem %s, try %d of %d",
                type(error).__name__,
                attempt,
                attempts,
            )
            if attempt == attempts:
                raise
            time.sleep(wait * attempt)


def main() -> int:
    """Fetch new emails, print counts only and remember the position.

    Returns:
        0 if it worked, 1 if it failed. The position only moves on success.
    """
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=LOG_FILE,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    try:
        emails, state = fetch_with_retry(
            os.environ["YAHOO_ADDRESS"],
            os.environ["YAHOO_APP_PASSWORD"],
            load_state(STATE_FILE),
        )
    except TEMPORARY:
        log.error("Gave up: could not reach Yahoo")
        print("Could not reach Yahoo. Check your internet and try again.")
        return 1
    except (imaplib.IMAP4.error, RuntimeError) as error:
        log.error("Yahoo refused: %s", type(error).__name__)
        print("Yahoo refused the request. Check your app password.")
        return 1

    with_body = sum(bool(e["Body"]) for e in emails)
    print(f"New emails: {len(emails)}")
    print(f"With body text: {with_body}")
    save_state(STATE_FILE, state)
    log.info("Fetched %d new emails, %d with text", len(emails), with_body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
