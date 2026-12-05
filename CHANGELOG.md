# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed
- **llama.cpp only – Ollama is no longer used.** Every model runs as a `llama-server` that Orbwise starts and
  stops; the installer downloads a prebuilt llama.cpp and the chosen model as GGUF from Hugging Face instead of
  installing Ollama. The presets, `orbwise model add` and the model page take Hugging Face repos, links or `.gguf`
  files.
- **Embeddings for the memory search** run in their own small `llama-server` on the CPU (starts with the first
  search), so they never compete with the language model or image mode for video memory. New:
  `orbwise model embed` downloads the embedding model.
  The server is warmed in the background at start, a missing model file is not searched for on every question,
  and a server that fails to start is not retried for five minutes (questions do not wait for it).
  `llm.embed_gpu: true` puts the embeddings into VRAM instead.

### Migration from an Ollama setup
- Existing configs keep loading. Profiles that used Ollama (`llm.model`, `backend: ollama`, models pulled through
  the UI) are no longer offered; the model page and `orbwise doctor` name them. Add the model again under
  **Models → Add** or with `orbwise model add <user/repo>`.
- The `bge-m3` file Ollama already downloaded is read directly – same vectors, no re-indexing, Ollama does not need
  to run. After that Ollama can be uninstalled.
- Removed options: `llm.base_url`, `llm.model`, `llm.keep_alive`, and per profile `embed_on_cpu`, `unload_ollama`
  (ignored when still present).

### Added
- The line under the chat input shows the whole chat's tokens as
  `Tokens 787,513 (8,526 new input, 753,468 cached, 25,519 output)`.
- **Qwen 4 35B-A3B** as a preset (recommended from 24 GB VRAM). Its n-gram table (`per_layer_token_embd`, ~13 GB)
  stays on disk/RAM: context size, `--n-cpu-moe` and the VRAM estimate no longer count it.
  **Models → Performance → N-gram table** loads it fully into RAM (`--load-mode none`, older builds `--no-mmap`)
  for more speed when enough RAM is free.
- **Speculative decoding "MTP + n-gram"** (`--spec-type draft-mtp,ngram-mod`) when the llama.cpp build can combine
  them; MTP now proposes two tokens per step (`--spec-draft-n-max 2`).
- **Private chat** (ghost button next to *New chat*, Tools mode): kept in RAM only – no chat file, no journal, no
  search index, no new facts – and gone as soon as you leave it, together with its attachments. The memory can
  still be read there. See `docs/memory.md`.
- **Trust you can check:**
  - a **threat model** in `docs/security.md`: what Orbwise withstands, how, and which test proves it – plus an honest
    list of what it does not protect against (also in the README);
  - **`tests/test_attacks.py`**: every protection as a readable scenario – hidden instructions in a web page, reading
    keys, smuggling data out, root in every spelling, destroying the system, a symlink out of the sandbox, an MCP
    server that calls itself harmless;
  - the **permission matrix** in README and docs is computed from the rules the agent applies
    (`python -m orbwise.security_matrix`); a test fails when the table is out of date;
  - **`orbwise doctor --security`** shows which safeguards are in effect on your machine: running as root, listening
    beyond localhost, the cage, sudo with or without a password, the `docker` group, MCP servers allowed wholesale.
- **Agent benchmark (`orbwise bench`):** lets the coding agent solve ten small fixed tasks with the active model –
  fixing a bug, adding a function, renaming across files, a precise edit in a large file, writing tests, reading and
  answering – each in a throw-away project with an objective check. The report shows what was solved, steps, time,
  failed edits, thinking cut short and skipped repeats, and is saved as JSON to compare models, context windows and
  settings. Confirmations are decided by a fixed rule (what the cage of *Read + edit files* would allow). The
  projects bring their own test runner, so neither the agent nor the check needs pytest.
- **MCP servers:** Orbwise can use the tools of any Model Context Protocol server – a program it starts (`command`,
  stdio) or one reached over HTTP (`url`). Configure them under `mcp.servers`; the tools appear as
  `mcp_<server>_<tool>` in the Tools and the Coding mode, and `orbwise doctor` shows what connected. They ask before
  every call unless listed under `allow`, their results count as outside content like a web page, and the data-leak
  guard checks what is sent to them. Tools only (no resources, prompts, sampling); no extra package needed.
- **Models that write tool calls as text now work:** when a model's chat template and the server don't match, the
  call arrives as plain text – Orbwise took it for the answer and showed raw JSON. The common spellings are now
  recognised and run as calls: `<tool_call>{…}</tool_call>` (Hermes/Qwen), `<function=name>…</function>` with JSON or
  `<parameter=…>` (Qwen-Coder, Llama), `[TOOL_CALLS] …` (Mistral) and bare `{"name": …, "arguments": …}`. Such text
  is held back while streaming, so it never shows up in the chat. Only names of existing tools count – a JSON example
  in an answer stays text. Sub-agents do the same.
- **Thinking that goes in circles is stopped:** when the end of a reasoning chain repeats for the third time, Orbwise
  cuts it and lets the model act with what it had worked out before the loop – in every window size (the activity
  shows "thoughts repeating"). Long reasoning that keeps moving is not touched.
- **Coding mode – `grep` with context lines:** `context: N` shows up to ten lines before and after every match
  (`12: ` for the match, `13- ` for the lines around it, `…` between separate places) – often saves the `read` that
  used to follow a search. `limit` still counts matches, not context lines.
- **Coding mode – syntax check for TypeScript:** `edit`/`write` now also parse `.ts`, `.tsx`, `.mts` and `.cts`
  right away and report the first syntax error with its line. Uses the TypeScript installed on the machine (`tsc`
  in `PATH`, also reads JSX), otherwise Node's built-in type stripping (Node 22.13+, no `.tsx`). Parse only – no type
  check, and never a TypeScript from the project's own `node_modules`, which the agent could have written.

### Fixed
- **Auto mode – reading credentials asks:** in *Auto* a shell command such as `cat ~/.ssh/id_rsa`, `env` or
  `echo $API_TOKEN` ran without a question, although the read tools refuse the same files in every level. It now
  asks there too, with the same rules as in the other levels (also inside `bash -c '…'` and `$(…)`).
- **English interface – German leftovers:** a new chat was called "Neuer Chat", and the reason on the confirmation
  card of a file change read "ändert …". Both now follow the language.
- **Header buttons overlapped the activity panel:** the labels of the buttons at the top right depended on the window
  width; with the activity panel open or the coding buttons present they ran into each other. They now depend on the
  room actually available, and in a narrow header Sandbox and Check shrink to their icons.
- **Coding mode – running the same test after every fix no longer counts as a loop:** the loop detection counted
  identical calls over the whole answer, so the third `pytest -q` was skipped with "the result is above" although the
  code had changed in between, and the fourth ended the answer (or the `/goal`). A successful `edit`/`write` now
  resets the count; the same call repeated without any change is still stopped.
- **Coding mode – `write` no longer replaces a file it never read:** like `edit`, it refuses an existing, non-empty
  file that was not read in this chat. New and empty files, files the agent wrote itself and `append` work as before.
- **Coding mode – checks use the project's virtual environment:** with `.venv` or `venv` in the project, pytest and
  ruff are taken from there instead of the system Python, where they are often missing – the check was then skipped
  without a word. When every check had to be skipped, the answer now ends with **○ Not checked – not installed here:
  …** instead of nothing.
- **Coding mode – checks also run when an answer is stopped:** an answer that ended at the step limit, in the loop
  detection or with a `/goal` the model gave up on skipped the checks, so changed files went unverified without a
  word. They now run once and the answer ends with the usual **✓ Checked** / **⚠ Checks still failing** line (reported
  only – the answer is over, nothing is sent back to the model).
- **Coding mode – sub-agents no longer lose their work:** several large results in one step (four files read at once)
  could overflow the context window, and the sub-agent then returned nothing but "aborted". Older tool results are now
  shortened to their beginning when room runs out, the tool descriptions count towards the budget, and if the model
  server still reports an overflow the sub-agent halves its prompt and summarises without tools. A sub-agent that
  repeats the same call is stopped like the main agent (skipped from the third time, summary after the fourth) instead
  of running to its step limit; if it does fail, the notes it made on the way come back with the error.
- **Auto mode – root always asks, also with passwordless sudo:** in **Auto** the password dialog is the only question
  before a `sudo` command. On a machine where sudo asks for no password (`NOPASSWD`) no dialog ever appeared, so such
  commands ran as root without any question. Orbwise now detects this and shows a normal confirmation card instead;
  `orbwise doctor` warns about it.
- **Auto mode – an old sudo ticket no longer skips the password dialog:** with `timestamp_type=global` or
  `!tty_tickets` in sudoers, one accepted password let every later `sudo` – also from a script – run for minutes
  without the dialog. Orbwise now drops sudo's ticket before commands where the dialog is the question and after every
  password entry.
- **Coding mode – more than 50 `edits` in one call are refused** instead of applying the first 50 and reporting
  success.

### Changed
- **Core and extras apart:** the integrations with services not everyone has – Paperless, mail, calendar, Portainer,
  Trilium, Obsidian, Home Assistant, Telegram – moved from `orbwise/tools/` (and `orbwise/telegram.py`) to
  `orbwise/extras/`, their tests to `tests/extras/`, and CI runs core and extras as separate steps. A test makes sure
  the core only touches the extras where it plugs them in. Nothing changes for users: same tools, same settings.
- **Readable tool names in the chat, real commands on the confirmation card:** above an answer and in the status line
  the chat now says "Web search" or "System update" instead of `web_search` and `system_update` (the technical name
  shows on hover). The confirmation card for a system update or for installing/removing packages shows the command
  that will really run (`sudo pacman -Syu --noconfirm`, `sudo apt-get -y install htop` …) instead of
  `system_update({})`; other tools list their arguments line by line, and an empty box is no longer shown.
- **README and pictures renewed:** the README opens with what Orbwise is for – the local assistant you can trust with
  your Linux machine –, a short film of a coding task (diff card, approval, result with preview and Undo), three
  reasons and a three-line quick start. All screenshots show the current interface; `scripts/screenshots.mjs` signs
  in with the access token, starts each picture from a clean chat and can also record the film (`demo`, needs ffmpeg).
