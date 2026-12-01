# B.U.T.L.E.R. Vanilla Edition 1.00

Open-source software under the [MIT License](../LICENSE). See the root
[contribution guide](../CONTRIBUTING.md) to help improve it.

Account system (register / login) plus a modular voice and text assistant, in one package.

## Run
    python -m butler

This opens the desktop interface for registration, sign-in, account recovery, and
chatting with B.U.T.L.E.R. After signing in, changing the language updates both the
interface and assistant and saves the choice to your account. To use the text-only
terminal interface, run `python -m butler --cli`.
For a no-account, local-only terminal session, run `python -m butler --local`
(or select a built-in language with `--lang uk`). Local mode disables cloud AI,
online search, weather, and opening websites; built-in commands run on-device.
Add `--online` to `--local` to allow internet commands and AI web search. Set
`ANTHROPIC_API_KEY` first, or enter a key in the first-run setup dialog; prompts go to Anthropic and API use may incur charges.
Web-grounded AI replies include source URLs and ask you to evaluate their trustworthiness.
For the local desktop interface, run `python -m butler --local --gui`, or launch
`./run_butler.sh` from this folder. Pass a language code to the script, e.g.
`./run_butler.sh --lang uk`. The previous `run_jarvis.sh` launcher remains
available for compatibility.

The GUI uses Tkinter from the system Python. Linux desktop sessions can use X11
or Wayland when the matching Tk package is installed; headless Linux machines can
use terminal mode.

### Linux packages

Install Python 3.10+ and Tkinter with your distribution's package manager:

```sh
# Debian/Ubuntu/Mint/Pop!_OS
sudo apt install python3 python3-venv python3-tk

# Fedora
sudo dnf install python3 python3-tkinter

# Arch/Manjaro/EndeavourOS
sudo pacman -S python tk
```

For openSUSE, install the Tk package matching your Python version (for example,
`python311-tk` for Python 3.11; names vary by release). Run `./run.sh` from the
repository root to prepare the environment; on headless Linux it starts terminal
mode without Tkinter, and falls back to terminal if the configured display is
unreachable.

## Optional features
- Interface themes: choose from Dark, Light, Ocean, Forest, SOC Blue, Terminal,
  Red Team, Graphite, Arctic, and Sakura. Settings previews each palette before applying.
- Languages: Japanese is available in the assistant language selector and supports
  common local commands such as time, date, timers, search, weather, and PC status.
- Security workbench: quick actions open a read-only host check, code review, and
  OCR. The host check does not scan networks or replace a full security audit.
- Personal memory: ask B.U.T.L.E.R. to `remember that ...`, `what do you remember about me`, or `forget everything`. Memories are stored locally. They are sent with online AI prompts only if enabled in Settings → Permissions.
- Local RAG: use `knowledge add Title: reference text` to save local reference material, `knowledge search query` to retrieve excerpts offline, `knowledge list` to see titles, and `clear knowledge` to erase it. Matching excerpts are sent to online AI only when explicitly enabled in Settings → Permissions.
- Function calling and analysis: online AI can call bounded local arithmetic and date/time functions; `analyze: ...` requests structured text analysis, while code review treats code as text and never executes it.
- MCP/API: `python -m butler --mcp` starts a read-only stdio MCP server exposing `calculate` and `current_datetime`. The online assistant continues to use Anthropic's Messages API; `--debug` logs request metadata and tool names without recording prompts, credentials, or tool arguments.
- Work profiles: choose General, Developer, Writer, Researcher, Student,
  Cybersecurity learner, or Gaming. Gaming helps with game discovery, supported
  platform checks, graphics settings, accessibility, and troubleshooting. Ask
  `gaming pc specs` to show CPU, GPU, memory, and storage detected locally. On
  Linux, the full adapter name appears when `lspci` is installed; otherwise the
  local monitor reports the GPU vendor when available.
