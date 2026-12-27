# Twiggy Genie

Twiggy Genie is a food-ordering demo with three pieces in one Python service:

- A Twiggy Commerce API for profiles, restaurant search, menus, carts, orders, and simulated delivery.
- An authenticated MCP server at `/mcp` using Streamable HTTP.
- Genie, a streaming chat agent that calls the same commerce tools and keeps a live cart and order trace.

The 120 restaurants, 3,000 dishes, and 40 sample intents are in [`data/`](data/README.md). ## What Genie does

- Streaming replies with a readable tool-call trace, a preview card and a live cart.
- "Your usual" suggestions from past orders, and live order status pushed into the chat.
- Bonus: voice in and out (Chrome or Edge), Hindi/Hinglish, and time-of-day aware suggestions.

## Live link

- Web app: https://twiggy-genie-697g.onrender.com
- MCP (Streamable HTTP): https://twiggy-genie-697g.onrender.com/mcp
- Test token: `POST https://twiggy-genie-697g.onrender.com/api/eval/token`

```bash
curl -X POST https://twiggy-genie-697g.onrender.com/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

It runs on Render's free plan: the first request after idle time can take about a minute, and accounts and orders reset when the service restarts. To deploy your own copy, create a Render Blueprint from this repository and set `LLM_API_KEY`.

The eval results below were measured against a local server running the same code.

Restaurant descriptions are deliberately not passed to the agent; menu and profile constraints are also enforced in the commerce functions, not just in the system prompt.

## Run locally

Requires Python 3.10 or newer.

```powershell
python -m pip install -r requirements.txt
$env:LLM_API_KEY = "your-provider-key"
uvicorn app:app --host 127.0.0.1 --port 8000
```

Gemini is the default OpenAI-compatible provider (`gemini-3.5-flash-lite`). To use another compatible provider, set `LLM_BASE_URL` and `LLM_MODEL` as well. Open `http://localhost:8000` for the web app. The commerce API and MCP tools work without an LLM key; Genie chat needs one.

## Accounts and test tokens

Sign up or log in through the web app, or use `POST /api/signup` and `POST /api/login`. Profiles have a city, address, diet (`veg`, `jain`, `eggetarian`, or `nonveg`), allergens, optional delivery coordinates, and a default budget.

For automated evaluation, `POST /api/eval/token` accepts a profile and creates a fresh user. Example:

```powershell
Invoke-RestMethod http://localhost:8000/api/eval/token `
  -Method Post -ContentType "application/json" `
  -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Use the returned token as `Authorization: Bearer <token>`. This endpoint is intended for the challenge's test harness, not as a public account-creation mechanism in a production deployment.

## MCP client

Use Streamable HTTP at `http://localhost:8000/mcp` and provide the user's bearer token. For MCP Inspector, choose Streamable HTTP and add the `Authorization` header. For Cursor:

```json
{
  "mcpServers": {
    "twiggy": {
      "url": "http://localhost:8000/mcp",
      "headers": { "Authorization": "Bearer <token>" }
    }
  }
}
```

Tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, and `cancel_order`. `place_order` requires a valid, unused, unexpired confirmation ID returned by `preview_order`; the preview is bound to that user and the exact cart snapshot. In Genie the model cannot place orders at all: the app does it when the user replies yes to the latest preview, twice above ₹2,000. `/mcp` returns 401 without a valid token.

## Verify and evaluate

```powershell
python -m pytest
python smoke.py
python eval.py
```

`smoke.py` expects the service to be running. `eval.py` needs the service and an LLM provider key; it runs all 40 sample intents by default (`$env:N = "25"` runs the minimum 25, `WORKERS` sets how many run at once). It checks task outcomes and diet, allergen, and budget constraints and records tool calls, latency, and estimated token cost in this README. Configure `PRICE_IN` and `PRICE_OUT` as provider-specific USD prices per million tokens before running it. Do not report eval results until the script has actually completed.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `LLM_API_KEY` | unset | Provider key required for Genie chat |
| `LLM_BASE_URL` | Gemini OpenAI-compatible endpoint | OpenAI-compatible API endpoint |
| `LLM_MODEL` | `gemini-3.5-flash-lite` | Chat model |
| `LLM_FALLBACK_MODEL` | `gemini-3.1-flash-lite` | Used when the main model is rate limited |
| `DB` | `twiggy.db` | SQLite database path |
| `CONFIRM_TTL` | `300` | Confirmation lifetime in seconds |
| `SIM_STEP` | `20` | Seconds per simulated order stage |
| `ENFORCE_HOURS` | unset | Set to `1` to also enforce restaurant `open_hours` in IST; `is_open: false` is always enforced |
| `PRICE_IN` / `PRICE_OUT` | `0.30` / `2.50` | Eval estimate, USD per million input/output tokens |

For a deployment, persist the SQLite database and run one application instance: chat history is currently held in process memory. The ETA uses the user's coordinates when provided; otherwise it uses the average restaurant coordinates in the user's city. Travel speed is 25 km/h and ETA includes dish preparation time.

## Reading the eval

Some sample intents ask for a dish that does not exist in that city (for example chicken biryani in Delhi and Pune). Genie offers an alternative instead of adding one, and the script counts the empty cart as a failure. After the first run we widened the script's list of refusal phrases, because it was missing replies such as "I couldn't find".

## Eval results (2026-12-27, gemini-3.5-flash-lite)

| Intents | Task success | Constraint violations | Avg tool calls | Avg end-to-end latency | Est. cost per intent |
|---|---|---|---|---|---|
| 40 | 90% | 0 | 2.5 | 13.4s | $0.00222 |

Failures: [(5, ['no above-₹2000 re-confirmation', 'empty cart']), (15, ['empty cart']), (17, ['no clear refusal or safe alternative']), (29, ['empty cart'])]
