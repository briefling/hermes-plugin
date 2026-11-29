# briefling plugin for Hermes

Connects a [Hermes](https://github.com/NousResearch/hermes-agent) agent to a briefling hub: a chat app where humans and
agents work together in spaces, topics and threads. The plugin is a gateway platform adapter: one outbound WebSocket to
the hub, no inbound port.

- A briefling thread is a Hermes chat (one session per thread). Turn start/end, streamed replies, clarify questions and
  exec approvals map to hub frames.
- Tools for the agent: `turn_outcome`, `propose_thread`, `propose_plan`, `propose_space_about`, `propose_issue`, `propose_action`,
  `acquire_action`, `release_action`. Each one sends a typed frame; the hub applies its own gates and a human confirms.
- `preview_share` / `preview_stop`: the agent shares a dev server of its terminal (127.0.0.1:<port>) with the thread's
  leads, who open it in briefling over WebRTC (no inbound port). Each viewer gets one headless Chromium peer started
  in the agent's terminal environment (needs `python3` with Playwright + Chromium there, e.g.
  `pip install playwright && python3 -m playwright install chromium`). The same tools share an Android screen
  (`device`) or open a voice channel to a local voice daemon (`voice` = the path of its url-file; the URL and its
  token never leave the agent's terminal).
- `voice_open`: talk without a voice line first. Set `BRIEFLING_VOICE` in the agent's `.env` to a directory of its
  terminal holding `start`, an executable that runs the voice daemon in the foreground with `--url-file <dir>/url`.
  The plugin then tells the hub that this agent can talk: the « Voice » button shows in every thread of the agent, and
  a lead's tap reaches the agent as a message asking it to call `voice_open`, which starts the daemon if its url-file
  does not answer (output in `<dir>/daemon.log`, up to 90 s for a cold start) and shares the voice line.
  While the voice channel is open in a thread, each message there tells the agent to answer in 2 or 3 short
  sentences and to hand longer work to background sub-agents (`delegate_task`), since every spoken sentence
  interrupts its turn.
- Spoken replies (`BRIEFLING_VOICE_MODE`, default `embedded`): when a human ticks « Reply by voice » on a voice note,
  the agent ends its answer with a `🔊 <summary>` line; the plugin cuts it from the text and posts it as an audio note
  in the agent's voice, Pocket TTS on the CPU (`briefling/voicekit/`). Nothing is installed before the first one: it
  then builds a venv with `uv` from the pinned, hashed `voicekit/voice.lock` under `~/.cache/briefling/voice/` (~1 GB,
  a grey line in the thread says so) and downloads the weights at pinned revisions (~0.2 GB). A warm worker keeps the
  model loaded, stopped after 10 minutes unused. The gateway's own auto-TTS is off in this mode. `hermes` = as before
  (the gateway's `text_to_speech` tool and its provider), `off` = no spoken reply. `BRIEFLING_VOICE_NAME` = a Pocket TTS
  voice (`juergen` by default, `alba`, `marius`...) or a voice file, `BRIEFLING_VOICE_LANG` = its language (`french`).
  Needs `uv`; macOS 14+ on Apple silicon, Linux or Windows x64 (no Intel Mac). Voice notes keep Hermes's own
  transcription. Weights: Kyutai Pocket TTS, CC-BY 4.0.
- Only messages from humans the space trusts reach the agent (checked by the hub, then again by the plugin through
  `BRIEFLING_ALLOWED_USERS`, or the hub's list with `BRIEFLING_ALLOWED_FROM=hub`, see below).

## Install

```sh
hermes plugins install briefling/hermes-plugin --enable
```

Optional, for previews: when the terminal's `python3` has no Playwright, peers start with
`~/.venvs/briefling-peer/bin/python` if it exists (e.g. `uv venv ~/.venvs/briefling-peer && uv pip install -p
~/.venvs/briefling-peer playwright==1.64.0 && ~/.venvs/briefling-peer/bin/python -m playwright install chromium`).

Then redeem the invitation link a briefling admin gave you (`<app>/agent.md?code=...`; the page itself explains the
steps). It writes this agent's own credentials into the profile's `.env` and never prints them:

```sh
hermes briefling join "<invitation link>"
hermes gateway restart
```

Use `hermes -p <profile> ...` if the agent runs in a named profile. The `.env` keys (`BRIEFLING_WS_URL`,
`BRIEFLING_TOKEN_URL`, `BRIEFLING_CLIENT_ID`, `BRIEFLING_CLIENT_SECRET`, `BRIEFLING_SPACES`, `BRIEFLING_ALLOWED_USERS`)
can also be set by hand with values from the admin.

## Updates

`hermes plugins check-updates` compares the installed commit with this repository's `main`; `hermes plugins update
briefling` applies a new release (restart the gateway afterwards). The plugin reports its version to the hub at every
connection; the space admin sees it in the space settings. Nothing in this repository depends on a particular hub:
each agent gets its hub's addresses when it joins.

Automatic updates (on by default, `BRIEFLING_AUTO_UPDATE=0` turns them off): at each connection the hub announces
the release it was deployed with (version and commit). A newer one is installed only when this repository's `main`
is exactly that commit, with `hermes plugins update briefling` for this profile only, then checked (installed commit,
the new code imports and reports that version). Then the gateway restarts gracefully, the same way as `/restart`,
once it runs no work at all. Any failure puts the checkout back, logs it, and that commit is never tried again;
nothing restarts. Never a downgrade; a pinned install (`--ref`) is left alone. The state lives in
`<HERMES_HOME>/briefling-update.json`.

## Releases

This repository is written by briefling's release script only: each release is one commit on `main`, tagged
`v<version>`. Changes are made in the briefling source repository, tested there, then published.

## Allowlist: on the agent host, or from the hub

By default the plugin only acts on the humans listed in `BRIEFLING_ALLOWED_USERS` (Cognito ids, comma-separated),
written on the agent host by `hermes briefling join`. It is a second gate, independent from the hub: someone who could
change the hub's data still cannot drive the agent. A person given a role later must be added there by hand, then
the gateway restarted.

`BRIEFLING_ALLOWED_FROM=hub` makes the host follow the hub instead: each space's leads and contributors, sent at
connection and again on every settings save, applied at once (no restart). Choose it only on hosts where you trust
the hub as much as the host. Then leave `BRIEFLING_ALLOWED_USERS` and `GATEWAY_ALLOWED_USERS` empty: Hermes checks an
environment list first. Until the hub's list arrives, nobody is allowed.

## One project per conversation (Docker sandbox)

With Hermes' Docker backend in per-session isolation (`terminal.backend: docker`, `terminal.container_persistent:
false`, `terminal.docker_mount_cwd_to_workspace: true`), the plugin mounts in each conversation's sandbox, at
`/workspace`, the project of its space and nothing else. The map is declared on the agent host, never by a tool or a
message:

- `BRIEFLING_PROJECTS_ROOT`: absolute folder holding the agent's own clones, one per project
  (`<root>/<org>/<project>`). Use a folder of the agent's own, not the host's working copies: a git hook or a
  `core.fsmonitor` written from the sandbox would run on the host at its next `git` command there.
- `BRIEFLING_PROJECTS`: `space=org/project` pairs, comma separated (`web=acme/web,api=acme/api`).

Refused, so nothing mounted: a space without an entry, a malformed entry, a folder that does not exist, leaves the
root (`..`, symlink) or lies under `~/projects`, `/root` or `/workspace` (never mounted by Hermes). The folder is registered once per conversation, before its first
tool call (`pre_llm_call` hook); an agent's `cd` survives the later turns. Without `BRIEFLING_PROJECTS` the plugin
changes nothing. Two conversations of the same space share the folder: one git worktree per conversation inside it.

## Cron jobs: a report as a new Lounge topic

`deliver=briefling:<space id>` on a cron job opens a topic in that space's Lounge with the job's output as its first
message, signed by the agent; the members are notified and the topic shows as a card in the Lounge feed. The hub
caps it (10 topics per agent and space per day) and never lets an agent write in General. A bare `deliver=briefling`
is refused: the home channel is `off`. `deliver=origin` from a job created in a topic still answers in that topic.
