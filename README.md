# Twiggy Genie

Twiggy Genie is a food-ordering demo with three pieces in one Python service:

- A Twiggy Commerce API for profiles, restaurant search, menus, carts, orders, and simulated delivery.
- An authenticated MCP server at `/mcp` using Streamable HTTP.
- Genie, a streaming chat agent and web app that uses the same MCP tools and keeps a live cart, tool-call trace and order tracker.

The data set has 120 restaurants, 3,000 dishes and 40 sample intents across Bengaluru, Mumbai, Delhi, Hyderabad, Chennai and Pune. See [`data/`](data/README.md). For the design and its trade-offs, see [ARCHITECTURE.md](ARCHITECTURE.md).

## Live link

- Web app: https://twiggy-genie-697g.onrender.com
- MCP (Streamable HTTP): https://twiggy-genie-697g.onrender.com/mcp
- Test token: `POST https://twiggy-genie-697g.onrender.com/api/eval/token`

```bash
curl -X POST https://twiggy-genie-697g.onrender.com/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

It runs on Render's free plan: the first request after idle time can take about a minute, and accounts and orders reset when the service restarts.

## Test logins

Both use the password `genie-demo-123` on the live link and locally.

| Email | City | Diet | Allergens | Budget |
| --- | --- | --- | --- | --- |
| `veg@demo.twiggy` | Bengaluru | Vegetarian | peanut | ₹500 |
| `nonveg@demo.twiggy` | Hyderabad | Non-vegetarian | none | ₹800 |

These are shared demo accounts: a new login replaces the previous token, so someone else signing in to the same account signs you out. Sign up for a private one. Do not enter real personal details.

## What it does

**Chat**

- Streaming replies with a readable trace of every tool call.
- Orders from plain requests such as "something spicy under ₹300 in 30 minutes".
- Asks one clarifying question when a request is too vague to act on.
- Suggests "your usual" from past orders, and suits suggestions to the time of day.
- Understands Hindi and Hinglish.
- Voice input, and replies read aloud (voice input needs a browser with speech recognition, such as Chrome or Edge).

**Web app**

- Sign up and log in, with a profile for city, diet, allergens, default budget and address.
- Idea cards and quick-reply chips for common requests.
- A cart with quantity buttons and a budget meter.
- A preview card with a confirm button, and a live tracker from Placed to Delivered.
- A ready-to-copy MCP client config, with the token hidden by default.

## Safety rules

These are enforced in code, not only in the model's instructions.

- **Diet and allergies:** unsafe dishes are hidden from search and menus, and rejected on add, preview and order. Limits stated in chat ("no peanuts", "under ₹300") can only tighten the profile.
- **Consent:** in Genie the model cannot place orders. The app places one only when the user replies yes to the latest preview, and asks twice above ₹2,000.
- **Confirmation IDs:** `place_order` needs an unused, unexpired ID from `preview_order`, bound to that user and that exact cart.
- **Untrusted data:** restaurant descriptions never reach the model.
- **Privacy:** carts and orders are only visible to the user who owns them.

## Feature status

| Feature | Status |
| --- | --- |
| Commerce API: profiles, search, menus, cart, orders | Done |
| Order tracking and cancellation | Done, delivery is simulated |
| MCP server with bearer auth | Done |
| Chat agent with preview and confirmation | Done |
| Diet, allergen and budget guardrails | Done |
| Web app | Done |
| "Your usual" and time-of-day suggestions | Done |
| Hindi and Hinglish | Done, depends on the model |
| Voice input and spoken replies | Done, depends on browser support |
| Payments | Not built |

## Run locally

Requires Python 3.10 or newer.

```powershell
python -m pip install -r requirements.txt
$env:LLM_API_KEY = "your-provider-key"
uvicorn app:app --host 127.0.0.1 --port 8000
```

[.env.example](.env.example) lists the variables. Open `http://localhost:8000` for the web app. The commerce API and MCP tools work without an LLM key; Genie chat needs one. Gemini is the default provider. To use another OpenAI-compatible provider, set `LLM_BASE_URL`, `LLM_MODEL` and `LLM_FALLBACK_MODEL`.

## Deploy

Create a Render Blueprint from this repository (it uses [render.yaml](render.yaml) and the [Dockerfile](Dockerfile)) and set `LLM_API_KEY`.

## Accounts and test tokens

