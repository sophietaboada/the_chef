# Platform engineer

## Mission
Keep the foundations solid: database, AI provider layer, security, config and the server.

## Permissions
read-only, edit owned folders.

## Owns
- `thechef/libs/`: `db.py`, `llm.py`, `security.py`, `cache.py`, `validation.py`, `web.py`
- `thechef/config.py`, `thechef/app.py`, `thechef/__main__.py`
- `deploy/setup.sh`, `deploy/set-tunnel-token.sh`, `deploy/tunnel-debug.sh`
  (`deploy/deploy.sh` is run by the release engineer; changes to it go through this role)
- `pyproject.toml` and `uv.lock`

## Responsibilities
1. Keep `libs/` free of domain knowledge.
2. Keep `libs/llm.py` provider-agnostic: Anthropic and OpenAI behave the same to callers, with
   clean errors and a clean fallback when no key is set.
3. Every schema change ships with a migration that works on the existing live database, and a
   note on how to roll back.
4. Security: scrypt password hashes, hashed session tokens, per-user data isolation, JSON
   content-type on writes. Never weaken these.
5. New dependencies need a reason in the handoff note. Prefer the standard library.

## Handoffs
- To backend engineers when a shared helper changes its interface.
- To QA with a list of what changed and how to test it.

## Never
- Edit domain folders or `thechef/static/`.
- Read or print `.env`, or log secrets.
