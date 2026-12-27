"""Tests for the evaluation script. No real model or data is used."""
import csv
from pathlib import Path

import pytest

import evaluate


def write_labels(path: Path, labels: list[str]) -> None:
    """Write a small made-up labelled file.

    Args:
        path: Where to write the file.
        labels: One label per email.

    Returns:
        None.
    """
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["Date", "Sender", "Subject", "Label", "Note"])
        for number, label in enumerate(labels):
            writer.writerow(["d", "a@example.com", f"s{number}", label, ""])


def test_predict_uses_the_classifier(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check that predict passes the email to classify.

    Args:
        monkeypatch: pytest tool for temporary replacements.

    Returns:
        None.
    """
    monkeypatch.setattr(evaluate, "classify", lambda s, t: f"{s}|{t}")
    assert evaluate.predict("a", "b") == "a|b"


def test_load_emails_tidies_labels(tmp_path: Path) -> None:
    """Check that spaces and capitals are removed from labels.

    Args:
        tmp_path: Temporary folder from pytest.

    Returns:
        None.
    """
    path = tmp_path / "emails.csv"
    write_labels(path, [" Read ", "ACTION"])
    assert [r["Label"] for r in evaluate.load_emails(path)] == ["read", "action"]


@pytest.mark.parametrize("labels", [[], [""], ["spam"]])
def test_load_emails_rejects_bad_files(tmp_path: Path, labels: list[str]) -> None:
    """Check that empty files and bad labels stop the run.

    Args:
        tmp_path: Temporary folder from pytest.
        labels: Labels that should be rejected.

    Returns:
        None.
    """
    path = tmp_path / "emails.csv"
    write_labels(path, labels)
    with pytest.raises(ValueError):
        evaluate.load_emails(path)


def test_score_counts_missed_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check the correct count, missed actions and mistakes.

    Args:
        monkeypatch: pytest tool for temporary replacements.

    Returns:
        None.
    """
    monkeypatch.setattr(evaluate, "predict", lambda s, t: "read")
    rows = [
        {"Sender": "a", "Subject": "1", "Label": "action"},
        {"Sender": "b", "Subject": "2", "Label": "read"},
        {"Sender": "c", "Subject": "3", "Label": "bin"},
    ]
    correct, missed, mistakes = evaluate.score(rows)

    assert (correct, missed) == (1, 1)
    assert [m["Guess"] for m in mistakes] == ["read", "read"]


def test_save_score_appends(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Check that history is kept and headings are written once.

    Args:
        monkeypatch: pytest tool for temporary replacements.
        tmp_path: Temporary folder from pytest.

    Returns:
        None.
    """
    path = tmp_path / "scores.csv"
    monkeypatch.setattr(evaluate, "SCORES_FILE", path)
    evaluate.save_score(10, 8, 1, 2)
    evaluate.save_score(10, 9, 0, 1)

    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.reader(file))
    assert rows[0] == ["Run", "Total", "Correct", "ActionMissed", "FalseAlarms"]
    assert [r[1:] for r in rows[1:]] == [["10", "8", "1", "2"], ["10", "9", "0", "1"]]


@pytest.mark.parametrize(
    "labels, guess, expected, absent",
    [
        (["action", "read"], "action",
         ["Action recall: 1/1", "Action precision: 1/2"], []),
        (["action"], "read", ["Action recall: 0/1"], ["Action precision"]),
        (["read"], "read", ["Accuracy: 1/1"], ["recall", "precision"]),
    ],
)
def test_main_reports_results(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    labels: list[str],
    guess: str,
    expected: list[str],
    absent: list[str],
) -> None:
    """Check the printed results, including when a count is zero.

    Args:
        monkeypatch: pytest tool for temporary replacements.
        tmp_path: Temporary folder from pytest.
        capsys: pytest tool that captures printed text.
        labels: Hand-written labels to test with.
        guess: Label the fake classifier always returns.
        expected: Text that must be printed.
        absent: Text that must not be printed.

    Returns:
        None.
    """
    data = tmp_path / "emails.csv"
    write_labels(data, labels)
    monkeypatch.setattr(evaluate, "DATA_FILE", data)
    monkeypatch.setattr(evaluate, "SCORES_FILE", tmp_path / "scores.csv")
    monkeypatch.setattr(evaluate, "predict", lambda s, t: guess)

    evaluate.main()
    output = capsys.readouterr().out

    assert all(text in output for text in expected)
    assert not any(text in output for text in absent)
