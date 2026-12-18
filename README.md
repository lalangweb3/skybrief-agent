# SkyBrief — Live Weather Call Agent (Fetch.ai / ASI:One)

**One-line prompt:** `Weather in Jakarta — should I bring an umbrella?`

SkyBrief is a specialist agent you hire inside ASI:One for one job: a live,
decision-ready weather call for any city on Earth. It geocodes your city,
fetches current conditions + the next 12 hours from Open-Meteo (live, no
cached demo data), then returns:

- Current condition, temperature, feels-like, humidity, wind
- 12-hour rain-risk peak with a plain umbrella verdict
- The best dry window in the next 12 hours
- What to wear / carry

Replies land in ~3 seconds, well under the 15s SLA, with an immediate
ChatAcknowledgement so ASI:One never hangs.

## Try it
- ASI:One handle: (fill after Agentverse registration)
- Agentverse profile: (fill after registration)
- Example prompts: "weather in Tokyo", "Singapore rain?", "London tomorrow"

## Run locally
```bash
cd agent
python3 -m venv .venv && .venv/bin/pip install uagents python-dotenv
cp .env.example .env   # set a unique AGENT_SEED
.venv/bin/python agent.py --local-test "weather in Jakarta"
.venv/bin/python agent.py   # mailbox mode for Agentverse / ASI:One
```

## Stack
Python uAgents + Chat Protocol (ACP), Open-Meteo free API, stdlib-only
specialist logic (`agent/specialist.py`). No API keys required.

Built for Merry Shipmas — Fetch.ai "Get your agent hired" track.
