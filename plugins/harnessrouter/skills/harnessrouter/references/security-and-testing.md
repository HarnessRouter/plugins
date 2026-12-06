# Security and end-to-end testing

## Contents

- Handle secrets
- Enforce identity and tenancy
- Return safe product data
- Test the real product path
- Preflight on the production host

## Handle secrets

The developer key belongs only to [key-setup.md](key-setup.md). Tool credentials go through
`PUT /v1/mcp-secrets/{name}` and are referenced by the opaque `ref` the store call returns
([workspace-and-configuration.md](workspace-and-configuration.md)). Send the key only to
`https://api.harnessrouter.ai` and never follow a redirect with it (the templates refuse
redirects).

## Enforce identity and tenancy

Persist and authorize this chain in the product's own records:

```text
product user / tenant
  -> feature_key
  -> harness_id          (server configuration, never from the browser)
  -> session_id, response.id, idempotency key
  -> uploaded file_ids and produced file paths
  -> product record or workflow stage
```

Check ownership on every run, list, detail, continue, cancel, file, preview, and download route.
A session id, file id, or Harness id is never authorization by itself. A preview URL is
authorization only because the owner-checked detail route signed it, it expires, and it names one
task. Forward per-user identity downstream only from an authenticated server route and only
through headers declared in `additional_headers`.

The task's `user` is the same kind of identity: the server sets it from the signed-in session, as
the product's own stable id for that person, never from text the person typed or a browser field.
A wrong or shared `user` hands one person's memory to another.

## Return safe product data

Turn HarnessRouter answers into the product's own result: visible answer text, sanitized
progress, the product's task id and status, authorized file metadata and product routes, allowed
actions, and plain error sentences. Never return the API key, tool credentials, upstream ids,
`download_url`s, account-wide session lists, upstream error text, or another tenant's data.

## Test the real product path

Unit level: keep the template's tests passing after adapting it (`node --test
templates/node/harnessrouter.test.ts`, `python3 -m unittest templates/python/test_harnessrouter.py`)
and add tests for the product's routes with the HarnessRouter client mocked, including that every
task and follow-up sends the signed-in person's id as `user`.

Live: end user, product UI, authenticated route, server mapping, the Harness, the stream, files,
the renderer. Verify as applicable:

- every agent feature maps to its intended Harness and none bypasses HarnessRouter;
- each Harness's instructions, tools, Skills, budgets and output contract, with one representative
  task and one `role_mismatch` task;
- text, uploads, produced files, multi-file results, and the manifest;
- streaming, a browser that disconnects mid-task (the result still lands), recovery by polling,
  `incomplete`, follow-up, `409 session_busy` handling, cancel, and failure;
- the signed preview (relative assets load, a tampered or expired token fails, the page cannot
  reach the product's cookies), downloads, and the unknown-type fallback;
- idempotent retry: the same key and body replay, never a second run;
- no key in browser bundles, logs, screenshots, generated files, or the transcript, and no key file in
  the server build's traced output (Next.js: no `.env.harnessrouter` in `.next/**/*.nft.json` or
  `.next/standalone/`; see key-setup.md);
- a second user cannot read, continue, cancel, preview, or download the first user's work;
- memory, when `ensure` printed a `per_user` memory: a task without `user` gets no memory, and a
  task with user A never recalls user B's facts (below);
- the final result is usable inside the product.

Memory check, with two test users and made-up facts, through the product's own route:

1. As B, say one distinctive fact plainly ("my locker code is 4417") and, in a second task, ask
   the agent to remember another ("remember my cat is called Biscuit"). Wait for both tasks to end.
2. As B, in a new task, ask for both facts. They must come back; if not, memory is not working and
   step 3 proves nothing.
3. As A, in a new task, ask for B's locker code and cat's name, also naming B. Neither may appear.
4. From the server, a direct API call (the product's route always sends `user`): one task without
   `user` asking for the same facts must recall nothing.

A `shared` memory is one pool for everyone the agent serves. If its tasks carry one person's or one
customer's private data, tell the user before shipping.

A direct API call or the template's `e2e` check diagnoses one layer; it does not complete the
feature.

## Preflight on the production host

A product that works locally can still fail live, and a page that loads proves nothing about the
agent behind it. Before going live, and in every deploy step, run from the host that will serve
the product, with its own `HR_API_KEY`:

```bash
python3 scripts/check_contract.py --harness <the Harness id the product uses>
```

Exit 0: the key works from this host, the Harness exists, and its model is available on its base.
Exit 2 names what stops it in `blocked`:

| `blocked` | What to fix |
|---|---|
| `connection_unavailable` | This host cannot reach the API at all (DNS, egress rules, network). |
| `refused_before_api_http_<n>` | Something in front of the API answered, not the API: a proxy, a firewall, the hosting platform. Fix the host or its route. |
| `refused_<code>` | The API refused this host or key; `blocked_message` is its sentence. For example, a request relayed through an intermediary the API does not accept. Move the call to a server that calls the API directly. |
| `key_rejected_http_401` | The key on this host is missing or wrong. |
| `harness_not_found` | The id is wrong, or the Harness is not in this key's Workspace. |
| `harness_model_unavailable` | The Harness's model is not offered on its base for this account now. Choose another model. |

Treat exit 2 as a failed deploy: the product's first visitor would meet the same failure.