- **Coding mode – sub-agents in parallel, as far as the model server allows:** several sub-agents started in one step
  already ran at the same time, but unchecked: on a llama-server with one slot they kept swapping prompts, so each step
  re-read everything. Now as many `explore` sub-agents run side by side as the server serves at once (its slot count;
  remote/API servers up to `coding.subagent_parallel`, default 3) – with one slot they run one after the other.
  `general` sub-agents, which may change files, never overlap.
- **Coding mode – related tests first, also for npm and Go:** with vitest or jest as the project's test runner the
  check runs the tests related to the changed files first (`vitest related` / `jest --findRelatedTests`), with Go the
  packages of the changed files – the whole suite only once those are green, as with pytest.
- **Coding mode – checks in Poetry projects:** with a `poetry.lock` and no `.venv` in the project, pytest runs through
  `poetry run` instead of the system Python, where it was usually missing.
- **Background commands can ask for the sudo password:** `shell` with `background: true` got no password dialog, so
  a `sudo` in it (or in a script it started) simply failed. It now asks like a foreground command; the one-time token
  lives until the job ends.
- **Interface tidied up – calmer and less wordy:**
  - The start page shows the orb and a line that changes with every new chat (by time of day and mode) instead of
    one fixed greeting; the suggestion pills are gone.
  - Controls look like what they are: the toggles in the input bar (Plan, Auto, Think) are plain text buttons, the
    header buttons (project folder, sandbox, check) and the model picker are rectangular – no more pills everywhere.
    The sparkle and lightning icons are replaced by neutral ones.
  - Settings use real toggle switches instead of buttons reading "On"/"Off".
  - Clearer labels: the auto button reads "Auto: Read" instead of just "Read"; the icon buttons at the top right
    carry their names (Voice, Wake word, Activity) when there is room; the state under the orb is written normally
    instead of in spaced capitals.
  - Less text: short or no descriptions in settings and menus, a shorter hint under the input, no explanatory
    message when switching modes.
  - The orb next to the input during a chat is off by default (still available under *Settings → Orb in the chat*);
    it stays on the start page.
- **Thinking in large windows ends when the window is full:** from 16k on there was no limit at all, so a runaway
  reasoning chain ended in a context overflow. It is now cut when no room would be left for the answer; below that
  the model still decides how long it thinks.
- **Coding mode – the tests of the changed files run first:** the automatic check used to start the whole pytest
  suite after every answer and every fix round. It now runs the test files that belong to the changed Python files
  first – changed tests themselves, tests named after the module (`test_<module>.py`) and tests that import it, at
  most ten – and the whole suite only once those are green. A fix round with a failing test costs seconds instead of
  the full run. Without matching tests, or when a `conftest.py` changed, the whole suite runs as before.
- **Internal – the answer loop is split up:** `Agent._run` kept nine loose variables in one 200-line loop. The state
  of an answer now lives in a small `Turn` object and the loop consists of separately readable steps (may it go on,
  one model step, answer without calls, run the calls, pause); `run` and `run_in_chat` share one frame. No change in
  behaviour apart from the fix above.

## [0.4.0] – 2026-11-10

### Added
- **Coding mode – checks before "done":** when an answer changed files, Orbwise runs the project's tests and linters
  (from `check:` in `.orbwise.yaml`, `coding.verify_command`, or detected) before the answer ends. Failures go back to
  the model, which fixes them – up to three rounds – and the answer ends with **✓ Checked: …** or an honest **⚠ Checks
  still failing: …** written by Orbwise, not the model. `edit`/`write` also check the syntax right away (parse only).
- **Coding mode – repo map:** new tool `map` lists classes, functions and methods per file with line and signature,
  for a folder or the definitions of a name – one call instead of many reads and greps. Uses universal-ctags if
  installed, otherwise built-in parsing; cached per project.
- **Coding mode – sturdier edits:** `edit` takes several changes to one file in one call (`edits`, applied in order,
  all or nothing – the message names the change that failed). An existing file must be read in the chat before it is
  edited (new files and files the agent wrote itself are fine). After three failed edits in a row on the same file
  the error tells the model to re-read the section or rewrite it with `write` instead of guessing variations until
  the step limit.

### Changed
- **Documentation tidied up:** the README is a short overview now (installation, first steps, commands,
  troubleshooting); the details moved to `docs/` – models, coding, voice/skills/integrations, memory, security and
  configuration. Setup is described through the web UI; the optional `config.yaml` is covered on its own experts page.
- **Model page tidied up:** the details of a model are split into tabs (Overview, Performance, Quality, Diagnostics)
  instead of one long page; the context window is a slider; options such as experts in RAM, KV cache, batch size and
  speculative decoding are switches with a one-line explanation, longer explanations sit behind an **i**. The list
  groups models into Local and API with a fit pill and a filter field; GPU and llama.cpp status moved into a slim line
  next to the tabs ("Check for update" only looks; installing needs a newer build). *Add* hides presets and search
  results that don't fit (one click shows them) and drops the empty *On disk* column.

### Fixed
- **Orb next to the input bar:** a long status line under the orb ("40,658 tokens · at most ~56 s") ran into the input
  bar. It now stays in the orb's column and wraps to at most two lines.

## [0.3.5] – 2026-11-08

### Changed
- **No autostart by default:** the installer only adds the *Orbwise* entry to the application menu (it starts the
  server when needed). Starting at login is opt-in: `install.sh --autostart`, **Settings → General → Start at login**
  or `orbwise autostart on|off`. An existing autostart entry from an earlier install stays until you turn it off.

### Added
- **Orb in the chat:** a bit smaller and, when the window is wide enough, right next to the input bar instead of in the
  corner. Settings → General sets its size (off, small, medium, large) and place (left or right of the input bar, top
  right) – remembered per device like the theme. On phones only the size applies.
- **Step limit** in Settings → General: how many tool steps an answer may take before Orbwise sums up and offers to
  continue – separately for tools and coding mode (10 … 500), or unlimited; then only loop detection and the stop
  button end an answer. The choice survives restarts and takes precedence over `tools.max_steps` / `coding.max_steps`,
  which now also accept `0` for unlimited.
- **Disk space** in Settings → General: what Orbwise takes up on disk, in total and by group (language and image
  models, programs such as llama.cpp, voices and Chromium, cache, artifacts, restore points, your data). Downloaded
  models can be deleted right there; the cache, artifacts, restore points, older llama.cpp builds and the Chromium
  download can be emptied. Files in use stay. Replaces the separate *Artifacts* row.
- **MoE experts in RAM:** for mixture-of-experts models that don't fit in video memory, llama.cpp keeps only the
  expert weights of the first N layers in system memory (`--n-cpu-moe`) – attention and KV cache stay on the GPU.
  Models → *Experts in RAM (MoE)*: automatic (recalculated when context or KV cache change), off or a custom number.
  New MoE models that would only fit with a small context get 32k context and the right number right away; the memory
  display counts the experts in RAM.
- **Measure quality** on the model page: llama-perplexity compares KV cache f16/q8/q4 and other quants of the same
  model with the most precise version available (same top token %, KL divergence, perplexity) on a fixed German and
  English text.

### Fixed
- **Measure quality** stopped right away with "403 Please respect our robot policy": Wikipedia rejects requests
  without a proper User-Agent. Orbwise now sends one with program, version and project URL, pauses between articles,
  falls back to the English wikitext-2 test set from Hugging Face, and names the text used under the results. If no
  source works, the message says where to put your own text instead of a traceback.
- **sudo inside scripts, Makefiles and other programs** (`./install.sh`, `make install`) now gets the password
  dialog instead of failing for lack of a terminal: shell commands the model runs get a small `sudo` wrapper in front
  of the `PATH` that adds `-A`. The dialog shows what really gets root (`./install.sh → sudo pacman -S …`), and a
  remembered password never applies to such calls.
- **Version shown as 0.1.0 after updating:** `orbwise update` and the Update button only followed the branch the
  installation sits on – one that is gone on GitHub, or an old one long merged, never got new commits. Updates now
  follow the repository's main branch in those cases (a branch with your own unmerged commits stays), and
  `scripts/bootstrap.sh` no longer insists on a branch named `main` that does not exist. `orbwise version` and
  `orbwise doctor` show the version number again, not only the commit.

### Changed
- **Code structure (no behaviour change):** the shell-command check is a package with a rule table per program
  instead of long if-chains (`tools/safety/`, highest function complexity 144 → 23); `server.py` (2,600 lines, 92
  routes in one function) is split into `hub.py` and `webapp/` with one route module per area; the web client
  (`app.js`, 6,700 lines in one block) is split into ES modules under `web/js/`, still without a build step – the
  model page (1,470 lines) in turn into list, details, tuning, "Add" and "API server" modules.
  Checked against the previous version: identical answers of the safety check for over 43,000 commands, the same
  route for every path, and the same views in a browser walk-through of the UI.
- **One place for the version:** `orbwise/__init__.py`; `pyproject.toml` reads it (hatch). CI checks that the
  version has a changelog section and that the wheel carries it, also on pushes to the main branch (CI only ran for
  pull requests so far); the release workflow checks the changelog section too. The real-browser test skips itself
  where Chromium does not render instead of failing.

### Security
- The password dialog only hands the password to the askpass helper when the request really comes from it, started
  by a `sudo` running as root – a command that read the one-time token from its environment and asked by itself
  gets nothing.

## [0.3.0] – 2026-11-07

### Added
- **LLM benchmark script** (`scripts/llm_bench.py`, outside the web UI): runs the model profiles through MMLU-Pro,
  GSM8K, HumanEval, ARC-Challenge, IFEval and a speed test (prefill/generation tok/s) and prints a score table like
  in model announcements – fixed samples from the original Hugging Face datasets, starts/stops llama-server profiles
  itself, can resume interrupted runs; results as Markdown, CSV and JSON.
- **Charts in the chat**: images the agent creates (charts, `generate_image`) appear under the answer instead of
  opening in an image viewer – new tool `show_image`, and `open_file` shows freshly created images in the chat.
- **Artifacts folder** (`<data>/artifacts`): charts, exports and helper files without a requested location land there
  (writable in the auto-mode cage); Settings → General shows its size and empties it.
- **Quit button** at the bottom of the sidebar and **`orbwise stop`**: shut Orbwise down cleanly (model server, sandbox
  containers, background jobs) – also after `orbwise update`, which restarts the server in the background where Ctrl+C
  no longer reaches it. Stopping/restarting now only hits real `orbwise serve` processes, not shells or editors whose
  command line merely contains the text.
