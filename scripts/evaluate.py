"""Score a way of labelling emails against the hand-written labels."""
import csv
from collections import Counter
from datetime import datetime
from pathlib import Path

from email_agent.classify import classify

LABELS = ("action", "read", "promo", "bin")
DATA_FILE = Path("data/emails.csv")
SCORES_FILE = Path("data/scores.csv")


def predict(sender: str, subject: str) -> str:
    """Label one email using the local model.

    Args:
        sender: Sender of the email.
        subject: Subject line of the email.

    Returns:
        One of the four labels. An unusable model reply becomes "action".
    """
    return classify(sender, subject)


def load_emails(path: Path) -> list[dict[str, str]]:
    """Load the labelled emails and check every label.

    Args:
        path: CSV file with Sender, Subject and Label columns.

    Returns:
        One dictionary per email, with the label in lower case.

    Raises:
        ValueError: If the file is empty or a label is blank or misspelt.
    """
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    if not rows:
        raise ValueError(f"No emails in {path}")
    for number, row in enumerate(rows, start=1):
        row["Label"] = (row["Label"] or "").strip().lower()
        if row["Label"] not in LABELS:
            raise ValueError(f"Email {number} has a bad label: {row['Label']!r}")
    return rows


def score(rows: list[dict[str, str]]) -> tuple[int, int, list[dict[str, str]]]:
    """Compare predicted labels with the hand-written ones.

    Args:
        rows: Labelled emails from load_emails.

    Returns:
        Number correct, number of action emails missed, and the mistakes.
    """
    mistakes = []
    missed = 0
    for row in rows:
        guess = predict(row["Sender"], row["Subject"])
        if guess != row["Label"]:
            mistakes.append({**row, "Guess": guess})
            if row["Label"] == "action":
                missed += 1
    return len(rows) - len(mistakes), missed, mistakes


def save_score(total: int, correct: int, missed: int, false_alarms: int) -> None:
    """Add this run to the score history.

    Args:
        total: Number of emails scored.
        correct: Number labelled correctly.
        missed: Number of action emails given another label.
        false_alarms: Number of other emails wrongly called action.

    Returns:
        None.
    """
    is_new = not SCORES_FILE.exists()
    with SCORES_FILE.open("a", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        if is_new:
            writer.writerow(["Run", "Total", "Correct", "ActionMissed", "FalseAlarms"])
        now = datetime.now().isoformat(timespec="seconds")
        writer.writerow([now, total, correct, missed, false_alarms])


def main() -> None:
    """Score the labelled emails, print the results and save the score.

    Args:
        None.

    Returns:
        None.
    """
    rows = load_emails(DATA_FILE)
    correct, missed, mistakes = score(rows)
    actions = Counter(row["Label"] for row in rows)["action"]

    for row in mistakes:
        print(f"{row['Label']:>6} -> {row['Guess']:<6} {row['Sender']} | {row['Subject']}")

    caught = actions - missed
    false_alarms = sum(row["Guess"] == "action" for row in mistakes)
    flagged = caught + false_alarms

    print(f"\nAccuracy: {correct}/{len(rows)} ({correct / len(rows):.0%})")
    if actions:
        print(f"Action recall: {caught}/{actions} ({caught / actions:.0%})")
    if flagged:
        print(f"Action precision: {caught}/{flagged} ({caught / flagged:.0%})")
    save_score(len(rows), correct, missed, false_alarms)


if __name__ == "__main__":
    main()