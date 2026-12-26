# email-agent
A personal AI email triage agent in Python: it will sort my inbox each morning and send a digest of what needs action. Work in progress.

## Project structure

| Folder | Contents | In Git |
|---|---|---|
| `src/email_agent/` | The agent's code | Yes |
| `scripts/` | Scripts run by hand | Yes |
| `tests/` | pytest tests | Yes |
| `data/` | Private email exports and labels. Create it locally | No |

## Setup

1. Run `uv sync`.
2. Create `.env` in the project root with `YAHOO_ADDRESS` and `YAHOO_APP_PASSWORD`.

## Usage

    uv run --env-file .env scripts/check_login.py
    uv run --env-file .env scripts/export_emails.py

## Data

`data/emails.csv` has these columns: `date`, `sender`, `subject`, `label`, `note`.

Labels:

- `action`: TODO
- `read`: TODO
- `bin`: TODO