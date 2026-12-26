import csv
import imaplib
import os
from email import message_from_bytes, policy

def safe(value: object) -> str:
    """Stops a spreadsheet running email text as a formula.
    
    Args:
        value (object): A header value, or None if the header is missing.
        
    Returns:
        The value as text, prefixed with an apostrophe if it starts
        like a formula. Missing values become an empty string.
    """
    text = str(value or "")
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


def fetch_headers(address: str, password: str, limit: int = 100) -> list[list[str]]:
    """Read date, sender and subject of recent emials without changing them.
    
    Args:
        address (str): Dull Yahoo email address.
        password (str): Yahoo app password.
        limit (int): Maximum number of emails to read. Must be at least 1.
        
    Returns:
        One [date, sender, subject] list per email, newest first.
        
    Raises:
        imaplib.IMAP4.error: If the login or IMAP command fails.
    """
    with imaplib.IMAP4_SSL("imap.mail.yahoo.com", 993) as mail:
        mail.login(address, password)
        mail.select("INBOX", readonly=True)
        _, data = mail.search(None, "ALL")
        rows = []
        for email_id in reversed(data[0].split()[-limit:]):
            _, parts = mail.fetch(email_id, "BODY.PEEK[HEADER.FIELDS (DATE FROM SUBJECT)]")
            msg = message_from_bytes(parts[0][1], policy=policy.default)
            rows.append([safe(msg["date"]), safe(msg["from"]), safe(msg["subject"])])
        return rows


def write_csv(rows: list[list[str]], path: str) -> None:
    """Write email rows to a new CSV with empty label and note columns.
    
    Args:
        rows: [date, sender, subject] lists.
        path: Where to create the CSV file.
        
    Returns:
        None. The result is the file on disk.

    Raises:
        FileExistsError: If the file exists, to protect your labels.
    """
    with open(path, "x", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["Date", "Sender", "Subject", "Label", "Note"])
        writer.writerows(row + ["", ""] for row in rows)


def main() -> None:
    """Export recent email headers to data/emails.csv.
    
    Args:
        None. Reads YAHOO_ADDRESS and YAHOO_APP_PASSWORD from environment variables.
        
    Returns:
        None. Creates the CSV and prints how many emails were saved.
    """
    rows = fetch_headers(os.environ["YAHOO_ADDRESS"], os.environ["YAHOO_APP_PASSWORD"])
    os.makedirs("data", exist_ok=True)
    write_csv(rows, "data/emails.csv")
    print("Saved", len(rows), "emails to data/emails.csv")


if __name__ == "__main__":
    main()
