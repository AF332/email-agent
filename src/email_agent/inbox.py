"""Read new emails from the Yahoo inbox without changing anything."""
import imaplib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from email import policy
from email.parser import BytesParser
from pathlib import Path

from email_agent.body import extract_body

HOST = "imap.mail.yahoo.com"
TIMEOUT = 30  # seconds to wait before giving up on Yahoo
HEADERS = "(BODY.PEEK[HEADER.FIELDS (DATE FROM SUBJECT)])"
MESSAGE = "(BODY.PEEK[])"  # the whole email; PEEK keeps it unread


@contextmanager
def connect(address: str, password: str) -> Iterator[imaplib.IMAP4_SSL]:
    """Log in and open the inbox read-only.

    Args:
        address: Yahoo email address.
        password: Yahoo app password.

    Yields:
        The open connection. It is closed when the with block ends.

    Raises:
        RuntimeError: If the inbox cannot be opened.
    """
    with imaplib.IMAP4_SSL(HOST, 993, timeout=TIMEOUT) as mail:
        mail.login(address, password)
        status, _ = mail.select("INBOX", readonly=True)
        if status != "OK":
            raise RuntimeError("Could not open the inbox")
        yield mail


def load_state(path: Path) -> dict:
    """Load where the last run finished.

    Args:
        path: The state file.

    Returns:
        A dict with uidvalidity and last_uid, or an empty dict on the first run.
    """
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(path: Path, state: dict) -> None:
    """Save where this run finished.

    Args:
        path: The state file.
        state: A dict with uidvalidity and last_uid.

    Returns:
        None.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state), encoding="utf-8")


def fetch_new(
    address: str, password: str, state: dict, limit: int = 100
) -> tuple[list[dict], dict]:
    """Fetch the emails that arrived since the last run.

    The first run returns the newest emails. Later runs return the oldest
    unseen ones first, so nothing is skipped if there are more than limit.

    Args:
        address: Yahoo email address.
        password: Yahoo app password.
        state: Result of the last run, or an empty dict.
        limit: Most emails to return in one run.

    Returns:
        A list of emails (date, sender, subject, body) and the new state.
    """
    with connect(address, password) as mail:
        uidvalidity = mail.response("UIDVALIDITY")[1][0].decode()

        # A changed UIDVALIDITY means old numbers are meaningless.
        same = state.get("uidvalidity") == uidvalidity
        last_uid = state["last_uid"] if same else 0

        query = f"UID {last_uid + 1}:*" if last_uid else "ALL"
        status, data = mail.uid("SEARCH", None, query)
        if status != "OK":
            raise RuntimeError("Could not search the inbox")

        # "n:*" always returns the newest email, even an old one, so filter.
        uids = sorted(int(u) for u in (data[0] or b"").split() if int(u) > last_uid)
        uids = uids[:limit] if last_uid else uids[-limit:]

        emails = []
        for uid in uids:
            status, parts = mail.uid("FETCH", str(uid), MESSAGE)
            if status != "OK":
                raise RuntimeError("Could not fetch an email")
            message = BytesParser(policy=policy.default).parsebytes(parts[0][1])
            emails.append(
                {
                    "Date": str(message["Date"] or ""),
                    "Sender": str(message["From"] or ""),
                    "Subject": str(message["Subject"] or ""),
                    "Body": extract_body(message),
                }
            )

    new_last = uids[-1] if uids else last_uid
    return emails, {"uidvalidity": uidvalidity, "last_uid": new_last}
