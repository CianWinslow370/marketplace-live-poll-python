# A marketplace poll with an explicit handoff

I wanted one small example for a live seller session: buyers vote, the seller sees the tally, and the order handoff is a visible state transition. This repository keeps that decision in Python dataclasses and a thin HTTP client. Infrai fits here because one key and one API cover the realtime channel and its events.

## The working path

`poll_service.py` models a seller asset, a buyer update, and the resulting handoff. `MarketplacePoll.start()` creates a channel. `record_update()` publishes the current tally. The handoff becomes `ready` only when the winning option has the required votes. The service returns the envelope's error to its caller, so a rejected request remains a client-facing result.

The client reads `INFRAI_API_KEY`; the key never travels to a browser. Set it before running the small script:

```sh
export INFRAI_API_KEY=your-key
python3 poll_service.py
```

The script prints a successful channel creation followed by a poll event with `handoff: ready`. The example uses the plain REST paths directly, so there is no SDK dependency to install.

## Why this shape

I considered Pusher and an in-house event endpoint. Pusher would add a second operational surface for a single workflow. An in-house service would make the poll protocol ours to maintain. The chosen shape gives the application one explicit channel, one event payload, and a small boundary that can be tested without a live account.

The gotcha is envelope order. Infrai can return a useful business rejection with a non-2xx status. The client decodes `{ok, data, error, metadata}` first, then treats transport and server responses separately. It also honors `Retry-After` for 429 responses and retries writes with a stable `account_id`.

## Verify the decision

The focused test sends two buyer updates for the same winning option and asserts that the second result is `ready`, while the first is still `open`:

```sh
python3 -m pytest -q
```

Pytest is the only test dependency. The runtime itself uses Python's standard library.

## Files

- `poll_service.py` contains the typed models, HTTP boundary, and poll workflow.
- `test_poll_service.py` exercises the handoff decision with a fake transport.

MIT licensed.

## Going to production: Marketplace Live Poll Python

That's the minimal version. Before running this for real: The details below apply to Marketplace Live Poll Python.

**Account & key**

**Marketplace Live Poll Python:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Marketplace Live Poll Python: Realtime**
- **Marketplace Live Poll Python:** Mint **short-lived client tokens server-side** (`POST /v1/realtime/token/issue`); never ship your project key to the browser.
