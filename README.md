<div align="center">

<img src="./icon.svg" width="128" height="128" alt="sample-quick-control"/>

# 🎛️ sample-quick-control

**Drive Amazon Quick on macOS programmatically — desktop app, web, *and* the official API**

[![CI](https://github.com/aws-samples/sample-quick-control/actions/workflows/ci.yml/badge.svg)](https://github.com/aws-samples/sample-quick-control/actions/workflows/ci.yml)
[![License: MIT-0](https://img.shields.io/badge/License-MIT--0-yellow.svg)](./LICENSE)
[![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org)
[![uv](https://img.shields.io/badge/pkg-uv-de5fe9.svg)](https://github.com/astral-sh/uv)
![platform](https://img.shields.io/badge/platform-macOS-lightgrey.svg)
[![tests](https://img.shields.io/badge/tests-360%20(351%2B9%20real--machine)-brightgreen.svg)](./tests)
[![mutations](https://img.shields.io/badge/mutations-68%20registered-orange.svg)](./tests/mutations.ini)
[![version](https://img.shields.io/badge/version-3.4.0-232F3E.svg)](./CHANGELOG.md)

**English** · [简体中文](./README.zh-CN.md)

**▶ [13-page deck](https://aws-samples.github.io/sample-quick-control/)** (Chinese, on GitHub Pages) — how it drives Quick, how a portal is moved, how it is proven to work, how to start

**▶ [Command handbook](https://aws-samples.github.io/sample-quick-control/commands/)** ([中文](https://aws-samples.github.io/sample-quick-control/commands/zh.html)) — search all 155 commands, see which are read-only and which need a confirmation, with the diagrams

If you can click it in the Amazon Quick UI, you can automate it: send messages, read replies, generate dashboards, build apps, build flows, run deep research, manage spaces — and move a whole local HTML portal into a Space and a published App, section by section, with every step judged by state Quick itself maintains.

</div>

> [!WARNING]
> **Sample code — not for production.**
> This repository is AWS sample code for demonstration and learning. It is provided **as is**, with no SLA and no backwards-compatibility promise.
> It drives **the real, already-signed-in application on your own machine** over the Chrome DevTools Protocol, which means:
> - Automated actions **really happen** (creating a space, deleting a space, publishing an app are all real). Run it against a throwaway or test account first.
> - Opening a CDP debug port means **any local process that can reach that port can control that browser instance**. This project binds to the loopback address `127.0.0.1` only — do not change it to `0.0.0.0` and do not expose it.
> - UI automation depends on UI structure by nature. When the Amazon Quick front end changes, selectors may break and need re-probing.
> - Before any production use, do your own security review, least-privilege scoping, and error-handling hardening.

> [!NOTE]
> **Language of the CLI output.** Command names, flags, exit codes, and the JSON contracts are English and stable. The human-readable messages the scripts print to stdout/stderr are currently **Simplified Chinese** (for example `✓ 已切换 feed 源`, `⚠️ 尚未登录`). If you script against these tools, branch on **exit codes and JSON fields**, not on message text.

---

## 🏗️ Architecture: three channels

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/architecture.en.dark.svg">
  <img src="./docs/architecture.en.svg" alt="Architecture: quick_ctl drives the desktop app over CDP, chrome_as drives the web over CDP, quick_api calls the official API through the aws CLI">
</picture>

An orchestrator (Claude Code, your own Python script, a CI job) has three channels. UI actions go over the Chrome DevTools Protocol (one port for the desktop app, one for the web); dashboards and datasets are edited through the official QuickSight API:

| Target | Process | Mechanism | Script |
|---|---|---|---|
| 🟢 **Desktop** | Amazon Quick Desktop (Electron) | CDP, debug port `:9333` | `quick_ctl.py` |
| 🟢 **Web** | Google Chrome → Amazon Quick on the web | CDP, dedicated persistent profile `~/.chrome-cdp-profile`, debug port `:9445` | `chrome_as.py` + `web_ensure.py` |
| 🟢 **Official API** | Your local `aws` CLI | Your own AWS profile; needs a Quick subscription and IAM permissions — run `quick_api.py doctor` first | `quick_api.py` |

**What each port is** (don't connect to the wrong one):

| Port | What it is | Used for |
|---|---|---|
| `:9333` | CDP of the Quick Electron app | Desktop channel (override with `QUICK_CDP_PORT`) |
| `:9445` | CDP of the dedicated persistent-profile Chrome | Web channel (override with `QUICK_WEB_CDP_PORT`) |
| anything else | **A local service that has nothing to do with DevTools** | **Do not connect** — a LISTENing port is *not* proof of a DevTools endpoint; see gotcha #2 below |

The full path from nothing to a drivable web channel — including the **human gate** (the first login) — is in the control-flow diagram:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/control-flow.en.dark.svg">
  <img src="./docs/control-flow.en.svg" alt="Web-channel bring-up flow">
</picture>

**Why the web channel uses its own persistent profile**: CDP requires `--remote-debugging-port`, and your everyday browser normally doesn't run with that port open — nor should you restart it just for automation. A dedicated `--user-data-dir` keeps the debug instance and your main browser out of each other's way, while persisting the login cookie in that directory — so **you log in by hand exactly once**, and every later `ensure` is idempotent.

---

## ✨ What it can do

- ✅ **Command coverage: desktop 87/87 · web 54/56** verified on a real machine (pass, or "entry point gone in the new UI, exits 4 by contract"); per-command date and Quick version in [docs/coverage.md](docs/coverage.md)
- 🖥️ **87 desktop commands**: chat / history / attachments / model and thinking effort / Feed / Routines / Customize / Mission control / settings and personalization / per-message actions — re-verified against the 2026-12 redesigned UI; old command names map automatically, every `set-*` command reads the value back after changing it, and a command whose entry point is gone exits **4** instead of guessing
- 🧭 **One set of commands for every area**: `area` / `area-menu` / `area-do` / `area-toggle` / `favorite` / `rename` work on 12 desktop areas and on the web, from one implementation. Rows match by full name only, and any menu item that changes or shares something needs `--yes` — including items Quick adds later
- 💬 **Chat and create on the web**: `chat-send` sends and waits for the reply; `create agent|skill|flow|routine|analysis|research "<one sentence>"` builds it
- 🧵 **Conversation details**: thread replies, edit-and-rerun, context usage and compaction, recap, sources, slash commands, pending approvals (listed, never clicked); `--json` on `ask` / `read` for programs
- 📊 **Dashboards and datasets**: read a dashboard's text, save it as PDF and list a dataset's columns on the web; `quick_api.py` pulls a dashboard definition as JSON, shows the diff, pushes it back and can roll back a version (in your own AWS account)
- 🚦 **State of every chat in one call**: `status-all` reports waiting for you / writing / queued / unread / idle as JSON, for dashboards and hardware controllers; `open-chat --next | --prev` and `focus` go with it
- 🔁 **Routines end to end**: `create-routine` makes a daily routine, `run-routine --wait` runs one now and reports the result; `feed-done --undo` reverts a done mark
- 🤝 **App sharing you can check first**: `share-app` without a name lists who has access, without `--yes` it only lists matches; `unshare-app` removes access
- 📄 **Chat export without a dialog**: `export` / `chat-export` write Markdown; the desktop app no longer opens a "Save file" window for someone to click
- 🔒 **Commands don't step on each other**: one command at a time per port, a screenshot and control list saved on failure, and a time limit on every command
- 🗺️ **UI inventory**: every desktop and web button, switch and menu item is registered as "has a command" or "not done, and why"; a control that Quick adds later is reported by name → [docs/ui-inventory.md](docs/ui-inventory.md)
- 🔑 **Connector sign-in in one command**: `connect "<name>"` opens the authorization page in the Chrome where you are already signed in and waits until Quick shows it connected (about 23 s each on two real connectors)
- 🗣️ **Natural-language triggers**: Research deep dives, one-sentence app generation, scheduled Flows, chat agents
- 🌐 **17 web areas**: Feed / Routines / Spaces / Dashboards / Research / Agents / Flows / Analyses / Topics / Stories / Scenarios … navigate, search, filter, sort, paginate, create, delete
- 🧱 **Content pipeline**: HTML portal → Space → App, verified end to end on the redesigned UI (create 49 s · append 30–45 s per section · a choice question from Quick is detected within 20 s and the run stops for a human); the draft is read first and nothing is sent if it would create a duplicate
- 🩺 **Read-only doctor**: `make doctor APP=<app_id>` checks CDP, sign-in, every area route, the published page and the editor in one session — run it first whenever Quick changes
- 📟 **Callable from higher-level scripts**: every script is a self-contained CLI; exit codes are the interface (0 ok · 1 failed · 2 bad args · 3 waiting for a human · 4 entry point gone · 5 not finished, try again later · 6 API unavailable)

---

## 🔑 Connector sign-in

When a connector (MCP) needs a sign-in, Quick hands the authorization page to the system default browser. With several Chrome instances running, macOS may deliver it to one that isn't signed in. `connect` captures the link and opens it in the profile you choose instead:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/connect-flow.en.dark.svg">
  <img src="./docs/connect-flow.en.svg" alt="Connector sign-in flow" width="420">
</picture>

```bash
cd scripts
Q="uv run --with playwright python quick_ctl.py"
$Q connectors                          # which connectors still need a sign-in
$Q connect "<full connector name>"     # exit 0 = connected · 2 = no such name · 3 = waiting for you (consent, security key)
uv run python auth_browser.py show     # which Chrome profile will be used
```

This grants a real authorization, so sign in only to connectors you need. No cookies or passwords are read, only `https` links are accepted, the one-time query string is never printed, and an unknown profile is an error rather than a silent switch to another account.

---

## ✅ Prerequisites

| Requirement | Notes |
|---|---|
| **macOS** | Depends on the fixed paths `/Applications/Amazon Quick.app` and `/Applications/Google Chrome.app`, and on launching local processes with a debug port |
| **Amazon Quick** | Desktop app installed under `/Applications/`; the web channel needs a Quick account you have access to |
| **`uv`** | Python package manager ([install](https://github.com/astral-sh/uv)). This project always uses `uv run` — never bare `pip` / `python` |
| **playwright** | `uv run --with playwright python -m playwright install chromium`. Both channels attach to an **already-running local instance** (Electron / real Chrome), so the downloaded Chromium isn't used — but the package has to be there |
| **Python ≥ 3.10** | The `requires-python` floor in `pyproject.toml`; CI runs on both 3.10 and 3.13 |
| **An account you can sign in to** | The first time you run `web_ensure.py login`, **sign in by hand** in the Chrome window that opens. This project does not sign in for you and never touches or stores credentials |

### Environment variables (all optional, all defaulted)

| Variable | Default | Purpose |
|---|---|---|
| `QUICK_CDP_PORT` | `9333` | CDP port of the Quick desktop app |
| `QUICK_WEB_CDP_PORT` | `9445` | CDP port of the web-channel Chrome |
| `QUICK_WEB_PROFILE` | `~/.chrome-cdp-profile` | Dedicated persistent profile directory for the web channel (this is where the session lives) |
| `QUICK_WEB_REGION` | `us-east-1` | Region your Quick web instance is in |
| `QUICK_WEB_ACCOUNT` | `your-quick-account` (placeholder) | **Your Quick account name.** No real account is baked into the code — you must set this before using the web channel |
| `QUICK_WEB_BASE` | composed from the two above | Override the whole start-URL prefix (setting this ignores region/account) |
| `QUICK_AUTH_USER_DATA_DIR` | your everyday Chrome | Chrome data directory that opens connector sign-in pages |
| `QUICK_AUTH_PROFILE` | last used profile | Profile directory name inside it (`Default`, `Profile 1`, …) |
| `QUICK_UNAUTH_MARKERS` | `signin,login,authorize,oauth,sso` | Comma-separated URL markers that mean "signed out"; matching any one of them counts as signed out. Identity-provider domains differ per organization, so override as needed |

```bash
# Typical setup: point at your own account and region
export QUICK_WEB_REGION=us-east-1
export QUICK_WEB_ACCOUNT=my-quick-account

# Or override the start URL wholesale (trailing slash optional — the code normalizes it)
export QUICK_WEB_BASE=https://us-east-1.quicksight.aws.amazon.com/sn/account/my-quick-account/start

# If your sign-in redirect domain isn't covered by the defaults, add your own keyword
export QUICK_UNAUTH_MARKERS=signin,login,authorize,oauth,sso,my-idp
```

> An empty or whitespace-only `QUICK_UNAUTH_MARKERS` **falls back to the default** rather than silently disabling the signed-in check.

---

## 🚀 Quick start

```bash
git clone https://github.com/aws-samples/sample-quick-control.git
cd sample-quick-control/scripts

# ── Desktop: make sure it runs with the debug port → ask a question → screenshot ──
uv run --with playwright python quick_ctl.py ensure
uv run --with playwright python quick_ctl.py ask "Analyze the anomalies in this revenue data"
uv run --with playwright python quick_ctl.py screenshot /tmp/q.png

# ── Web: one command brings up the persistent-profile instance ──
export QUICK_WEB_ACCOUNT=my-quick-account       # set this to your own account first
uv run python web_ensure.py ensure              # idempotent: returns immediately if already running
uv run python web_ensure.py login               # first time: sign in by hand in the window that opens
uv run python web_ensure.py doctor              # two checks: CDP port / signed-in state
uv run python web_ensure.py status              # JSON: cdp_ok / signed_in / url / tabs / port / profile

# ── Drive the web channel (the session persists; restarting the instance needs no re-login) ──
uv run --with playwright python chrome_as.py goto spaces
uv run --with playwright python chrome_as.py list
uv run --with playwright python chrome_as.py search "quarterly revenue"
uv run --with playwright python chrome_as.py screenshot /tmp/web.png
```

`web_ensure.py` has five commands: `ensure` (idempotently get the channel ready) / `status` (JSON state) / `login` (wait for you to sign in) / `doctor` (health check plus fix suggestions) / `restart` (restart the instance after changing the port or clearing state).

> **Writes have guardrails**: destructive commands require explicit confirmation. For example `chrome_as.py delete-space` without `--confirm` refuses to run and exits with code 2.

---

## 🧱 Content pipeline: HTML portal → Space → App

Moves a large local HTML portal into Quick: the **Space** holds the source material, the **App** is the reading layer. The authoritative step-by-step procedure is the "内容流水线" section of `SKILL.md`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/pipeline-flow.en.dark.svg">
  <img src="./docs/pipeline-flow.en.svg" alt="Content pipeline flow">
</picture>

```bash
cd scripts
C="uv run --with playwright python chrome_as.py"
$C create-app "Build an app from the files in <Space>"     # prints app_id=<uuid>; exit 3 if Quick asks a question
uv run --with playwright python app_fill.py <app_id> <sections_dir> seed    # one section per message
uv run --with playwright python app_diff.py <app_id> <sections_dir> --draft  # check the draft before publishing
$C publish-app --app <app_id>                                # actions menu → Publish → confirm
uv run --with playwright python app_fill.py <app_id> <sections_dir> topup   # resend only empty sections
cd .. && make doctor APP=<app_id>                            # read-only health check
```

**Five hard rules (each one cost a real-machine failure):**

1. **One section per message, ≤24K characters.** Batching gets summarized into empty shells (27 % fidelity); a single 32K message never lands even after 900 s.
2. **Completion = the version number in the session panel went up** — read from one button's exact text (`版本 N`, optionally `(已发布)`), never from the page body, which also contains the content you just sent (e.g. a date like `2026-08-18`). No base version ⇒ refuse to send.
3. **Timeout ≠ failure, and version +1 ≠ correct.** Publish first, then read the published `/view/` page to decide what to resend.
4. **Read the draft before sending.** Quick renames section ids, so "replace section X" can append a second copy at the end of the page. The feeding scripts read the editor draft first, map local sections to their real ids, and send nothing if the result would contain a duplicate.
5. **If Quick asks a choice question, stop.** Only a *new, unanswered* question counts (old ones stay in the transcript); the pipeline exits 3 and a human answers — it never picks for you.

**`app_diff.py` checks the result item by item** (headings, paragraphs, table cells, text inside figures). Measured on 2026-12-25 on three published portals, counting only sections untouched since publishing: 73 of 80 sections match word for word; of 12,371 items, 12,120 match (98.0 %), 241 are missing, 10 changed, 20 duplicated. Nearly everything missing is a whole block: three figures and about two thirds of one section.

Early runs compared character counts only: batch 27 % → one section per message 79.1 % → plus the version judge, placement rules and splitting 97.5 %. That ratio cannot say which sentence is missing, and a loss and a duplicate cancel out, so it is retired.

> ⚠️ Every write here (create / append / publish / share) changes a real asset. Try it on a throwaway App first, and never point a write command at an App you don't own. App write commands require an explicit `--app <uuid>` — there is no "first tab" fallback.

---

## 📦 Optional: install as a Claude Code Skill

This project has a **dual identity**: it is a standalone set of CLI tools, and it is also a Claude Code Skill (declared through the frontmatter in `SKILL.md`). Installing it means **symlinking the repository into `~/.claude/skills/`**:

```bash
# 1. Clone wherever you keep code (any path works)
git clone https://github.com/aws-samples/sample-quick-control.git ~/Code/sample-quick-control

# 2. Symlink it into the skills directory
#    ⚠️ The directory name must match the `name` in SKILL.md's frontmatter (currently amazon-quick-control)
ln -s ~/Code/sample-quick-control ~/.claude/skills/amazon-quick-control

# 3. Verify
ls -la ~/.claude/skills/amazon-quick-control
```

- **Why a symlink instead of a copy**: edit the code in the repo and the skill picks it up **immediately** — no reinstall, no two copies to keep in sync.
- **When changes take effect**: the body of `SKILL.md` is read on every invocation, so edits apply instantly. But the **`name` / `description` in the frontmatter are loaded at startup** — change a trigger phrase and you need to restart Claude Code.
- **Just want the plain CLI?** Skip step 2. The `scripts/*.py` files are self-contained; run them with `uv run` directly.
- Note that `SKILL.md` itself is written in Chinese, since its trigger phrases are Chinese.

---

## 📂 The scripts

| Script | What it does |
|---|---|
| `quick_ctl.py` | Desktop CDP control, **87 commands**, port `:9333`. `settings-show` / `feed-sources` are read-only; `set-theme` / `set-send-key` / `set-browser` / `set-response-pref` / `set-model` / `set-effort` skip the click when the value is already right and read it back otherwise. Clicks go through `_click()`: a stuck dialog overlay is detected and bypassed with a DOM click (logged to stderr); a command whose entry point is gone exits **4** |
| `chrome_as.py` | Web CDP control, **56 commands** (navigate / perceive / click / fill / read lists / screenshot / spaces / apps), port `:9445`. App write commands take `--app <uuid>` (validated with `fullmatch`) |
| `area_engine.py` / `chat_dom.py` / `cli_guard.py` | Shared by both UI channels: engine for any list area / reading and exporting chats / per-port lock, time limit, failure snapshot |
| `quick_watch.py` | State of every chat (`status-all`), next / previous chat, routines, marking feed cards done and undoing it |
| `quick_more.py` / `quick_chat.py` / `web_chat.py` / `web_bi.py` | Extra desktop actions (settings, to-dos, new space, reply drafts that are never sent) / conversation details / web chat and one-sentence creation / dashboards and datasets (read-only) |
| `quick_api.py` | Official API: pull, diff, push, publish and roll back, refresh, snapshot, delete. Rehearses unless you pass `--yes`, backs up before writing, refuses if someone else changed the asset since your pull |
| `../tools/ui_inventory.py` | UI inventory: `scan` walks the live desktop app and names unregistered controls; `--check` runs offline |
| `auth_browser.py` | Open an `https` authorization link in a chosen Chrome profile (`show` / `open`); used by `connect` |
| `web_urls.py` | **Single source** of the web URL convention (`QUICK_WEB_REGION` / `QUICK_WEB_ACCOUNT` / `QUICK_WEB_BASE`) |
| `web_ensure.py` | Bring-up and self-healing for the web channel: `ensure` / `status` / `login` / `doctor` / `restart` |
| `pipeline_doctor.py` | Read-only health check of the web channel and the content pipeline; one session, JSON + exit code |
| `app_editor.py` | **Shared primitives** — the only implementation of every judge: version number, session-panel opening, choice-question detection, editor-tab claiming, `elementFromPoint` clickability, exact-match confirmations, reading the published page |
| `app_fill.py` | `seed` (append section by section) / `topup` (resend empty ones, report duplicates) / `replace` (sync a changed portal) |
| `app_feed_parts.py` | `split` (cut oversize sections on `<h3>`, pure function) / `check` (validate `_ORDER.json`) / `feed` (text in parts + one message per figure) |
| `app_preflight.py` | Reads the editor draft before feeding, maps local sections to real ids, refuses to create duplicates |
| `app_diff.py` | Compare a published app (or its draft, `--draft`) with the local source item by item: lists missing / changed / duplicated / extra; read-only, exits 1 on differences, 3 if unreadable |
| `app_feed_svgs.py` | Feed SVG figures one by one; placement rule "append, never replace; skip if already there" |
| `space_upload.py`, `space_delete_files.py` | Upload Space files one by one with a 300 s list poll (≈1 MB files take >120 s to appear) / delete by file name |
| `verify_app_visual.py` | Dense per-screen screenshots + a panel-colour pixel judge |
| `map_screen.py`, `crawl_all.py`, `probe_settings.py`, `verify_all.py` | Desktop UI harvesting to `/tmp/quickmap/*.json`, settings probing, and a single-session PASS/FAIL sweep |

---

## 🧪 Tests

```bash
make check                 # lint + offline tests + README numbers (run before every push)
make browser               # page JavaScript against fixed HTML in a real Chromium
make mutate                # mutation testing: every registered mutation must turn its test red
make doctor APP=<app_id>   # read-only real-machine check of the web channel + content pipeline
```

A bare `pytest` never touches a real machine; add `-m realmachine` for that layer, and don't run other commands at the same time.

Four layers, **360 tests** in total (351 offline + 9 real-machine). Real-machine tests skip themselves when their channel isn't ready.

- **Unit** (`test_unit.py`, `test_web_ensure.py`): 17-area aliases, view/filter/page maps, `web_urls` single source, desktop old→new navigation names and "no entry point ⇒ don't guess", `--app` UUID validation, loopback-only CDP, the `status` JSON contract, sign-out markers and their override
- **Areas and inventory** (`test_areas.py`): mutating menu items need `--yes`, whole-name rows, "still loading" is an error rather than an empty list, no item names in the inventory
- **Shared layer and API** (`test_core.py`, `test_quick_api.py`): port lock, time limit, only this turn's reply, failed-to-load is not empty, API writes rehearse by default and refuse on conflict
- **Page JavaScript** (`tests_browser/`, run separately with `make browser`, not counted above): reading messages, excluding the thread panel, exporting without a download
- **Sign-in and attach** (`test_connect.py`): the Chrome profile never switches silently, only `https` links, whole-name matching for connectors and chats, attaching never overrides the color scheme
- **E2E** (`test_e2e.py`): desktop `status` / port / `read`, web `status` / signed-in / `goto`+`list` / screenshot / soft failure / `delete-space` without `--confirm` exits 2 — **read-only, creates nothing**
- **Pipeline judges** (`test_pipeline.py`): version number from one button only (with the `(已发布)` suffix), exact confirmation labels, empty-shell and duplicate detection, Space upload name matching, `<h3>` splitting that never cuts a table, only *new unanswered* choice questions count, editor-tab claiming, small published Apps are still readable
- **Draft check and chat state** (`test_app_preflight.py`, `test_watch.py`): nothing is sent if it would duplicate a section, chats with the same title need an id, a blank page is never read as content
- **Regression** (`test_regression.py`, `test_mutate_runner.py`): every script parsed at the `requires-python` floor, a per-command contract for all 56 web commands (AST-checked), `--confirm` really gates, a hard byte budget on `SKILL.md`, the CI denylists applied to the working tree — plus tests for the mutation runner itself

**Mutation testing**: `tests/mutations.ini` registers 68 mutations, each one the code reverting to a bug that was actually seen on a real machine. `tools/mutate.py` (bundled, ~150 lines) applies each one, runs only its `expect` test, and requires it to fail. It refuses to run when an `expect` doesn't collect or the baseline is already red, treats a timeout as "not proven" rather than red, and restores the source byte for byte — four ways a mutation run can go falsely green, each covered by a test.

> Real-machine tests decide their skips by probing the channels in `tests/conftest.py`. **The key point**: the probe must **verify that the discovery layer really responds** (`/json/version`) rather than merely checking that a port is LISTENing. The signed-in test comes from **the same source** as `web_ensure.unauth_markers()` instead of keeping a second copy.

### CI (GitHub Actions, `.github/workflows/ci.yml`)

The runner has neither the Quick desktop app nor a CDP Chrome, so pytest **runs in two steps**, each asserting something different:

| Step | Command gist | Expectation |
|---|---|---|
| No-real-machine layer | `-m "not realmachine"` | **351 passed / 0 skipped** — any skip here means a guardrail was silenced |
| Real-machine layer | `-m realmachine` | **9 skipped / exit 0** — this step *is* the regression test for the conftest skip logic |
| Mutation testing | `tools/mutate.py tests/mutations.ini` (2 shards) | **every mutation red** — a surviving mutation means a judge went dead |

- The workflow hardcodes `QUICK_CDP_PORT=59333` / `QUICK_WEB_CDP_PORT=59445` (ports nothing listens on), so a stray service occupying 9333/9445 on the runner can't "wake up" the real-machine tests and fail them.
- There are two lint jobs: `ruff check .` (pinned to `ruff>=0.12,<0.18`, the same range as `pyproject.toml`, to avoid rule drift) and the `ruff --isolated --target-version py310 --select E9` syntax gate (`--isolated` bypasses the pyproject ignores, so tuning that ignore list can't get around it).
- The pytest matrix covers **3.10 and 3.13**: 3.10 is the floor declared by `requires-python`, and incompatibilities like a backslash inside an f-string **only surface on 3.10**.
- ⚠️ The pytest step must include `--with 'ruff>=0.12,<0.18'` — `test_min_python_syntax_gate` uses `shutil.which("ruff")` in its skipif, so without ruff on `PATH` it **skips silently** and CI goes falsely green.
- There is also a hygiene job: a scan for credential-shaped strings, plus a consistency check between the version in `pyproject.toml` and the top version in `CHANGELOG.md`.

---

## ⚠️ Gotchas (learned the hard way)

<details>
<summary><b>Expand 18 field notes</b></summary>

1. **Debug ports only open at launch**: a running Chrome / Electron cannot have a debug port attached hot — it must be restarted with `--remote-debugging-port`. `quick_ctl.py ensure` handles that for the desktop; the web side launches with a persistent profile plus `--remote-debugging-port=9445`.
2. **A LISTENing port is not a DevTools endpoint**: some local service listening on a port does not make it DevTools. We once read "the process wasn't launched with debug flags + an unrelated service holds the port" as "corporate policy blocks DevTools", and on the strength of that misreading locked the entire web channel into a convoluted workaround for nearly a release cycle. **Correct order of investigation: confirm the target process's launch flags first, and only then talk about external blocking.** Use `GET /json/version` returning browser info as the test — not `lsof`.
3. **Single-session discipline**: on a real machine there is one browser instance and one session. **Do not drive it concurrently** — prefer reads, one action at a time. If you want parallelism, parallelize "analyzing data you already dumped".
4. **The i18n trap in delete confirmations**: the delete-space dialog asks you to type `Delete`, but what it actually validates is the localized word (in a Chinese UI, 「删除」). Confirmation words for deletions must match the UI language — don't copy the English prompt verbatim.
5. **Artifact generation has long silent stretches**: while Quick builds a dashboard and runs code, the UI emits no text, so a "text has stabilized" heuristic declares completion too early. Use `wait-done` (watch for the Stop button to disappear) plus a fixed buffer. **Reliable >> fast.**
6. **SPA timing**: text appearing ≠ the element being interactive (table rows and buttons mount later). Every click and row lookup uses self-retrying polling, not a fixed `sleep`.
7. **Screen-recording permission**: without the "Screen Recording" permission, a terminal's `screencapture` fails with `could not create image from display`. CDP is more direct: `page.screenshot()` **doesn't need Screen Recording permission at all**.
8. **Three traps with playwright over CDP**: don't call `b.new_page()` (it raises `Browser context management is not supported`); reuse the page inside `b.contexts[0]` whose URL matches the target site; open new tabs through the CDP HTTP endpoint `PUT /json/new?<url>`.
9. **Never raise the browser to the foreground mid-run**: `page.bring_to_front()` makes Chrome the OS foreground window, so whatever you type or dictate next lands in Quick's composer. It happened twice on a real machine; a draft guard caught both (the pipeline refuses to clear a composer holding text it didn't write). Only `read_view` still brings the page forward, because a background tab doesn't render.
10. **A choice question is not a reply**: a new editing session often opens with a multiple-choice question (`fieldset` + `role=radiogroup`). Treat only questions that appeared *after* your send and are still unanswered as pending — otherwise one old question blocks every later message.
11. **Read the base version before sending**: if the base can't be read (panel closed, or the `(已发布)` suffix wasn't recognized), every later section is reported as "not landed" even though it landed. The pipeline now opens the panel first and refuses to send without a base.
12. **`page.url` lags behind in-app navigation**: after a client-side route change it can stay on the old value (3 of 14 runs), so "clicked but didn't arrive" was a false alarm. Ask the page instead: `page.evaluate("location.href")`.
13. **Accessible names carry badges**: with unread items the sidebar button is named `Feed 1 1 unread`, so an exact match on `Feed` waits out the full 30 s timeout. Match the label plus an optional badge, and scope the lookup to the sidebar `<nav>` — feed cards have their own `Chat` buttons.
14. **Playwright changes the color scheme when it attaches**: `connect_over_cdp` forces `prefers-color-scheme: light` and restores it on disconnect, so a dark Quick flashed white on every command (6 flips in 3 attaches). The desktop channel passes `no_defaults=True`: 0 flips.
15. **Desktop requests may bypass the network layer**: since 1.2.5120 they go through Electron IPC, so `page.route` and response events never fire. To capture a result, wrap `Response.prototype.json` in the page; both transports pass through it.
16. **Desktop downloads are handled by the main process**, which opens a "Save file" window that automation can't close and that page code can't block later. The export captures the content inside `URL.createObjectURL` and throws `AbortError`, so no download starts. Quick then shows a false "could not be downloaded" message; the export closes it.
17. **Never `reload()` the desktop page**: it fails with `ERR_FILE_NOT_FOUND` and stops rendering. Only a restart of Quick helps, and that may sign you out.
18. **The sidebar renders only the visible rows**: 56 chats read as 19. Scroll from top to bottom and collect them all, or "this title is unique" means nothing.

**Historical constraints from the early AppleScript implementation — gone since the move to CDP** (kept for the record):

- **Never hand-assemble JS inside a shell heredoc**: shell / AppleScript / JS made **three layers of escaping hell**. Arrow functions `=>`, spread `...`, `<`, `\s`, or a curly quote misplaced in any one layer produced a `syntax error`; back then all JS was forced down to ES5.
  → Over CDP, `page.evaluate` takes a function object directly. There is no escaping layer, modern JS works as measured, and the ES5 constraint is void.
- **Rich front-end components resisted automation → the clipboard hack**: the confirmation box is a controlled input component, and pure JS injection (`nativeSetter` / `_valueTracker` / synthetic event chains) was **entirely ineffective**. The only working answer back then was `pbcopy` + bringing the tab to the foreground + `Cmd+A`/`Cmd+V`.
  → Over CDP, playwright's native `locator.fill()` **writes straight in**, as measured. The clipboard hack and the must-be-foregrounded requirement both retired together.

</details>

---

## 🧹 Cleanup

This project creates no cloud resources; cleanup is entirely local:

```bash
# 1. Kill the debug Chrome instance (only the one on this dedicated profile — your main browser is untouched)
pkill -f "user-data-dir=$HOME/.chrome-cdp-profile"

# 2. Delete the persistent profile directory (it holds the login cookie — you'll sign in again next time)
rm -rf ~/.chrome-cdp-profile

# 3. Dumps produced by the harvesting scripts
rm -rf /tmp/quickmap

# 4. If you installed it as a Claude Code Skill, remove the symlink (this does not delete your clone)
rm ~/.claude/skills/amazon-quick-control

# 5. Delete the clone itself
rm -rf ~/Code/sample-quick-control
```

> The Quick desktop app is your own application — quit it however you normally would. This project changes none of its persisted settings, except when you explicitly call a `set-*` command.

---

## 🔐 Security

- **Never touches credentials**: this project does not read, store, or transmit any username / password / token / cookie. Signing in to Quick is done entirely by you, by hand, in the browser window that opens; `connect` only hands an authorization link to your own Chrome; the session is persisted by that profile directory itself.
- **Loopback only**: every CDP connection goes to `127.0.0.1`, guarded by a unit test (`test_cdp_endpoint_uses_loopback`). **Do not** bind the debug port to `0.0.0.0` or forward it to the internet — that hands over control of the browser.
- **The persistent profile directory holds a live session**: `~/.chrome-cdp-profile` contains session cookies. Treat it as sensitive data (don't back it up to a public repo, don't hand it to anyone else), and delete it via the Cleanup section when you're done.
- **Destructive operations require explicit confirmation**: delete commands must carry `--confirm` or they refuse to run.
- **Don't put secrets in `QUICK_WEB_*`**: these variables are only a region / account name / URL prefix, and they show up in process listings and logs.
- Report security issues as described in [SECURITY.md](./SECURITY.md) (please do **not** open a public issue).

---

## 🤝 Contributing

Contributions are welcome — please read [CONTRIBUTING.md](./CONTRIBUTING.md) first. Participation in this project is governed by [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md).

---

## 📜 License

This project is licensed under **MIT-0** — see [LICENSE](./LICENSE). Release history is in the [CHANGELOG](./CHANGELOG.md).
</content>
