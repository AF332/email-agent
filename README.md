# email-agent

A personal AI email triage agent in Python. It is being built to read a Yahoo inbox each morning, decide what each new email needs, and produce a short digest with the important ones at the top. The AI model runs locally through [Ollama](https://ollama.com), and the inbox is only ever opened read-only.

**Status: work in progress.** Fetching new emails and classifying emails both work, but separately. Joining them together, writing the digest and running it each morning are still to come. See [Current status](#current-status).

## The problem

The few emails that matter, such as a bill, a security alert or an appointment to confirm, arrive mixed in with promotions, notifications and spam. Checking everything by hand takes time, and skimming risks missing something important.

The agent sorts each email by one question: **what does this need from me?** The answer is one of four labels:

| Label | Definition | Examples | Planned place in the digest |
|---|---|---|---|
| `action` | I need to do or check something | Bill to pay, security alert, appointment to confirm | Top of the list |
| `read` | Worth knowing, nothing to do | Parcel dispatched, order confirmation | Short summary |
| `promo` | A genuine offer or deal | Shop sale, discount code | One line each |
| `bin` | I would miss nothing by ignoring it | Spam, scams | Count only |

Missing an `action` email is the most costly mistake, so the agent chooses `action` when it cannot get a clear answer. A label never deletes an email.

## Architecture

Solid arrows are built. Dotted arrows are planned.

```mermaid
flowchart TD
    Yahoo[("Yahoo inbox")]

    subgraph daily["Daily run"]
        Fetch["Fetch new emails<br/>fetch_new.py, inbox.py"]
        Body["Extract plain text<br/>body.py"]
        State[("Last position<br/>data/state.json")]
        Digest["Morning digest"]
    end

    subgraph classifier["Classifier: classify.py"]
        Rule{"Subject mentions<br/>payment or bank details?"}
        Model["Local model in Ollama"]
        Label["action, read, promo or bin"]
    end

    subgraph quality["Measuring quality"]
        Export["Export headers<br/>export_emails.py"]
        CSV[("Hand-labelled emails<br/>data/emails.csv")]
        Eval["Compare labels<br/>evaluate.py"]
        Scores[("Score history<br/>data/scores.csv")]
    end

    Yahoo -->|read-only IMAP| Fetch
    Fetch <--> State
    Fetch --> Body
    Body -.-> Rule
    Rule -->|yes| Label
    Rule -->|no| Model
    Model --> Label
    Label -.-> Digest

    Yahoo -->|read-only IMAP| Export
    Export --> CSV
    CSV -->|sender and subject| Rule
    CSV -->|correct labels| Eval
    Label --> Eval
    Eval --> Scores
```

### How it works

1. **Fetch.** The agent connects to Yahoo over IMAP and asks only for emails that arrived since the last run. The first run takes the newest 100. Later runs take up to 100, oldest first, so a backlog is worked through over several runs.
2. **Extract.** Each email body becomes plain text of at most 3,000 characters. The plain text version is preferred, with HTML as the fallback.
3. **Classify.** The classifier looks at the sender and subject; it does not use the body yet. Subjects mentioning payment or bank details are labelled `action` by a fixed rule. The local model labels everything else, and any reply that is not one of the four labels becomes `action`.
4. **Digest (planned).** The labelled emails will be grouped into one morning summary.

### Measuring quality

A separate path checks how good the classifier is. Recent emails are exported to a CSV file and labelled by hand, then `evaluate.py` compares the classifier with those labels. It reports:

- **Accuracy:** the share of all emails labelled correctly.
- **Action recall:** of the emails that needed action, how many were caught. This shows how much is being missed.
- **Action precision:** of the emails called `action`, how many really were. This shows how many false alarms there are.

Each run is added to `data/scores.csv`, so changes to the prompt or model can be compared over time.

## Key design decisions

- **Read-only inbox.** The agent cannot delete, move or send emails, and reading one does not mark it as read.
- **Local AI.** Classification goes through Ollama, so with a model running on your own machine no email content is sent to an outside AI service.
- **Rules before AI.** A change of payment details is too important to leave to a model, so a fixed rule handles it.
- **Email text is untrusted.** The prompt tells the model never to follow instructions found in an email. The model can only choose a label, not take actions.
- **Safe to rerun.** Connection problems are tried up to three times. The saved position moves only after a successful fetch, so a failed run does not skip emails.
- **Private by default.** The fetch log records counts and error types, never addresses, subjects or bodies. Credentials and email data are kept out of Git.

## Current status

| Part | State |
|---|---|
| Read-only connection and fetching new emails | Built |
| Plain text extraction | Built |
| Classifier using sender and subject | Built |
| Evaluation against hand-written labels | Built |
| Classifying newly fetched emails | Planned |
| Morning digest | Planned |
| Automatic daily run | Planned |

## Project structure

| Path | Purpose | In Git |
|---|---|---|
| `src/email_agent/inbox.py` | Connects to Yahoo, fetches new emails and tracks the position | Yes |
| `src/email_agent/body.py` | Turns an email body into short plain text | Yes |
| `src/email_agent/classify.py` | Holds the prompt and payment rule, and returns a label | Yes |
| `scripts/` | Commands run by hand, listed under [Usage](#usage) | Yes |
| `tests/` | pytest tests | Yes |
| `data/` | Private emails, labels, scores, log and position. Created by the scripts | No |

## Setup

You need [Git](https://git-scm.com/downloads) and [uv](https://docs.astral.sh/uv/getting-started/installation/). You do not need to install Python: uv downloads the right version if it is missing.

1. Install uv, then open a new terminal so that the `uv` command is found.

   Windows (PowerShell):

       powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

   macOS or Linux:

       curl -LsSf https://astral.sh/uv/install.sh | sh

2. Download the project and go into its folder:

       git clone https://github.com/AF332/email-agent.git
       cd email-agent

3. Install the dependencies:

       uv sync

4. Run the tests:

       uv run pytest

The last line should say that all tests passed. The tests do not need a `.env` file, an email account or Ollama.

## Usage

The scripts need a Yahoo account with an app password. `evaluate.py` also needs [Ollama](https://ollama.com/download) running with a model downloaded (`ollama pull <model>`).

Create a file called `.env` in the project root:

    YAHOO_ADDRESS=you@yahoo.com
    YAHOO_APP_PASSWORD=your-app-password
    OLLAMA_MODEL=your-model-name

Run a script from the project root with:

    uv run --env-file .env scripts/<name>.py

| Script | What it does |
|---|---|
| `check_login.py` | Checks the login and prints the number of emails in the inbox |
| `fetch_new.py` | Fetches emails since the last run, prints counts and saves the position. It does not save or label the emails yet |
| `export_emails.py` | Saves the date, sender and subject of the 100 newest emails to `data/emails.csv`. It never overwrites an existing file |
| `evaluate.py` | Scores the classifier against your labels and prints the mistakes, including their senders and subjects |

### Labelling emails for evaluation

`data/emails.csv` has the columns `Date`, `Sender`, `Subject`, `Label` and `Note`. Fill in `Label` for every row before running `evaluate.py`; `Note` is optional.

- Label each email by what it needs when it arrives, not by what happens to it later.
- If unsure whether it is `action`, choose `action`.
