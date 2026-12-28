"""Count the emails that arrived since the last run."""
import os
from pathlib import Path

from email_agent.inbox import fetch_new, load_state, save_state

STATE_FILE = Path("data/state.json")


def main() -> None:
    """Fetch new emails, print counts only and remember the position.

    Returns:
        None.
    """
    emails, state = fetch_new(
        os.environ["YAHOO_ADDRESS"],
        os.environ["YAHOO_APP_PASSWORD"],
        load_state(STATE_FILE),
    )
    print(f"New emails: {len(emails)}")
    print(f"With body text: {sum(bool(e['Body']) for e in emails)}")
    save_state(STATE_FILE, state)


if __name__ == "__main__":
    main()
    