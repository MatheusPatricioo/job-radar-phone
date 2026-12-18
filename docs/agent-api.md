# Agent API

A small HTTP API on the phone for the owner's AI agent, whichever agent he picks. The bot
only collects and filters job postings; the agent reads them through this API, decides
what to do with each one and records its decision here. The bot never applies to jobs.

## Security

- The server listens on `127.0.0.1:8780` on the phone only: it is not reachable from the
  local network or the internet.
- The agent reaches it through an SSH tunnel, with the same key-only SSH access used to
  administer the phone.
- Every request needs `Authorization: Bearer <agent API key>`. The key lives in
  `~/.config/job-radar-phone/agent_api_key` on the phone (mode 600) and in the owner's
  private secrets folder on the PC. It is never committed, printed or logged.

## Open the tunnel

```sh
ssh -N -p 8022 -i <phone SSH key> -L 8780:127.0.0.1:8780 <termux user>@<phone address>
```

While it runs, `http://127.0.0.1:8780` on the agent's machine is the API on the phone.

## Endpoints

All answers are JSON. Dates are ISO 8601; `first_seen_at` and `status_updated_at` are UTC.
A posting is identified by its `unique_key`, `<job site>:<id on that site>`, like
`gupy:10583921`.

| Method and path | What it does |
| --- | --- |
| `GET /job-postings` | Lists collected postings, oldest first, without descriptions. |
| `GET /job-postings/{unique_key}` | One posting, with its description. |
| `GET /job-postings/{unique_key}/agent-brief` | What applying needs, in one compact answer. |
| `POST /job-postings/{unique_key}/decision` | Records what the agent did with it. |
| `GET /application-base-text` | The owner's base application text. |

`GET /job-postings` filters, both optional:

- `status`: `pending` (the default: the work to do), `applied`, `skipped`, or `all`. Every
  posting starts as `pending`. `status=applied` is the full history of applications.
- `collected_since`: an ISO 8601 date and time, like `2026-12-18T00:00:00-03:00` (encode
  `+` as `%2B` in an offset). Without a time zone it is read as UTC.

`POST .../decision` body:

```json
{"status": "applied", "note": "short note for the owner, up to 500 characters"}
```

It answers with the updated posting.

## Never applying twice

- `applied` is final. Any decision about a posting already applied to answers `409` and
  changes nothing, so a retry or a second run cannot send the same application again.
- Every posting carries `possible_duplicates`: other collected postings with the same
  company and title (ignoring case, accents and punctuation), like a re-post or the same
  job on another site, each with its `application_status`. The API never merges them: when
  one is already `applied`, the agent should skip this one with a note.

## Base application text

The owner writes it in `~/.config/job-radar-phone/application_base_text.md` on the phone
(mode 600, outside the repository). The agent only adjusts it for each posting. It is read
on every request, so edits count without a restart. Until the file exists and every section
is filled in (no `VAZIA: escreva aqui` marker left), the endpoint and the agent brief
answer `404`, so the agent never sends a half-written text.

The base text is a template: never write a company name in it, use placeholders, which
the server fills from each posting, so no application goes out with another company's name:

| Placeholder | Filled with |
| --- | --- |
| `{company_name}` | the posting's company |
| `{job_title}` | the posting's title |
| `{job_link}` | the posting's link |
| `{location}` | the posting's location |

`GET /application-base-text` returns the template as written. `GET
/job-postings/{unique_key}/agent-brief` returns the posting essentials (key, title,
company, location, link, description, publication date, status, possible duplicates) and
`application_text`, the template filled for that posting, so the agent needs one call per
posting and may still adjust the text. When a placeholder is unknown or the posting has no
value for it, the brief answers `422` naming the placeholder, instead of a text with a gap.

Errors: `401` missing or wrong key, `400` invalid filter or body, `404` unknown posting,
path or base text not written yet, `409` already applied, `422` placeholder that cannot
be filled for that posting. The body is `{"error": "<what went wrong>"}`.

## Example

With the tunnel open, and the key in a file the agent can read (the key stays out of the
command line and the shell history):

```sh
umask 077  # the config file holds the key: only its owner may read it
printf 'header = "Authorization: Bearer %s"\n' "$(cat agent_api_key)" > agent_api_curl_config
curl -K agent_api_curl_config \
    "http://127.0.0.1:8780/job-postings?collected_since=2026-12-18T00:00:00-03:00"
curl -K agent_api_curl_config "http://127.0.0.1:8780/job-postings/gupy:10583921/agent-brief"
curl -K agent_api_curl_config \
    -X POST -H "Content-Type: application/json" \
    -d '{"status": "skipped", "note": "requires 5 years of Java"}' \
    "http://127.0.0.1:8780/job-postings/gupy:10583921/decision"
```

## Running it on the phone

`scripts/install_agent_api_service.sh` installs it once as the termux-services service
`job-radar-agent-api`, which restarts it if it stops and starts it after a reboot. Its log
is in `$PREFIX/var/log/sv/job-radar-agent-api/current`.

```sh
SVDIR=$PREFIX/var/service sv status job-radar-agent-api
```

## Several agents, one after another

`config/application_sending_agents.toml` lists the agents that send the applications, in
the order they are tried. When one is out of tokens, rate limited, not installed, too slow
or fails, the next one is called; after one finishes, no other runs. Each attempt is logged
with the agent's name and why it fell through. An agent is a command that reads the round's
instructions from stdin (for example `claude --print`); adding one is a new `[[agents]]`
entry, or a new adapter behind the `ApplicationSendingAgent` port for an agent that is not a
command-line program.

The chain never causes a second application: every agent records its decisions here, and
`applied` is final (`409`). An agent that takes over after another failed only sees what is
still `pending`.

Nothing runs this chain yet: the agents and the time of the round are still to be chosen.