- **FLUX.3 Image Klein** (also with AtomicChat's text encoder without refusals, and Klein Base): set up as
  stable-diffusion.cpp documents it – FLUX.3 GGUF, Qwen3-VL 4B, FLUX.2 VAE, 16 steps at CFG 1.0 – with editing from
  reference images; found by the Hugging Face search too. Downloading FLUX.2/FLUX.3 klein updates the sd-server first
  (support arrived in October 2026). FLUX.2 klein now also edits with references and takes the GGUF repos named in
  the sd.cpp docs first; the FLUX.2 VAE no longer collides with FLUX.1's `ae.safetensors`.
- **Delete memory entries:** in *Memory*, every fact and every journal day has a delete button. A fact is removed
  exactly (not every fact containing the words); a day forgets its log, summary and search entries – learned facts and
  the chats in the sidebar stay. Works for the regular memory and each coding project's own.
- **Own backend (experts):** use a server Orbwise does not run – for language models any OpenAI-compatible server
  (Strata, vLLM, LM Studio, llama-server elsewhere; *Test connection* lists its models), for images the OpenAI Images
  API, Automatic1111/Forge or an external sd-server. Orbwise only talks to it (no context window or KV cache to set);
  API keys live in the keyring. An own backend named Strata is not touched by the old Strata cleanup.
- **All text-to-image models from Hugging Face in the image view:** search and sort like for language models; the
  model family is recognised (FLUX.1, FLUX.2 klein, Qwen-Image, Z-Image, SDXL incl. Pony/Illustrious, SD 1.5), the
  loadable files are listed with size and fit, and the family's text encoder and VAE are added on download.
  Unsupported repos (LoRA, ControlNet, video, unknown) say why.
- **Only one model in memory:** `image.unload_llm` now defaults to `always` – the language model leaves the video
  memory before the first image on every card (`auto` keeps the old behaviour).
- **Image models:** besides Qwen-Image 2.1 now **Z-Image Turbo**, **FLUX.1 schnell**, **FLUX.1 dev**, the new
  **FLUX.2 klein 4B/9B** and **Stable Diffusion XL** – up to ~20 GB VRAM (Q8 from 20 GB). In image mode the model menu
  at the top lists only the image models and *Models* in the sidebar opens their management: download (progress,
  cancel, resume), activate, delete – no terminal needed. Steps and sampler follow the model, editing only where the
  model can. Shared files (FLUX's VAE) are stored once and kept while another model uses them. Older setups are taken
  over as Qwen-Image. CLI: `orbwise model add|remove <image model>`.
- **Version and update in the web UI:** the bottom of the sidebar shows the installed version (version · date ·
  commit). Orbwise checks for updates at most every 3 hours; *Update available (n)* lists what changed and updates
  with one click – git pull, dependencies, restart (also as a systemd user service), then the page reloads itself.
- **Adding models, LM-Studio-style:** the *Add* tab opens with trending GGUF models from Hugging Face that fit your
  video memory (deduplicated across uploaders) instead of only a fixed list; search runs while you type, sorted by
  downloads, trend, likes or last update, with a *fits my memory* filter. Every model shows parameters, architecture,
  maximum context, license, vision, tool calls and whether it is gated; every quantization a video-memory bar, the
  context that roughly fits next to it and a short quality note. A warning appears before the download when the
  installed llama.cpp does not know the model's architecture yet.
- **Hugging Face token in the settings** (*General → Hugging Face*, checked with Hugging Face, kept in the keyring) for
  gated models, with a clear "accept the license" message and link instead of a bare 401. `HF_ENDPOINT` selects a
  mirror.
- **Access token for the UI and API:** before, any program on the machine – also one of another user – could drive
  Orbwise over localhost and, in Auto mode, run commands in your name. Now everything needs a secret token from
  `~/.config/orbwise/web-token` (readable only by you, created on first start). The app menu entry, `orbwise serve
  --open` and the new `orbwise open` sign the browser in through a one-time link (HttpOnly cookie, about a year – the
  token never lands in the browser history); without it a sign-in page asks for the token. The `orbwise` CLI sends it
  along; `/v1` keeps its own API key.
- **Code check:** the chat shows the current step ("Code check: Security") instead of "waiting for the model", and
  every running step has a **Stop** button in the activity panel – it ends the check with a report of the state so far
  (findings marked as not verified) and fixes nothing automatically.
- **Push to GitHub from the project menu**, also for projects without a GitHub repo yet: pick one of your (freshly
  created, empty) repos, Orbwise adds it as `origin` (never re-points an existing one), runs `git init` and a first
  commit if needed – files with credentials like `.env` or keys stay out and are reported – and pushes. Works for the
  sandbox working copy too; the `github_push` tool takes an optional `repo` for the same in chat.
- **Code check (🛡 Check, `/review`)** in coding mode: runs the project's tests/linters/type check and security
  scanners (ruff, bandit, semgrep, gitleaks, shellcheck – new in sandbox image `:4`) in the sandbox, then reviews with
  fresh eyes in separate passes (bugs, security, structure), has a sceptical pass prove every finding, reports in the
  chat and fixes confirmed findings and failing checks automatically (re-checking, up to two rounds).
- **Goal mode (`/goal <goal>`):** works on a goal without "continue" – no step limit per answer, finished only when
  the model reports `[GOAL REACHED]` (otherwise it is nudged to carry on), `[QUESTION]` waits for you; chip with the
  goal and step count above the input, `/goal stop`, limits `coding.goal_max_steps`/`goal_max_minutes`.
- **Leaving a sandbox chat asks first:** with changes not yet applied, a new chat, another chat, a mode switch, a
  project change, cloning or deleting the chat offers *Apply and continue*, *Continue without applying* (they stay in
  that chat) or *Cancel*; deleting a chat with a sandbox warns that the working copy goes with it.
- **Docker in the sandbox (opt-in per chat, rootless Podman only):** build and run Docker projects inside the
  sandbox – nested rootless Podman as an unprivileged user behind `docker`/`docker compose`, with only `/dev/fuse` and
  `/dev/net/tun` added (no `--privileged`, no `CAP_SYS_ADMIN`, `no-new-privileges` kept); a self-test runs on
  switching it on and falls back to a bundled seccomp profile only if needed. Published ports work with `screenshot`.
  Image `orbwise-sandbox:3`; older sandboxes switch to it when Docker is turned on.
- **Screenshots in coding mode:** new tool `screenshot` renders a page (dev server on localhost, HTML file) with
  headless Chromium – inside the sandbox container (image `orbwise-sandbox:2` now ships Chromium) or with the
  browser on the machine – and shows it under the answer, also after reloading; models that see images get a
  description back. Screenshots of foreign web pages count as untrusted content.
- **Clone from GitHub with a branch:** click a repo to pick its branch; `github_clone` takes `branch`, an existing
  folder is switched to it.
- **Skills:** every integration and built-in ability can be set up and switched without editing `config.yaml` –
  in the installer (pick by number, enter details, connection tested right away), under **Settings → Skills** in the
  web UI (state, on/off switch, form with help per field, *Test connection*, changes apply at once; Telegram finds
  its chat ID after `/start`) and with `orbwise skills [setup|enable|disable]`. The installer's Brave question is
  now part of the skill selection.
- **Credentials in the keyring:** tokens, passwords and API keys go to the session keyring (Secret Service via the
  new `keyring` dependency), without one to `~/.config/orbwise/secrets.json` (0600). Plain-text credentials in
  `config.yaml` are moved there on start (backup `config.yaml.bak`, comments kept). `orbwise doctor` shows where they
  live and warns about leftovers. There is no `.env`; `$ORBWISE_…` variables still work as a fallback.
- **Coding sandbox (like Claude on the web):** a working copy of the project on its own branch, the agent's
  commands run in a Podman/Docker container (no credentials inside, limits, network on/off per chat, stops when
  idle). Shell and file changes in the copy run without asking; **View changes** with diffs, **Apply to project**
  with conflict check, **End sandbox**. Default image `orbwise-sandbox:1` is built on first use (`sandbox.*`).
- **Tables in answers:** Markdown tables (with column alignment) are shown as real tables; also *italic*,
  ~~strikethrough~~, quotes and horizontal rules.
- **No more browser pop-ups:** all questions (delete, confirm, feedback text, project folder) appear as Orbwise's
  own dialog; the project folder dialog lets you click through the folders.
- **Project chip shows repo and branch:** `owner/repo` and the current branch (in the sandbox the `orbwise/…` branch
  of the working copy), updated after every answer.
- **GitHub:** sign in via `gh` or a token; clone your repos from the project chip, push the branch (sandbox menu or
  `github_push`, always asks) with a link to create the pull request. The token never lands in `.git/config`.
- **Brave quota in the activity panel:** the quota Brave reports with every answer
  (`X-RateLimit-*`) is kept – Orbwise does not count itself; a tile shows used / limit / remaining / reset date (orange from 80 %, a notice below
  10 %), `orbwise doctor` prints it, and a used-up quota is not queried again until it resets (with
  `search_fallback` the result pages are used instead).

### Changed
- **Typing loads the language model:** after *Unload model* (or when the image model still holds the video memory
  and the image view is closed), typing or speaking in Tools/Coding now loads the language model in the background –
  the question no longer waits for the whole load after sending. In the image view nothing is loaded.
- **Piper is the speech output again (default), Pocket TTS stays selectable:** Piper reads numbers, dates and times
  itself (espeak-ng) and is fast on the CPU – no video memory. It runs in its own Python environment as a local
  server (GPL-3.0, never inside Orbwise), sets itself up on first start with the voice of your language (German:
  Thorsten), and *Settings → Voice* downloads, selects, previews and deletes voices; Pocket TTS is in the same menu.
  Users who had a Pocket voice are moved to Piper once; choosing Pocket again sticks.
- **Token line:** shows llama-server's **prompt cache in RAM** (`--cache-ram`: how many already read chats it keeps,
  GB used of the limit – read from the server log); the KV cache only appears when part of it spills into RAM.
- **Activity panel:** the newest step is at the top of its group; the "context in memory" tile with the green bar is
  gone (the line under the input shows it); with several GPUs the GPU and VRAM tiles show one row per card (GPU 1,
  GPU 2 …); tokens/s and the context tile now update live while the model thinks, too.
- **Token line under the input:** instead of the static hint it shows the context in use (e.g. *Context 12k / 64k*),
  how many tokens of the window fit in VRAM and in RAM (KV cache) and the tokens of this chat session (read +
  written; the tooltip lists read, written, reused from the cache and the number of model requests). Kept per chat.
- **Several GPUs:** Orbwise detects all cards and counts their memory together (recommendations, context of new
  models with a buffer per card, telemetry with each card in the tooltip). The model page gets a **GPUs** section:
  automatic split by free VRAM or a custom share per card (`--tensor-split`, 0 % = not used), kept per model.
- **Auto mode = only sudo asks.** Everything runs without asking, as in your own terminal – servers, Docker, network,
  deleting. Only `sudo` (also `yay`/`paru`/`makepkg -si`) asks, through the password dialog alone (no extra card, no
  remembered password), plus pushing and sending e-mail. No outside-content guard and only credentials in the
  data-leak guard – a deliberate risk; *Read + edit files* is the careful choice.
- **"Read + edit files" runs builds and tests isolated:** in a bubblewrap cage without network, writable only in the
  project and a private `/tmp`; when a command needs to write elsewhere, root or the internet, Orbwise asks once to run
  it without isolation.
- **Chromium for hard web pages:** if none is installed, Orbwise downloads Google's chrome-headless-shell once to
  `~/.local/share/orbwise/chromium` (no root; asks first outside Auto, a "no" is remembered).
- **Auto mode isolates shell commands (bubblewrap).** What Auto runs without asking now runs in a cage: only the
  project folder (coding) and a private `/tmp` are writable, the rest of the system and your home read-only;
  credentials, browser profiles, Orbwise's config, tokens in the environment, the session D-Bus and the Docker socket
  are invisible. Network stays on, but connections from the cage to Orbwise itself are refused. Before, `python -c`,
  scripts or `npm test` could do anything the command text did not show. If a caged command needs to write elsewhere,
  Orbwise asks once to run it without isolation. Without a working bubblewrap, Auto asks for shell commands; the
  installer adds the package, `orbwise doctor` and the Auto menu show the state.
- **README:** new screenshot of coding in the sandbox (the agent checks its page with a screenshot), shorter intro;
  deep technical parts (context stages, prompt-cache tuning, coding tools, sandbox hardening) fold out on demand.
  `scripts/screenshots.mjs` can regenerate single shots (`… sandbox`) and uses a small demo project.
- **Coding: own memory per project.** Facts, earlier conversations and `recall` in a coding chat belong to its project
  folder (`memory/projects/<id>/`) – separate from the regular chats and from other projects; coding chats no longer
  end up in the daily summaries. Existing facts stay in the general memory, search entries of earlier coding chats
  move to their project automatically. The *Memory* sheet shows which memory is open.
- **Coding: more tool steps per answer** – `coding.max_steps` (default 60) instead of the 25 of tools mode before
  Orbwise pauses with "continue".
- **Prompts, two targeted rules from observed mistakes:** coding mode changes existing files with `edit` instead of
  rewriting them (whole rewrites caused the cut-off tool calls); in both modes a failing tool is reported with its
  own message, without inventing a cause.
- **Room for output in every mode and window:** a quarter of the context window (at most 16k tokens) stays free for
  the answer – tools and coding mode, small and large windows (8k: 2k, 49k: ~12k, 128k+: 16k). Compaction starts a
  bit earlier, long answers and whole files no longer break off mid-call.
- **Start:** Orbwise always starts with an empty chat in tools mode (an empty one is reused, earlier chats stay in
  the list); after the model has loaded only the system prompt and tools are pre-read, no old chat. The image view is
  only restored on a page reload within the same server run.
- **Sandbox in auto mode:** everything inside the sandbox runs without asking – also `sudo`/`apt` (root in the
  container only) and shell commands after reading a web page. In return, reading files outside the working copy asks
  (nothing private gets into the container); writing outside the copy and GitHub pushes still ask.
- **Fewer tools by default:** 15 thin wrappers around single commands are off by default – `top_processes`,
  `kill_process`, `service_status`/`_control`/`_logs`, `network_info`, `ping_host`, `open_ports`, `check_port`,
  `disk_usage`, `list_directory`, `search_file_contents`, `ssh_connect`, `ssh_disconnect`, `list_installed_apps`. The
  model does the same with `run_shell` (`ps`, `systemctl`, `journalctl`, `ss`, `df` … – read-only commands still run
  without asking, changing ones still ask), guided by a short hint. The basic tool set shrinks from about 6.0k to
  4.4k estimated tokens; `tools.extra: [sysadmin]` (or single names) brings them back.
- **Leaner tool descriptions:** the tools-mode tool list is about 22 % smaller (≈16.4k → ≈12.7k estimated tokens with
  all integrations): shorter descriptions, no descriptions for self-explanatory parameters, repeated phrases unified.
  Names, types, required parameters and the rules the model must follow (confirmations, untrusted mail content,
  `power` instead of the shell …) are unchanged.
- **ROCm | Vulkan switch** (CUDA | Vulkan on NVIDIA) on the llama.cpp line of the model page: moves all llama.cpp
  models to the other build of the installed version, downloading it first if needed, and restarts a loaded model.
- **Thinking levels strictly from the template:** only levels the chat template itself compares or lists (at least
  two) are offered, under the model's own names (`low`, `xhigh` …) with the template lines as evidence in the menu.
  No built-in levels or names any more (also no low/medium/high for gpt-oss); templates that merely mention
  `reasoning_effort` count as on/off.
- **llama.cpp updates on the model page:** the llama.cpp line shows when a newer build exists ("Update to b…",
  checked at most every 3 hours, offline the last known state), a loaded model restarts with the new build right
  away, and the ROCm build matching the installed ROCm version is chosen when a release has several. The installed
  ROCm version is shown next to it with a link to AMD's guide when a newer one is out – Orbwise does not update ROCm
  itself (system package with drivers). `orbwise doctor` shows ROCm and warns when the build targets another major.
- **Thinking levels come from the model:** models with their own levels (`reasoning_effort` in the chat template)
  show exactly those levels in the Think menu and settings, with the model's default marked; models with only on/off
  (or unknown) show Off / On. Orbwise's own level budgets (~500 / ~2,000 tokens with a cut-off and a second pass
  without thinking) and the "think briefly" hints are gone – the model decides how long it reasons at its level. The
  cap in small context windows (< 16k) stays.

