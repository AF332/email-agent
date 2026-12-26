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

## Labels

Label each email by what it needs when it arrives, not by what happens to it later.

| Label | Definition | Examples | In the digest |
|---|---|---|---|
| `action` | I need to do or check something | Bill to pay, security alert, appointment to confirm | Top of the list |
| `read` | Worth knowing, nothing to do | Parcel dispatched, order confirmation | Short summary |
| `promo` | A genuine offer or deal | Shop sale, discount code | One line each |
| `bin` | I would miss nothing by ignoring it | Spam, scams | Count only |

### Rules for unclear emails

- If unsure whether it is `action`, choose `action`.
- A label never deletes an email. Only my explicit choice does.