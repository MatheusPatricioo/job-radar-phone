# Job Radar Phone

Turning an old Android phone into a low-power Linux server that collects and filters job
postings around the clock, and managing it from a chat bot.

> **Status:** planning. A first prototype was built to validate the idea, and it worked.
> This repository is the next step: a more complete, documented and maintainable version
> of the project.

## Why

- **Reuse hardware:** an old phone already has a CPU, storage, Wi-Fi and a built-in
  battery that works as a UPS. It draws a few watts, far less than a PC left on all day.
- **Stop searching by hand:** job boards are checked on a schedule and only the postings
  that match a profile reach the user.
- **Learn by running it:** Linux administration, scheduling, scraping, filtering and bots
  on a real, always-on device.

## Goals

1. Run a stable Linux environment on Android with [Termux](https://termux.dev/), able to
   survive reboots and long uptimes.
2. Collect job postings from selected sources on a schedule.
3. Filter them by rules (role, stack, seniority, location or remote, keywords to exclude)
   and drop duplicates.
4. Deliver the matches through a chat bot.
5. Administer the server from the same bot: status, logs, restart, pause and resume.

## Planned architecture

```text
┌──────────────────────── Android phone (Termux) ────────────────────────┐
│                                                                        │
│   Scheduler ──► Collectors ──► Filter ──► Storage (SQLite)             │
│   (cron)        (one per        (rules,     (postings seen,            │
│                  source)         dedup)      matches, settings)        │
│                                                  │                     │
│                                                  ▼                     │
│                                   Chat bot  ◄──► Admin commands        │
│                                   (matches,      (status, logs,        │
│                                    alerts)        restart, pause)      │
└────────────────────────────────────────────────────────────────────────┘
```

- **Server:** Termux with a wake lock and boot startup, so services keep running with the
  screen off and come back after a reboot.
- **Collectors:** one small module per source, respecting each site's terms of use and
  rate limits, preferring official APIs and RSS feeds where they exist.
- **Filter:** rules kept in a configuration file, plus deduplication across sources.
- **Storage:** SQLite, so the history survives restarts and nothing is sent twice.
- **Bot:** a single chat bot that both delivers matching postings and accepts admin
  commands, answering only its owner's account.

## Roadmap

- [ ] Server setup on the phone: Termux, SSH access, wake lock, start on boot
- [ ] First collector and the storage schema
- [ ] Filtering rules and deduplication
- [ ] Bot: delivery of matching postings
- [ ] Bot: admin commands (status, logs, restart, pause and resume)
- [ ] Health checks: battery, temperature, storage and uptime alerts
- [ ] More sources and a setup guide

## Agent API

An AI agent chosen by the owner reads the collected postings and records what it did
with each one through a small HTTP API on the phone, reachable only over SSH. The bot
itself never applies to jobs. See [docs/agent-api.md](docs/agent-api.md).

## Security

- Secrets (bot token, API keys) live only in a local `.env` file on the phone, never in
  the repository.
- The bot ignores every account except its owner's.
- Remote access is by SSH key only.

## License

To be defined.