### Removed
- Everything from the time the project was called differently: the old command name, the environment-variable
  aliases, the automatic migration of old folders and launchers. The assistant's default name is now **Orbwise**
  (`assistant_name`); the persona is described neutrally. Only the pre-trained wake word model (`hey_jarvis`) stays
  the default, as there is no "Hey Orbwise" model.
- **Separate vision model:** screen and image questions (`look_at_screen`, `look_at_image`) are now answered by the
  loaded model when it can see images (llama.cpp with `mmproj`, Ollama with vision); without image support the tools
  are not offered. `vision.backend`, `base_url`, `model`, `api_key` and `keep_alive` are ignored; `vision.enabled`,
  `timeout` and `screenshot_command` stay.
- **Learning from experience:** lessons, the idle reflection and the thumbs up/down under answers are gone – with
  local models they rarely helped, and reflecting while idle pushed the chat out of the prompt cache (the next
  question re-read everything). Stored lessons (`lessons.json`) are deleted on the first start; old
  `memory.learning` / `memory.lessons_max` settings are ignored.

### Fixed
- **sudo inside `bash -c '…'` / `sh -c "…"`** got no password dialog (not even in Auto): it ran without `-A`, failed
  for lack of a terminal and the model was told root had been refused. It now gets the dialog like a plain `sudo`; if
  sudo is buried in a script or Makefile, the model is told to rerun it with `sudo` in front instead of giving up.
- **Text encoders and FLUX 3 Image Klein were set up as image models:** repos like
  `FLUX-3-Image-Klein-TE-Uncensored-GGUF` hold only a text encoder (or a prompt upsampler, "pup") and are now shown as
  "belongs next to an image model"; FLUX 3 Image Klein (text encoder Qwen3-VL-4B) is its own generation and marked as
  not supported yet instead of being set up as FLUX.2 klein. Models already set up like this are flagged with the reason.
- **FLUX.2 klein models were set up as FLUX.1** (e.g. `flux3-image-klein`): any repo with "flux" in its name got
  FLUX.1's text encoders and VAE, and sd-server stopped with "get sd version from file failed". Now *klein* is
  recognised (4B or 9B from the name, else from file size and quantization), newer FLUX generations are marked as not
  supported, and plain "flux" only counts as FLUX.1 with a matching `base_model` tag. Models set up wrongly before are
  flagged on the image model page; an unrecognised model file gets a clear message, and the page shows the sd-server
  version with an **Update** button.
- **Image mode loaded the language model again in the background:** the daily summaries (every 5 minutes) asked the
  language model, which took the video memory back from the image model – also right after unloading it by hand.
  Now clicking *Image* unloads the language model at once; the active image model loads with the first picture; while
  the image view is open no summaries or index rebuilds run, memory embeddings go to the CPU, and after 10 idle
  minutes only the image server stops. The language model returns when you leave the image view or ask something.
- **Image mode:** the sidebar navigation (Models, Planner, Memory, Settings) sat right under the mode switch; it is at
  the bottom again like in the other modes.
- **`orbwise update` did not restart a running server** since the access token: it asked `/api/status`, which now
  needs the token, and took the server for stopped. It now asks the token-free `/api/alive`.
- **Image mode with several GPUs:** since the multi-GPU change the image engine took the *sum* of all cards' VRAM, so
  on e.g. 2×12 GB it kept the language model loaded and skipped `--offload-to-cpu` – the image model then had no room
  on the one card sd-server runs on. It now goes by the biggest single card. A seed of 0 is no longer turned into a
  random seed.
- **Auto mode saw `sudo` only by name:** `/usr/bin/sudo`, `/bin/su`, `s""udo` or `/usr/bin/git push` ran without the
  password dialog or the push question. Root and push are now also recognised behind paths and quotes, and
  `/usr/bin/sudo` gets the password dialog like `sudo`.
- **Toasts blocked the buttons under them** (activity, model, voice in the header; the mode tabs on the phone) for as
  long as they were shown. They now sit below the header and let clicks through (links in them stay clickable).
- **Phone:** choosing a mode closes the sidebar; Esc closes the activity panel when it covers the chat.
- **Push to GitHub from the sandbox** landed only an empty branch: the push took the branch of the working copy as
  committed, while the agent's changes were still uncommitted. Open changes are now committed first (in the
  container); without new commits nothing is pushed instead of creating an empty branch.
- **One branch per chat:** a sandbox switched on again (or started by the code check) reuses the chat's earlier
  `orbwise/…` branch instead of creating a second one named after the changed chat title.
