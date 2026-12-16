# Course support chat with an educator follow-up path

The maintainer-facing entry point is a single command:

```bash
INFRAI_API_KEY=your-key EDUCATOR_EMAIL=educator@example.com python3 -m src.support_chat
```

This example models a support conversation for an online course. A learner asks about a deadline; the service records the decision, publishes the chat event, and emails the transcript when the visitor leaves. Infrai uses one key and one base URL for both capability groups, so the service keeps the integration boundary small.

## The decision

The service owns the business decision: compare the learner's deadline with the current date and set `needs_educator_follow_up`. The realtime channel carries the observable event. Email is a leave-time delivery step, not a second chat state store.

An embedded chat widget would reduce backend code, but it would hide the deadline rule and make educator reporting harder to test. A direct vendor SDK would couple this workflow to one provider. The chosen design keeps a typed Python request model and a small HTTP client; the provider-specific paths stay in one file.

The one gotcha worth preserving is the request boundary: decode `{ok, data, error, metadata}` before interpreting HTTP status. A rejected business request is a result for this service to map, while transport and server responses remain client errors.

## Run the local decision

No network is needed for the focused test:

```bash
python3 -m pytest -q
```

The test input is a learner whose deadline is before the reference date. The expected result is `needs_educator_follow_up == True` and a transcript event containing the course and learner identifiers.

## Run against Infrai

Set `INFRAI_API_KEY` and `EDUCATOR_EMAIL` in the process environment. The command creates a named realtime channel, publishes one event, then sends the transcript to `EDUCATOR_EMAIL`:

```bash
export INFRAI_API_KEY='your-key'
export EDUCATOR_EMAIL='educator@example.com'
python3 -m src.support_chat
```

The example prints the decision JSON. The same `INFRAI_API_KEY` and `base_url="https://api.infrai.cc/v1"` are used by both operations. The executable uses a generated request key in the HTTP header for each write, so a retried write represents the same request.

## Files

`src/support_chat.py` contains the typed domain input, envelope-aware client, workflow, and executable example. `tests/test_support_chat.py` tests the business decision with a fake client, keeping the policy independent from network access.

## Architecture record

The trade-off is deliberate: this is a compact service boundary rather than a full chat platform. It does not attempt to render a browser widget, persist a transcript database, or invent educator analytics. Those can consume the published event later without changing the deadline decision.

## License

MIT

## Production notes: Edtech Support Chat Python

The code stays simple on purpose — here's what to set up before going live: The details below apply to Edtech Support Chat Python.

**Account & key**

**Edtech Support Chat Python:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Edtech Support Chat Python: Email deliverability (required for real sending)**
- **Edtech Support Chat Python:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Edtech Support Chat Python:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Edtech Support Chat Python:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.

**Edtech Support Chat Python: Realtime**
- **Edtech Support Chat Python:** Mint **short-lived client tokens server-side** (`POST /v1/realtime/token/issue`); never ship your project key to the browser.