- Code review: use the **Review code** tool to paste a snippet. Online mode sends it to Anthropic for review; B.U.T.L.E.R. inspects the code as text and does not execute it.
- OCR: use **Read image text (OCR)** to extract text locally. Install Tesseract using your distribution's package manager.
- Automations: `daily briefing` combines date/time and local system status; `focus session` starts a 25-minute timer (or specify minutes).
- Optional offline AI: run an Ollama-compatible local inference engine (including
  OpenJarvis's Ollama engine), download a model, and set
  `BUTLER_LOCAL_MODEL=qwen2.5:3b` before starting `python -m butler --local`.
  The default endpoint is `http://127.0.0.1:11434`; optionally set
  `BUTLER_LOCAL_AI_URL` to another loopback endpoint. Remote hosts, proxies, and
  redirects are rejected, and prompts stay with the local model. This adapter uses
  Python's standard library; the OpenJarvis SDK itself is not imported.
- Voice mode: install PortAudio development headers and a local speech engine for
  fallback playback, then `python -m pip install -r ../requirements-voice.txt`.
  The desktop chat and
  local desktop mode both provide push-to-talk microphone buttons; wake words are
  optional there. In CLI voice mode, start commands with "Butler", "Jarvis", or
  "Джарвіс". A wake word is recognized only at the beginning of a transcript;
  "stop" or "cancel" (and Ukrainian equivalents) cancels the captured command.
  By default, voice recognition sends audio to Google's online service. For local
  recognition, install Vosk with `python -m pip install vosk`, download a model
  compatible with your language from the official Vosk model catalog, and set
  `BUTLER_STT=vosk` and `BUTLER_VOSK_MODEL=/path/to/model-directory` before launch.
  The model must already be unpacked locally; B.U.T.L.E.R. does not download or
  extract models. Vosk recognition stays on-device.
- Optional CPU/RAM percentages in text system status:
  `python -m pip install -r ../requirements-metrics.txt`.
- The desktop chat includes a local PC monitor for CPU load and temperature,
  GPU temperature, memory, disk usage, and network rates. Linux temperatures
  appear when the kernel exposes readable sensors; unavailable readings show
  `N/A`. Monitoring stays on this computer and adds no package dependencies.
- Ask `computer specs` or `характеристики комп'ютера` for the detected OS
  (including Kali Linux), architecture, processor, logical core count, RAM, and
  disk capacity.
- Start the built-in defensive cybersecurity course with `cybersecurity course`.
  Open a lesson with `cybersecurity lesson 1` and answer its short quiz with
  `cybersecurity quiz 1 b`. The eight lessons cover security fundamentals, threat
  modeling, account and device protection, network basics, logs, incident response,
  privacy, and safe practice. Course progress is not stored.
- In local mode, `security check` reports a small set of read-only Linux kernel
  settings, whether B.U.T.L.E.R. is running as root, and whether local credential,
  key, memory, and knowledge storage has owner-only permissions. It does not modify
  the host, scan networks, or check updates, firewall rules, installed software,
  or vulnerabilities. `security checklist` gives general hardening reminders;
  `Kali lab` outlines an isolated VM setup.
- `os security` shows local OS and runtime details; `ssh security` checks whether
  the SSH client is available and reports permissions for common local SSH files.
  It does not connect to a server or inspect remote SSH settings. `ip info
  192.168.1.10/24` explains an IPv4/IPv6 address, distinguishes RFC 1918/ULA
  addresses from special-use ranges, and reports subnet details without contacting
  the address. Classifications are informational, not reachability tests. These
  commands are read-only and make no configuration changes.
- Local mode does not require an account or AI provider. Notes stay on the
  device. The regular account-based interface remains available separately.
- B.U.T.L.E.R. supports English, Ukrainian, Spanish, French, German, Italian, Portuguese,
  Polish, Turkish, Arabic, and Japanese. Select the language code at startup.
  Japanese supports common time, date, timer, focus, search, weather, memory,
  notes, conversions, and computer-status commands. The Gaming profile is also
  labeled in Japanese. AI replies follow the selected language. Voice
  recognition uses that language's locale. Speech output is off until enabled in
  the chat. The local desktop Settings → Voice page uses Edge TTS by default and
  selects natural English or Ukrainian voices based on the assistant language.
  Edge TTS requires internet and sends reply text to Microsoft; if Edge TTS or
  playback is unavailable, output falls back to local pyttsx3. Settings also
  offers ElevenLabs, which requires an API key and internet access; the key is
  stored locally with owner-only permissions, while reply text is sent to
  ElevenLabs and may use your account quota. Both providers support voice preview,
  rate, and volume controls.
  Voice recognition requires internet and sends audio to Google's
  speech-recognition service.
- More offline commands: `convert 5 km to mi` (also mass and temperature units),
  and `random number between 1 and 10`.
- AI answers for anything not covered by a skill: B.U.T.L.E.R. uses Anthropic's Messages
  API with Python's standard library (no AI SDK installation needed). Set
  `ANTHROPIC_API_KEY` in your environment before launching B.U.T.L.E.R., or enter it
  in the desktop app's first-run setup or Settings. Locally saved keys are stored in
  `anthropic_api_key` under the data directory with owner-only permissions on POSIX.
  Optionally set `BUTLER_MODEL` (default `claude-sonnet-5-5`). The key requires an Anthropic account
  and API access, and requests require an internet connection. API usage may incur
  charges. B.U.T.L.E.R. limits each prompt to 4,000 characters and keeps at most 20
  conversation messages locally/in each request. It sends your name and conversation
  to Anthropic, never your password or saved profile details. Don't put API keys in
  source code or commit them.

## Data
Stored in `./data` (change with `BUTLER_HOME`; legacy `JARVIS_HOME` is also accepted): `users.json` (scrypt-hashed passwords),
`deleted_accounts.json` (minimal credential hashes for one-time account recovery),
`notes/<user-id>.txt`, `butler.log`. Files containing credentials are restricted to
the current user on supported operating systems.

These local data files, environment files, and Python cache files are excluded from
new Git commits by the repository `.gitignore`. If any were committed before adding
these rules, they must also be removed from Git tracking; `.gitignore` cannot erase
past commits or data already pushed to a remote.

Three wrong login passwords delete the account and its notes. The login screen warns
after the second failure. Choose **Resurrect deleted account** to restore an account
once with its original username and password; profile details must be entered again.
Three wrong recovery passwords permanently disable recovery. After a successful
resurrection, deleting the account again is permanent.

## Add a skill
In `jarvis/assistant/skills.py`:

    @skill(r"^tell me a joke$")
    def joke(match, session):
        return "There are 10 kinds of people..."

Return `None` to let the next skill (or the AI) handle the phrase.

## Tests
From the repository root, install the development dependency and run the suite:

```sh
python -m pip install -r requirements-dev.txt
cd jarvis_prototype
python -m pytest
```