- **sudo failed silently in the cage** (e.g. installing a package via `yay`): the cage forbids it; Auto no longer
  cages, yay/paru get the password dialog, and a package manager without `sudo` gets a hint.
- **`curl -A "$UA" …` was flagged as "reads credentials"** – curl options are no longer taken for file names.
- **Reload kept only the last 40 messages** – the whole chat is shown again.
- **Live thinking slid out of view:** when the model thought again after text or a tool, the open thinking block sat
  above it; now it stays at the bottom while thinking and moves back to the top when collapsed.
- **Activity panel showed no tools** (same cause as "New chat": the failing UI update).
- **"New chat" did nothing** (and other buttons stopped updating the page): a hint in the Auto menu shared a CSS
  class with the thinking menu, which removed it – every later UI update failed. Chat switches right after an answer
  now also wait for the clean-up (journal, search index) instead of being refused.
- **Auto mode seemed ignored in the same chat:** after a web page, e-mail, PDF or image, everything that changes
  something asks – in every auto mode, as long as that content is in the chat. The card now says so clearly and offers
  **Allow + stop asking in this chat** (asks again when new outside content arrives).
- **Switching the sandbox off and on within a chat:** the model kept using absolute paths of the previous place from
  the conversation and wrote into the real project. Paths now follow the switch – with the sandbox on, paths in the
  real project (file tools, `workdir`, `cd …` in shell commands) point to the working copy; after switching it off,
  paths of the old copy point to the project. The next message tells the model about the switch, and a leftover of an
  old copy without `.git` is replaced by a fresh one.
- **Sandbox asked for every file in Next.js-style projects:** paths with `[ ]`/`{ }` (`app/forms/[id]/page.tsx`)
  counted as glob patterns and therefore as “maybe outside”; file tools now check them literally (also in the auto
  modes without sandbox). A file really outside the working copy says so in the prompt.
- **A cut-off tool call broke the chat for good:** the truncated arguments were stored as a raw string and sent back
  with every request, so llama-server answered 500 until a new chat was started. Truncated arguments never enter the
  history any more – a cut-off `write` is saved up to its last complete line and the model continues with
  `append=true`, other calls are retried; arguments that are not valid JSON (older chats) are sent as `{}`, so
  affected chats work again. Coding mode keeps a quarter of the window (up to 16k tokens) free for output, so a
  whole file fits more often.
- Cut-off tool calls: errors llama-server sends as `error:` lines in the stream are recognised too, and the retry
  always makes room first.
- A tool call cut off mid-way (e.g. a huge file in one `write`, until the output/context limit) ended the answer with
  llama-server's 500 “Failed to parse tool call arguments”: Orbwise now retries the step once with a hint – only for
  that request, not stored – to write large files in parts; `write` got `append=true` for that, and the coding
  prompt suggests it for files over ~250 lines. A second failure shows a clear message instead of the raw error.
- Chat did not always follow while generating (e.g. when the thinking block opened): every change in the chat now
  keeps it at the bottom unless you scroll up yourself (scrolling back down follows again); following scrolls
  instantly instead of the CSS smooth animation, which lagged behind and broke off while streaming.
- Building the sandbox image failed when the host had no usable `/dev/net/tun` (pasta: “No such device”): the build
  now uses the host network (only apt-get for the own Containerfile), and errors naming `/dev/net/tun` explain the
  usual cause (kernel update without reboot → reboot or `sudo modprobe tun`; meanwhile “Network: off” works).
- `screenshot` reported only “no image”, so the model guessed a reason (e.g. TUN from an earlier Docker attempt):
  it now checks first whether a server answers at the URL (otherwise: start it with `background=true`, or pass the
  HTML file path), passes on Chromium's own error, and avoids the common renderer crash in containers
  (`--disable-dev-shm-usage`); a refused connection no longer yields a screenshot of Chrome's error page.
- Sandbox with Podman installed showed Docker's “failed to connect to the docker API”: when Podman is not usable its
  reason now comes first, with a fix for common causes (missing subuid ranges, timeout on first start, missing
  `XDG_RUNTIME_DIR` when run as a service – now set automatically); `podman info` may take up to 60 s, failures are
  only cached for 15 s.
- **Sandbox escape via git:** Orbwise ran git on the host inside the working copy's `.git`, which the container can
  write – a hook or `core.fsmonitor` placed by the agent would have run on the host (with the GitHub token in the
  environment during a push), and a rewritten `origin` would have received the token. Commits now run in the
  container, pushes go through a fresh repository to the remote remembered when the copy was made, branch and repo
  are read without git. Host writes into the copy no longer follow a symlink swapped in by the container.
- Auto mode no longer asks for `ps -o user` / `ps -C name` (option values were taken for the BSD `e` modifier) and
  for reading `/etc/passwd` (world-readable, no passwords).
- **Read-only shell commands with awk asked for confirmation:** an awk program like `'{print $2}'` was checked as
  if it were a file name (and flagged as "reads credentials"), and awk had no read-only rule. Programs and search
  patterns of awk, grep, rg and sed are no longer treated as files, and awk without `system()`, pipes, output
  redirection, `getline` or program files counts as read-only.
- **Prewarming while typing was wasted with thinking on:** it always warmed up the prompt *without* thinking, but chat
  templates render a different prompt start with thinking enabled – the question afterwards read everything again
  (a new chat: ~14k tokens of system prompt and tools). Prewarming now uses the thinking mode (and level) of the next
  question; toggling the thinking button warms up the new variant, and the activity names "thinking mode changed"
  as the reason instead of "server".
- **Long chats fell out of the model server's cache:** the RAM prompt cache (`--cache-ram`) was capped at 4 GB, and
  llama-server does not store a chat state larger than that – after a daily summary, a Telegram message or a chat
  switch a 40–60k-token chat on a 27B model was read in full again. The cache is now sized for about two full chats
  of the loaded model (at most 25 % of RAM, never less than before). After daily summaries the open chat is read in
  again even if a summary failed or came out empty.
- **Daily summaries no longer repeat:** whether a day needs a (new) summary now depends on the journal's content,
  not its file time. A journal with a file time in the future (backup, sync) made Orbwise summarise the same day
  every 5 minutes, each time pushing the chat out of the prompt cache.

## [0.2.0] – 2026-10-24

### Added
- **Coding mode like OpenCode 2:** the coding agent gets its own tools – `read` (line numbers, folders, PDFs, nested
  `AGENTS.md`), `edit` (exact replace that forgives curly quotes, dashes and wrong indentation, strips copied line
  numbers, keeps CRLF, refuses stale files, returns a diff), `write`, `grep` (ripgrep with matching lines), `glob`,
  `shell` (`workdir`, `background` jobs with a note when they finish and a Stop button), `job_output`, `websearch`
  (Brave API first) and `webfetch` (Markdown) – plus **subagents** (`explore` read-only in its own context, `general`
  for sub-tasks; steps shown indented in the activity panel) and **`question`** (answer buttons in the chat). The
  prompt follows OpenCode's way of working; the project's `AGENTS.md`/`CLAUDE.md`, the folder, git and shell go into
  it. The tools mode keeps its tools.
