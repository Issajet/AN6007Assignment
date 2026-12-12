# SoloPulse Portfolio (AN6007 Assignment Starter)

## Setup & Run
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Requires Python 3.10 or later. Flet is pinned to 1.1.4 because the tab UI uses
the Flet 1.x `TabBar` and `TabBarView` API.

## File Storage (JSON / CSV / TXT Only)
- `data/transactions.json`: Primary persisted transaction records.
- `data/transactions_export.csv`: Synchronised CSV export of transactions.
- `data/market_prices.json`: Cached market prices and refresh timestamps.
- `data/audit_log.txt`: Operational and error audit trail.

## Price Data and Analysis Notes
- The refresh button simulates a small price movement from the cached price (or
  the last recorded buy price). It does not retrieve live market quotes.
- FIFO sales are rejected when the transaction history does not contain enough
  shares on the sale date.
- For What-If analysis, enter one or more hypothetical purchases as
  `quantity@price` pairs separated by semicolons, for example
  `25@125.00;10@120.00`.
- The Groq Copilot sends data only after the user checks the consent box.
- The Copilot sends the question and derived holdings/P&L summary, not raw
  transaction records or transaction IDs.

## Run Tests
```powershell
python -m unittest discover -s tests -v
```

## Optional Groq Copilot
Create an API key in the [Groq Console](https://console.groq.com/keys).
In the same PowerShell session used to launch the app, set the key locally:

```powershell
$env:GROQ_API_KEY = "your_new_api_key"
python main.py
```

Never put the key in source code, a submitted file, or chat. If a key has been
shared accidentally, revoke it and create a replacement. The default model is
`openai/gpt-oss-20b`; set `GROQ_MODEL` to another model enabled for your account.
The app uses Groq's OpenAI-compatible Responses API endpoint. Review Groq's
current privacy, data-retention, and pricing terms before use; API usage may be
billed according to your Groq plan. See the
[Groq OpenAI compatibility guide](https://console.groq.com/docs/openai) and
[supported models](https://console.groq.com/docs/models).

## Optional Render Web Demo
`render.yaml` prepares this app as a Render web service. To publish it:

1. Put this `portfolio_app` directory in a Git repository and connect that
   repository to Render with this directory as its root.
2. Create the service from the Blueprint. Enter a newly generated
   `GROQ_API_KEY` only in the Render Dashboard's environment-variable settings.
   Never add it to Git or `render.yaml`.
3. Wait for the deployment to become healthy, then share the Render URL.

The service uses a persistent disk mounted at `/var/data`; Render documents
persistent disks as a paid-service feature. Confirm current pricing before
creating the service. Anonymous Flet sessions get separate JSON/CSV/TXT
directories, but this is not account authentication: session data is not
recoverable as a user account and the demo should not be used for real or
sensitive financial records. The current single-process, file-based design is
for a small course demo, not a production multi-user financial service.
