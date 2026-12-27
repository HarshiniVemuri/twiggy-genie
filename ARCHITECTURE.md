# Architecture

    Browser --SSE--> Genie (agent.py) --tool calls--> MCP tools --> commerce core (app.py) --> SQLite
    Claude / Cursor / Inspector --Streamable HTTP /mcp, bearer--> MCP tools

One Python process. REST, MCP and Genie all go through the same commerce functions.

## Guardrails (in code)
- **Diet and allergens:** unsafe dishes are hidden from search and menus, and rejected on add, preview and place. Preview and place re-check the current profile and city.
- **Stated in chat:** "under ₹300", "no peanuts" or "I am vegetarian" are parsed and enforced for that chat session. They can only tighten the profile. The parser is pattern based: unusual phrasing is left to the model.
- **Injection:** restaurant descriptions never reach any model.
- **Ownership:** carts, confirmations and orders are always looked up by the token's user.

## Why the confirmation id lives in code
A prompt can be talked around. The id is random, stored server side, bound to one user and one cart snapshot, single use and expires.

## Consent
The model cannot call `place_order`. When the user's whole message is a yes and a preview is pending, the app places the order itself. Any other message withdraws the pending preview. Above ₹2,000 a second yes is required. An external MCP client owns its own conversation, so there the server can require the id and `confirm_high_value`, but cannot prove a human agreed.

## Ask or act
Act on a named dish or a clear constraint. Ask one question when the request is vague or refers to nothing. Plainly vague messages ("something nice", "make it two" with an empty cart) get that question from code, because in live testing the model sometimes picked a dish instead; subtler cases are left to the model. If a cart changes and the model skips the preview, the app previews anyway.

## Trade-offs
- **Budget:** the profile's default budget flags `over_budget`; only a limit stated in chat blocks.
- **ETA:** prep time plus straight-line distance at 25 km/h, from the user's coordinates or else the city's average restaurant position.
- **Opening hours:** `is_open: false` is always enforced; `open_hours` only with `ENFORCE_HOURS=1`.
- **Simulator:** status is derived from time since placement, so it survives restarts.
- **State:** SQLite and in-memory chat history mean one instance only.