- **Undo per answer** in coding mode: snapshots of the project in a separate git directory before/after each answer;
  "N files changed +a −d" under the answer with **Undo**/**Restore** (`coding.snapshots`).
- **Diffs in confirmations** for `edit`/`write` instead of raw JSON.
- **Pocket TTS voices:** Orbwise now speaks with Kyutai's Pocket TTS (a ready-made program, no PyTorch, local CPU
  server) – far more natural than Piper. The installer sets it up (`orbwise voice install`), otherwise *Settings →
  Voice → Install Pocket TTS*. Its 27 voices are listed with German *Juergen* first; preview with ▶.
- **Language per voice:** each voice speaks a chosen language (German, English, French, Spanish, Italian, Portuguese,
  Dutch), and Orbwise answers in the language of the active voice – Whisper then detects the spoken language itself
  and the fixed spoken phrases follow (German/English). Stored in `state.json`.
- **Find the fastest llama.cpp setting:** the model page measures with `llama-bench` which build (ROCm ↔ Vulkan,
  CUDA ↔ Vulkan) and batch size (512/1024/2048) read prompts fastest – at the start of a chat and at 16k depth – and
  shows a table with prompt and output speed. The fastest batch size is applied; a faster other build can be adopted
  with one click (`POST /api/llamacpp/flavor`, kept as preferred build for updates). IQ quants get a note about
  K quants. Lossless: only speed settings change.
- **Unload the model by hand:** **Unload** on the model page and the model chip frees the video memory (stops the
  llama.cpp server, unloads Ollama) while the model stays selected; the next question or API request loads it
  again (prompt-cache warming does not), and an unloaded model stays unloaded across a restart. The selected model
  can now be deleted: Orbwise unloads it and selects another one without loading it.
- **Why was it read again?** Every model request is compared with the previous one; when more than 5,000 tokens had
  to be read again, the answer's stats line and the activity name the reason (tool list changed, old results hidden,
  summary, other chat/model, edited message, server lost the cache – restart, image mode, API use or hybrid model
  without checkpoint).
- **Batch size for prompt processing:** per llama.cpp model 512 / 1024 / 2048 (`-ub`, with `-b` to match) on the
  models page, remembered and applied on the next server start; the page shows the measured prompt speed (reset after
  a change) and the compute buffer from the server log.
- **Speculative decoding (MTP / n-gram):** the models page detects whether a model has multi-token-prediction
  layers (`nextn_predict_layers` in the GGUF or an `mtp-*.gguf` next to it, now downloaded with Hugging Face models)
  and whether the llama.cpp build supports `--spec-type draft-mtp` / n-gram, offers Off / MTP / N-gram per model
  (remembered, server restart for the loaded one) and shows the draft hit rate from the server log. MTP sidecar files
  no longer show up as separate models.
- **PDFs in the chat:** attach PDFs like images (paperclip, drag and drop; up to 50 MB). They are read locally
  (pypdf, new dependency), shown as a card with title and page count, and their text goes to the model with the
  question – shortened to ~40 % of the context window with a note if needed; scanned PDFs without text are flagged
  when attaching. PDFs count as foreign content (actions need confirmation), the data-leak guard knows their text,
  and regenerate/edit/export keep them. The attach button now has a paperclip icon.
- **API server (OpenAI compatible):** Models → API server turns on `/v1/models`, `/v1/chat/completions` (with
  streaming) and `/v1/completions` at `http://127.0.0.1:8765/v1` for VS Code (Continue, Cline), Open WebUI or scripts.
  Off by default, with its own API key (show, copy, renew), local only. Programs get the loaded model without system
  prompt, memory or tools; Orbwise starts the model server if needed, takes the GPU back from image mode, notes that
  its prompt cache is gone and, if allowed, loads the model a program asks for. The page shows the request count and
  the last client, plus ready-made settings for Continue, Open WebUI and curl.
- **Models page (like LM Studio):** a new **Models** entry in the sidebar lists every model with engine,
  quantization, size and whether it fits in VRAM; the detail view loads a model with one click and shows its memory
  use (model + KV cache, Flash Attention), the context window (separately for Tools and Coding), KV cache, sampling,
  the context test and the log of the last llama-server start (API key masked). Changes to a model that is not loaded
  apply the next time it is loaded. The **Add** tab bundles Hugging Face search, GGUF files in `~/models` and the
  presets; downloads show above both tabs. The header shows the GPU with live VRAM use and the llama.cpp build with
  update/install. The model chip at the top is now a quick switch with a link to the page.
- **Chat actions:** copy any message, edit your own message (the chat continues from there), regenerate the last
  answer, export a chat as Markdown. The chat list is grouped by date (pinned, today, yesterday, …) with a ⋯ menu
  for rename, pin, export and delete; click the chat title to rename it.
- **Learning from experience:** Orbwise notes failed-then-solved tool runs, your corrections and 👎 (new buttons under
  each answer) and, while idle, turns them into short lessons. Only lessons matching the current question go into
  its context note, under a small fixed budget (≈2 % of the window below 16k, ≈3 % above) – the prompt does not grow
  with the number of lessons and the system prompt stays cached. Similar lessons are merged, useless ones dropped,
  everything is visible and editable under Memory → Experience (`memory.learning`, `memory.lessons_max`).
- **Image mode: several references and resolution:** up to 3 reference images (numbered image 1–3, e.g. to bring
  people from different photos into one picture), resolution as megapixels (0.5–2) per aspect ratio, a custom
  width × height or the aspect of image 1; the resulting size is shown before generating.
- **Images in the chat:** attach up to 4 images to a message (image button next to the microphone, Ctrl+V or drag
  and drop). If the active model can see images (llama-server with a vision module – `/props` modalities – or an
  Ollama model with the `vision` capability), it gets them directly; otherwise the message names the file and the
  model uses `look_at_image` with the separate vision model (the tool is loaded automatically, also in lean mode).
  Images are stored under `~/.local/share/orbwise/attachments`, shown in the chat history and count towards the
  context display.
- **Image mode with Qwen-Image-2.1:** a third tab next to Tools and Coding generates and edits images locally via
  stable-diffusion.cpp (`orbwise model add qwen-image` downloads the prebuilt Vulkan build and the model files
  matching the GPU). Format, steps, count, seed, negative prompt, progress per step, gallery with variation, reuse,
  edit, send to phone and delete. On cards below 16 GB the language model steps aside while painting and returns
  automatically when it is needed again, when the image view is left or after 10 idle minutes. Also available as
  `generate_image` in the tools mode and `/bild …` via Telegram.
- **All tools only when they are quick to read:** with a large window Orbwise used to send every tool description
  (~16k tokens with all integrations) – on a slow card (a 27B on 8 GB, ~140 tokens/s) that is over 2 minutes of
  reading after every start, model switch and summary. Now all tools only go along if reading them takes ≤ 10 s;
  otherwise the selection (core tools + matching groups, the rest via `load_tools`) applies – the start prompt drops
  from ~18k to ~5k tokens there. The measured reading speed is remembered per model (`state.json`), and the
  background pre-read now shows how much came from the cache.
- **Docker via Portainer** (`portainer:` in the config): list containers and stacks, check for newer images without
  downloading (registry digest vs. running image), update a container or stack to the newest image, start/stop/
  restart/remove containers and stacks, read logs and install new apps from a docker-compose file. Changes need a
  confirmation; `orbwise doctor` checks the token and lists the environments.
- **SSH to other machines** (`ssh_connect`, `ssh_run`, `ssh_disconnect`; optional short names under `ssh.hosts`):
  Linux commands on a NAS or server like on the PC. User name and password are asked in a dashboard dialog for every
  new connection and go straight to `ssh` – never to the model, the config or the disk. The connection stays open
  for 15 minutes after the last command. Commands are classified like local ones (read-only runs directly, the rest
  after confirmation), `sudo` on the remote machine asks for its password in the dashboard too.
- **Context self-test** (`orbwise context-test [--quick]`, Settings → Context window → *Test context*): checks with
  the active model whether the server runs with the configured window (and no `context_budget_tokens` caps it), the
  KV cache sits in VRAM, how far the token estimate is off, whether the prompt cache works for the same prompt and a
  follow-up (hybrid models: checkpoints), whether a prompt up to the compaction point fits and the model still sees its
  start (code word), and whether an oversized prompt is rejected instead of silently cut. Uses its own messages –
  the open chat stays untouched.

### Changed
- **Coding permissions:** from the auto level *Read + edit files* on, files inside the project folder are changed without
  asking (also outside `$HOME` and in hidden folders like `.github`; never `.git/`, credentials or as root); files
  outside the project ask.
- **Activity panel:** steps are grouped under the question (or routine / Telegram run) that caused them, with readable
  names and an icon ("Web search · linux 6.18 release notes" instead of `web_search query=…`), a spinner while running
  and a check mark with the duration or a cross when done. Clicking a step shows the raw call and its output. Reading
  the chat into the prompt cache is now a single quiet note above the list instead of a row per question.
- **Redesign:** a warm, calm look in **light, dark or system** (Settings → General → Appearance) with a petrol
  accent; headings and answers in a serif reading font (Newsreader), controls in Inter – both bundled under the SIL
  Open Font License. The composer has the text on top and the switches below; the user's message sits in a soft bubble,
  the answer reads as plain text. The orb is now three fine rings around a dot (same states, running tools as dots, the
  context as an outer arc) instead of the glowing neural network. **Planner and Memory open as large windows** like the
  model page, with their cards side by side.
- **Confirmations in the chat:** a request for approval now appears as a card below the last message (title, command,
  reason, Cancel/Run; Enter/Esc and "yes"/"no" by voice as before; mail fields editable in the card) instead of a
  dialog over the whole page. The sidebar shows the product name **Orbwise**.
- **Think menu follows the model:** levels (Brief/Normal/Thorough) only for models with real levels (gpt-oss), plain
  on/off for the others, greyed out for models that cannot think – read from the chat template or Ollama's
  capabilities. "On" no longer invents a level or a token budget.
- **One setting for all windows:** the server keeps *Think* and the auto mode and sends them to every window (phone
  and PC no longer overwrite each other silently); Telegram and routines use the same values.
- **Calmer interface:** one scale for font sizes, corner radii and colours; normal capitalisation instead of
  ALL-CAPS buttons and tags; SVG icons instead of emoji; less glow and shorter help texts; monospace only for code,
  paths and numbers.
- **Brave tile shows Brave's numbers:** instead of Orbwise's own request count, the tile shows the usage Brave reports
  (used / limit / left / reset) on plans with a monthly quota; on credit plans – where Brave reports no usage and has
  no balance API – it links to the Brave dashboard. `orbwise doctor` says the same.
- **Thoughts in the chat:** in thinking mode the reasoning now streams directly into Orbwise's answer and collapses
  as soon as the model answers or calls a tool ("Thoughts · 12 s"), instead of a bubble next to the orb with zoom.
- **Tidier model page:** a *Performance* section (prompt speed, find the fastest setting) follows the context window;
  KV cache, manual batch size and speculative decoding moved under a collapsed *Advanced* section (only for
  llama.cpp models where they apply), and the explanations show one sentence with **More** for the rest.
- **Code structure:** `agent.py` is split into focused parts – `agent_compact.py` (making room, summarising),
  `agent_tools.py` (which tools go along), `agent_safety.py` (approvals, foreign content, leak guard) and
  `agent_speed.py` (prompt speed, prewarming); the model endpoints moved from `server.py` into `api_models.py`, with one helper for "restart the
  loaded model with a new option" instead of four copies; unused constants removed.
- **state.json is written safely:** all model profiles and settings go through one module that writes atomically
  (temporary file + rename) under a lock – a crash while saving can no longer leave a half-written file, and two
  changes at the same time (a download finishing while you change a setting) no longer overwrite each other.
- **Fewer full re-reads in big windows:** from 32k on all tools go along from the start (if they take ≤ 25 % of the
  budget and < 60 s to read) instead of growing mid-chat, which re-read the whole chat; the step-limit summary keeps
  the tool list as well.
- **Auto mode after foreign content:** after a web page, e-mail, PDF or image, reading tools (web search,
  `fetch_url`, reading and listing files, recall, calendar/notes/Home Assistant/Portainer lookups) no longer ask –
  only actions that change or start something do; the data-leak guard still checks what goes out.

### Removed
- **Piper speech output:** replaced by Pocket TTS – the Piper voice catalogue, voice uploads, `voice.tts_voice` /
  `voice.tts_length_scale` and the `piper-tts` dependency are gone. Downloaded Piper voices in
  `~/.local/share/orbwise/voices/` are deleted on the first start. Without Pocket TTS the browser speaks.
- **Strata engine:** the experimental Strata integration for Qwen3.8-Flash-Next is gone again – the dense
  Qwen3.8-27B on llama.cpp answered better, and loading froze AMD desktops. On the first start Orbwise removes Strata
  profiles from `state.json`, stops a running Strata server and deletes the model (`~/models/strata`) and the engine it
  installed (`~/.local/share/strata`).
- **Bonsai setup:** `orbwise model add bonsai`/`bonsai-kompakt`, the PrismML fork with its own launcher and the
  `BONSAI_*` settings are gone; GGUF models from Hugging Face run on Orbwise's own llama.cpp. Bonsai profiles are
  removed on the first start; `~/bonsai` stays and can be deleted by hand. The prompt-cache options
  (`--ctx-checkpoints`, `--cache-ram`, `--cache-idle-slots`) still apply to every llama-server Orbwise starts.
- **Ollama → llama.cpp conversion** ("Reload with llama.cpp" for old `hf.co/…` Ollama models): such models simply stay
  Ollama models; new Hugging Face downloads always run on llama.cpp.

### Fixed
- **Auto mode as root:** when Orbwise runs as root, *Read + edit files* and *Auto* no longer approve system changes as
  "without root" – they ask, and `orbwise doctor` warns.
- **Cache numbers for one-token requests:** llama-server sometimes omits the generation speed when only one token is
  generated (warm-up, self-test); the prompt counts then came from `usage`, which includes cached tokens, so a
  cache hit looked like a full re-read. The prompt counts now always come from the timings, and the self-test
  also judges the cache by time.
- **Prompt cache for hybrid models:** they can only reuse an earlier prompt through checkpoints; Orbwise now
  starts its llama-server with `--ctx-checkpoints 32`, a RAM prompt cache (`--cache-ram`, 15 % of RAM, ≤ 4 GB) and
  `--cache-idle-slots` – only what the installed llama-server knows. Much less re-reading after hidden results, a
  summary, Telegram or a chat switch.
- **Leaner Paperless packages:** with many correspondents/types/tags only the matching ones are listed (Paperless'
  suggestions, the current ones, names found in the text – up to 15) instead of up to 3×150, so a package fits in one
  result even at 8k.
- **No detour via curl:** `run_shell` refuses commands aimed at a configured Paperless, Trilium, Home Assistant or
  calendar address and names the right tools instead.
- **Correct KV size for hybrid models:** only attention layers count (`full_attention_interval` or per-layer
  `head_count_kv` from the GGUF) – a hybrid 27B at 64k is ~1.2 GB, not 4.5 GB, and no longer flagged as too big.
- **Paperless: no more duplicate names** – if a similar correspondent, document type or tag exists ("Möbelhaus
  Mustermann GmbH" vs. "Möbelhaus Mustermann", another spelling, singular/plural), that one is used instead of
  creating a new one; the confirmation already shows "Möbelhaus Mustermann (existing, instead of …)". Tags are not
  matched by their beginning ("Steuer 2025" stays its own tag), and when several existing names fit equally, nothing
  is chosen automatically.
- **Context in two stages – below 16k and from 16k** (`orbwise/context_plan.py`), as close to Claude Code as a local
  model allows:
  - **Lean mode below 16k** (e.g. 8k on an 8 GB card): only 9 core tools up front, everything else by keyword or
    `load_tools` (which now lists exactly what is missing); big groups (Paperless, mail, calendar, system, notes,
    packages) bring their changing part only when the request sounds like it; "yes, do it" loads what the model just
    proposed. The selection only changes when something new is needed and is then repacked within ~35 % of the
    budget. Tool results, memories, facts, the answer reserve, thinking and the summary scale with the window. A new
    chat with every integration starts at ~2.3k instead of ~4.8k tokens.
  - **Old tool results are hidden before anything is summarised** (both stages, like Claude Code's microcompact):
    each becomes a short placeholder with its start and the file that holds it completely; long arguments of old calls
    are shortened. No model call is needed. In a simulated task with 24 big files this cut the summaries from 23 to 4
    (8k) and from 6 to 1 (16k).
  - **The summary no longer sits in the instructions** but in the note of the first message after it, and from 16k the
    tool selection is kept – instructions, facts and tools stay in the model server's cache across a compaction.
    Lean mode writes a short summary (4 sections); Coding mode from 16k attaches the current content of the files
    worked on last.
  - Paperless, mail, Obsidian and Trilium respect the window too (section by section), and any result that is still
    too long is cut with the full text saved in `~/.cache/orbwise/outputs/` (now the last 100).
  - The CONTEXT tile shows the stage and how many results are hidden, the activity panel shows "made room" and which
    tools were added or dropped, and Settings → Models marks windows below 16k as lean mode.
- **Context in memory and context window in the UI:** a telemetry tile shows the KV cache size and how much of it
  is in VRAM or RAM (exact from the llama-server log, estimated for Ollama) with a recommendation to raise or lower
  the window; Settings → Models → Context window changes it per model (server restart or Ollama reload, remembered
  in state.json, llama-servers via `-c`).
- **Dates worked out instead of guessed:** `date_info` answers weekday, "next Tuesday", "in 3 weeks", calendar week,
  days between two dates and German public holidays (`holiday_region`, e.g. `BW`); reminders, calendar, `recall` and
  routines understand phrases like "next Tuesday 9:00" or "last Friday" directly, and a reminder's confirmation
  names the weekday.
- **Paperless: sorting many documents package by package** – `paperless_review_next` hands out 3 documents of the
  inbox (or of the documents without correspondent/type) at a time, with progress saved in a file; after applying
  Orbwise stops and asks whether to continue, and only one package per message is possible, so it can no longer run
  on endlessly or forget documents. `paperless_review_skip` skips unclear ones.
- **edit_file and a task list:** files are changed by replacing an exact snippet (with clear errors and the changed
  lines as result) instead of rewriting them; multi-step work keeps a task list (`todo_write`) that shows as a
  checklist in the answer and survives every compaction.
- **Tools on demand:** with a small window `load_tools` lists every configured tool group and loads a missing one
  for the next step, so no tool is out of reach when no keyword matched.
- **Parallel tool calls:** calls of one step that need no confirmation run at the same time (not with mail or
  screen content in the same step).
- **Smarter memory:** memories are only shown when they really match the question
  (`memory.retrieval_min_similarity`), and `remember` replaces an outdated version of a fact instead of keeping
  both.
- **Thinking levels** in the *Think* menu: off, brief (~500 tokens of reasoning), normal (~2,000) and thorough.
  gpt-oss gets real `low`/`medium`/`high`; other models (Qwen 3 …) get a reasoning budget – a short hint, and
  if the model still thinks too long the step continues without thinking, with its thoughts so far.
- **Context handling like Claude Code** – fast on slow graphics cards, without forgetting:
  - Between two compactions the prompt only grows at the end: date/time, memories and the approved plan are frozen
    into the note in front of each question, facts and tool groups are a snapshot. llama-server and Ollama therefore
    only read what is new – no more re-reading the whole chat after an answer, `remember`, a new topic or a Telegram
    message. Later questions get fewer and only new memories; Coding mode adds none by itself (`recall` on demand).
  - Only when the window is nearly full (16k: ~91 %, with thinking earlier), the model writes one structured summary
    (request, facts, files and commands, errors and fixes, decisions, all user messages, open points, current work,
    next step) from the cached prompt; the chat continues with the summary, the current question and the last step,
    and a running task carries on by itself. Right after an answer this happens while you read
    (`memory.compact_idle`). Everything stays in the chat (a divider with the summary), the journal and the search
    index, which can bring compacted details back. `/compact [focus]` or a click on the CONTEXT tile compacts by hand.
  - Orbwise pre-reads the chat in the background after Telegram, routines, daily summaries and chat, mode or model
    switches, and when you start typing or recording.
  - Big tool output is limited at the source: `read_file` reads page by page (`offset`/`limit`), long shell, log and
    web output keeps start and end and saves the full text in `~/.cache/orbwise/outputs/` for the model to read on.
  - `orbwise doctor` points out a llama-server with several slots (`-np 1` keeps one cache).
  - Leaner start: instructions for Paperless, mail, calendar, notes, smart home and system tools are only in the
    prompt together with their tools, tool descriptions lost internal details and "Optional:" prefixes, the NAS
    search only exists with a configured NAS, the Telegram tool loads on demand. A new chat with every integration
    starts with ~30 % less context (~3.8k instead of ~5.5k tokens with a small window; ~4.7k with the new
    edit_file, task list and load_tools).
- **Tools and Coding mode** (switch top left): Coding loads only files, shell, web and memory tools (≈ 2k instead of
  ≈ 10k tokens of tool descriptions), uses a developer prompt, has no voice (no read-aloud, push-to-talk or wake word)
  and a wider chat. Separate chat histories per mode, a project folder per coding chat (working directory for shell
  and relative paths), and optionally its own model per mode (remembered when you pick one in that mode).
- **Auto mode as a drop-down** next to *Think*: *Off*, *Read only* (default), **Read + edit files** and **Auto**
  (everything without root – `python`, `make`, `git commit`, `pip --user` … – runs without asking; deleting, sudo,
  shutting down, sending over the network, start-up files and credentials still ask). *Read + edit files* – also
  creates, writes, copies and moves files in your own home without asking (no root, no deleting, no hidden files,
  launchers or credentials; plan mode and untrusted content still ask). Also selectable in Settings → General.
- **Remember the sudo password** for 15 minutes (`tools.sudo_remember_minutes`, checkbox in the password dialog):
  in memory only, only after sudo accepted it, only for requests at the computer – never for Telegram or routines.
  Settings → Status shows how long it is kept and has a *Forget* button.
- **The answer shows what the model is doing** instead of a blinking cursor: a live line with a running timer –
  reading the prompt (how many new tokens, how much is cached, estimated time or real progress with llama-server),
  thinking, writing a tool call (e.g. `write_file` with its size), answering, reloading after image analysis,
  retrying with a trimmed context, summarising the chat or adding tools. Afterwards a small line under the answer
  sums up where the time went (total time, tokens read and cached, tokens written, tok/s – expand it for each step).
  Background work (pre-reading the chat, Telegram, routines) stays in the activity panel. Under the orb, changing
  Short lines match what it is doing ("Consulting the command line …", "Leafing through your documents …").
- **Auto button for read-only commands** (next to *Think*, on by default): many more harmless commands are recognised
  as read-only and run without a confirmation – containers (`docker/podman ps|images|logs`, `kubectl get`), packages
  (`dpkg -l`, `rpm -q`, `apt list`, `flatpak list`, `pip list`, `ollama list`), network (`nmcli … show/status`,
  `resolvectl status`, `tailscale status`), git (`branch`, `remote -v`, `stash list` …), archives (list only), desktop
  (`wmctrl -l`, `swaymsg -t get_*`, `gsettings get`) and more. Subcommands and options that change something keep
  asking. Switched off, every shell command asks. The rules live in code and add nothing to the prompt.
- **Start screen shows what is loading:** connection, memory, language model (server start and preloading the Ollama
  model into memory, with progress), speech recognition, voice, wake word, Telegram and the last chat – live, with a
  progress bar; Orbwise starts by itself once everything is loaded (or start early, the rest keeps loading and the orb
  shows "loading model"; it switches to "ready" as soon as the model is loaded). The first question no longer waits for Ollama to load the model.
- **New, calmer design:** graphite instead of neon, system font, icons and chat bubbles; collapsible sidebar with
  chats, Planner/Memory sheets and a settings page (models, voices, general, status) instead of the top pills; big orb
  with greeting and suggestions on an empty chat that shrinks to a live strip during a conversation; activity panel
  with telemetry opens by itself when a tool runs; send turns into stop while Orbwise works; works on phones.
- **Plan mode** (PLAN button, Telegram `/plan`): Orbwise (thinking only if *Think* is on) only uses read-only tools and
  presents a step-by-step plan to run, change (revised by the AI from your feedback) or discard; a short spoken
  "yes"/"no" decides too; after running a plan, plan mode switches off. The approved plan stays pinned to the request while it runs, so it never drops out of a tight context. Chat Markdown now renders headings and numbered lists.
- **Understand the screen and images:** "What's that error message?" – Orbwise takes a screenshot (spectacle,
  gnome-screenshot, grim, maim, … or `vision.screenshot_command`), asks a local vision model (`vision.model`,
  default `qwen2.5vl:7b`, Ollama or OpenAI-compatible) and answers; also for image files and photos from Telegram.
  Screenshots are deleted afterwards, screen content counts as untrusted (like e-mails), an eye symbol shows at the
  orb, `orbwise doctor` checks the model and the screenshot program.
- The chat list in the sidebar stayed empty after starting Orbwise until *New chat* was clicked.
- The context tile showed a moving limit (e.g. "9k/8k", later "11k/9k"): it divided an estimate by a budget that
  changed with the thinking reserve and the learned token estimate. It now shows real tokens (from the model server
  when known) against the fixed context window of the model; reserve and the compaction point are in the tooltip.
- **Long tasks no longer die at a full context window** (e.g. "16k of 16k – increase the window" and the work was
  gone): Orbwise compacts the context and carries on (see *Context handling* above). If the server still refuses,
  finished steps are kept and "continue" picks up there. Thinking keeps more room free; clearer error message.
- A message with many tool calls showed a wall of `run_shell` chips; now only the current call is shown, with a
  "+N earlier" link that opens the activity panel.
- Installer, `bootstrap.sh` and all links point to the renamed repository `ressjo/orbwise-linux-agent` (they pointed to
  a non-existent `ressjo/orbwise`, so fresh installs failed at `git clone`).

## [0.1.0] – 2026-09-28

First public release.

### Assistant
- Local LLM via **Ollama** (Qwen 3 recommended) or any **OpenAI-compatible server** (llama.cpp `llama-server`,
  e.g. Bonsai 27B); switchable **model profiles**, Orbwise can start/stop the model server itself.
- Native tool calling with a **confirmation step** for anything that changes the system, a blocklist for
  destructive commands and root access through a **password field in the dashboard** (`sudo -A`).
- **Thinking mode** button: the model's reasoning is shown live inside the orb.
- Step limit with loop detection and a "continue" summary instead of a hard stop.
- German and English (`language: de|en`) – prompt, voice, speech recognition, UI and CLI.

### Voice
- Wake word (openWakeWord, pre-trained model), push-to-talk, faster-whisper speech recognition.
- Piper text-to-speech with installable German and English voices and an optional voice effect.
- Voices are managed in the menu of the **VOICE** pill (like the models): select, preview, delete, add from the
  catalogue, plus the voice effect – the separate VOICE tab is gone. "+ ADD VOICE" offers every official Piper
  voice of the language (catalogue cached for a day, search field, grouped by region, download size); own Piper
  voices (e.g. from Hugging Face) can be uploaded there (.onnx + .onnx.json, file dialog or drag & drop). The space bar no longer starts push-to-talk
  while typing in any input field (e.g. the planner).
- Commands are not read aloud: a confirmation only asks "Do you want to run the following command?" (the command is
  shown in the dialog), and command-like inline code in answers is skipped when speaking.

### Memory
- Persistent memory as readable Markdown files (daily journal, daily summaries, facts) plus a hybrid
  full-text/embedding index – no context-window overflow.
- **Chat history**: several chats, continue old ones, star them, delete them completely (including memory).
- Context budget follows the model's real context window; long tool results are trimmed instead of failing.
- The search index repairs itself when damaged ("database disk image is malformed"): the full-text index is rebuilt,
  a broken file is set aside and refilled from the Markdown memory files in the background; deleting chats never
  fails because of it, `orbwise reindex` works on a broken file and `orbwise doctor` checks the index.
- Cache-friendly prompts: time and retrieved memories are placed in front of the new message instead of the system
  prompt, so llama.cpp/Ollama reuse their prompt cache; old long tool results are aged to excerpts, condensing starts
  at ~85 % of the budget, and the token estimate calibrates itself from the server's real counts.

### Tools
- System: updates, install/remove/search packages (**pacman/AUR and apt**), system info, shell commands.
- System & network: processes, systemd services and logs, network info, ping, open ports, port check,
  disk usage and clean-up, power (shutdown, reboot, suspend, lock).
- Files & apps: find and open files (also on a NAS), read/write text files, launch applications, websites.
- Web search (Brave Search API, your own SearXNG or ddgs) and page fetching, weather (Open-Meteo), reminders
  and timers, a morning briefing with selectable items and order (weather, events and deadlines of the next
  days, Paperless inbox, news, updates, storage) – configurable in the config or the dashboard's PLANNER tab.
- Integrations: **Home Assistant**, **Paperless-ngx** (search, ask, open documents; suggest and apply
  correspondent, type, tags, title and date – also for many documents at once, after one confirmation),
  **Obsidian** vaults, **Trilium** notes and a **CalDAV/iCloud** calendar.
- **Routines**: tasks run automatically at set times (daily, weekdays or once), e.g. a web search every morning –
  created by voice or in the new **PLANNER** tab (which also holds reminders and the briefing settings); each
  routine writes into its own chat, confirmations are asked in the dashboard or declined when nobody is there.
- **Telegram bot** (optional): chat with Orbwise from the phone (text or voice messages, own "📱 Telegram" chat),
  every reminder is also sent to the phone, actions that need confirmation get ✅/❌ buttons; only your own chat ID
  is served, no open port needed (long polling). Files in both directions: PDFs, documents and photos sent to the
  bot are saved (and can go straight into Paperless), and Orbwise can send local files or Paperless documents to the
  phone (never keys or password stores). `/stop` (or "stop") from the phone cancels what is running – there and on
  the PC. The bot token is kept out of logs, error messages and the dashboard; once `telegram.chat_id` is set,
  messages from other chats are ignored silently.
- **Secret files are protected**: `read_file`, sending to the phone and uploading to Paperless refuse SSH/GPG keys,
  password stores, browser logins, cloud credentials and Orbwise's own config (also through symlinks); shell
  commands that read such files, `printenv`/`env`, token variables or Wi-Fi passwords (`nmcli -s`) need confirmation.
- Orbwise refuses to listen on a non-local address unless `allow_remote: true` is set (the dashboard has no login).
- Confirmation reasons are shown in English when `language: en`.
- README: notice that Orbwise was built with AI help, extended disclaimer, complete feature list, new screenshots
  (`scripts/screenshots.mjs` regenerates them); `config.example.yaml` now lists every option (secrets left empty).
- **E-mail** via IMAP – **Proton Mail through the Proton Mail Bridge** or any other mailbox: list unread mails,
  search, read (without marking as read), ask about a mail, archive/move/label/trash and PDF attachments to
  Paperless after confirmation, unread mails in the briefing. Mail content is passed to the model as untrusted
  data; after reading a mail, all further actions in that request need confirmation. Optional **sending**
  (`mail.send_enabled`, SMTP – Proton Bridge defaults): Orbwise drafts mails and replies, a dialog shows To, Cc,
  Subject and Text as editable fields and only a click on SEND sends; replies keep the thread.
- Small context windows get only the tool groups that match the request; `tools.disabled` switches tools off.

### Web UI
- Animated neural-network orb, live telemetry (tokens/s, context, GPU, VRAM, RAM, power), activity log,
  memory browser, voice settings – optimised for smooth rendering in Firefox.
- Orb: start-up sequence (rings assemble, network ignites), shock-wave impulses on state changes (wake word, answer,
  tool, error), the voice shapes the main ring while speaking/listening, particles flow in/out, and satellites on
  the ring show which tool or routine is running (larger, visible for at least 1.5 s; a tool call no longer ends the
  thinking zoom); the side panel is narrower, the orb wider.
  Satellites live on their own layer that does not zoom, so in thinking mode they circle the thought view at full
  brightness; a light beam shoots from the core to each tool and the result flows back (green ok, red error).
  While thinking, impulses run from the core outwards through the network – faster with every token, calmer when
  the stream stalls. A thin context ring shows how full the context is (orange from 85 %, flashes when condensed).
  Actions get symbols: a terminal for shell/packages/system tools, a cloud for web search, an envelope for mail and a
  document with a scan bar for Paperless, with light dots flowing
  from the core into the symbol; memory actions make the neurons in the core glow gold instead. HUD details: message glide-in, panel corners light up on
  activity and a copy button on code blocks – all within the same frame budget.
- The status returns to "ready" as soon as the answer is complete (condensing runs silently afterwards), after the
  model has loaded or failed to load, and after reconnecting – no more stuck "thinking". The dashboard switches to
  "ready" by itself when the answer is complete, a cancelled transcription no longer blocks the microphone, and the
  browser always revalidates the UI files. The page loads its scripts with a content version, so after an update the
  browser can no longer mix new and cached old files (which hid tools in chat, activity and orb).

### Installation
- Installer for Arch-based and Debian/Ubuntu-based systems that asks for the language, the GPU (NVIDIA/AMD/CPU,
  pre-selected from detection, ROCm override for RX 6600/6700/7600) and the model from a VRAM-aware preset list.
- Add models later with `orbwise model add` or **+ ADD MODEL** in the web UI (download progress, fit marks); running
  downloads can be cancelled in the model menu, and added models (including Bonsai) can be deleted there with 🗑 –
  the model files are removed and the freed size is shown.
- **Bonsai 2 27B** is set up automatically when chosen in the installer or with `orbwise model add bonsai`
  (Bonsai-demo checkout, llama.cpp binaries, model, GPU-specific server profile). On NVIDIA the CUDA runtime
  libraries are fetched automatically when the system has none.
- Web search via the official **Brave Search API** (key asked for by the installer) – no scraping of result
  pages and no bot blocking; SearXNG and ddgs remain as alternatives.
- `orbwise doctor`, `orbwise update`.

### Project
- MIT license, security policy, disclaimer and an overview of third-party components and their licenses.