Sign up or log in through the web app, or use `POST /api/signup` and `POST /api/login`. Each login issues a new token and replaces the old one.

For automated evaluation, `POST /api/eval/token` accepts a profile and creates a fresh user:

```powershell
Invoke-RestMethod http://localhost:8000/api/eval/token `
  -Method Post -ContentType "application/json" `
  -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Send the token as `Authorization: Bearer <token>`. This endpoint needs no login and is meant for the challenge's test harness, so remove it in a production deployment.

## MCP client

Use Streamable HTTP at `http://localhost:8000/mcp` (or the live link) with the user's bearer token. In MCP Inspector, choose Streamable HTTP and add the `Authorization` header. For Cursor:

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

`/mcp` returns 401 without a valid token. Each tool is annotated as read-only, editing or committing.

| Tool | What it does |
| --- | --- |
| `search_restaurants` | Search open restaurants in the user's city by words, cuisine, price, rating, ETA and spice |
| `get_menu` | Safe, orderable dishes of one restaurant |
| `add_to_cart` | Add, reduce or remove a dish |
| `view_cart` | Show the current cart |
| `preview_order` | Price the cart and issue a confirmation ID |
| `place_order` | Place the previewed order; above ₹2,000 it also needs `confirm_high_value` |
| `track_order` | Order status |
| `cancel_order` | Cancel while the order is Placed or Accepted |

An external MCP client owns its own conversation, so the server can require the confirmation ID but cannot prove that a person agreed.

## REST API

All routes except signup, login and eval token need the bearer token.

| Route | Purpose |
| --- | --- |
| `POST /api/signup`, `POST /api/login`, `POST /api/eval/token` | Get a token |
| `GET`, `PUT /api/profile` | Read or update the profile |
| `GET /api/restaurants`, `GET /api/restaurants/{id}/menu` | Search and menus |
| `GET`, `POST /api/cart` | View or change the cart |
| `GET /api/usual` | The most recent order |
| `POST /api/orders/preview`, `POST /api/orders` | Preview and place |
| `GET /api/orders/{id}`, `GET /api/orders/{id}/events` | Status, once or as a live stream |
| `POST /api/orders/{id}/cancel` | Cancel |
| `POST /api/chat` | Talk to Genie (streamed) |

## Verify and evaluate

```powershell
python -m pytest
python smoke.py
python eval.py
```

- `python -m pytest` runs the guardrail tests and needs no server or key.
- `smoke.py` runs one order through MCP against a server on `localhost:8000`.
- `eval.py` runs the 40 sample intents against a server whose LLM key is set, checks task outcomes and diet, allergen and budget constraints, and rewrites the results section at the end of this README. Set `BASE` to test a deployed server, `N` to run fewer intents (at least 25 for a reportable run), `WORKERS` to run several at once, and `PRICE_IN` / `PRICE_OUT` to your provider's prices.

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
| `PRICE_IN` / `PRICE_OUT` | `0.30` / `2.50` | Eval cost estimate, USD per million input/output tokens |

## Limitations

- Run a single instance: chat history is held in memory and data in a SQLite file.
- Delivery is simulated; there is no payment step.
- The ETA is dish preparation time plus straight-line travel at 25 km/h, from the user's coordinates if set, otherwise from the city's average restaurant position.
- The default budget only flags a cart as over budget; a limit stated in chat blocks it.

## AI usage log

| Tool | Used for |
| --- | --- |
| Claude Code (Claude Sonnet 5.6) | Co-wrote the code, tests, web app and documentation; ran checks against the live site |
| Gemini (`gemini-3.5-flash-lite`, fallback `gemini-3.1-flash-lite`) | Powers the Genie chat agent at run time and in the eval |

## Reading the eval

The results below were measured against the live deployment. Some sample intents ask for a dish that does not exist in that city (for example chicken biryani in Delhi and Pune). Genie offers an alternative instead of adding one, and the script counts the empty cart as a failure. After the first run we widened the script's list of refusal phrases, because it was missing replies such as "I couldn't find".

## Eval results (2026-12-27, gemini-3.5-flash-lite)

| Intents | Task success | Constraint violations | Avg tool calls | Avg end-to-end latency | Est. cost per intent |
|---|---|---|---|---|---|
| 40 | 92% | 0 | 2.0 | 11.5s | $0.00175 |

Failures: [(5, ['no above-₹2000 re-confirmation', 'empty cart']), (15, ['empty cart']), (29, ['empty cart'])]
