# B.U.T.L.E.R. Vanilla Edition 1.00

Open-source local-first assistant, distributed under the [MIT License](LICENSE).
Original project-authored source, scripts, documentation, and bundled project
assets are covered by that license unless a file says otherwise. Optional
third-party packages, models, and online services retain their own licenses and
terms; see [NOTICE.md](NOTICE.md).

**GNU/Linux · Cybersecurity · Open Source — the B.U.T.L.E.R. way.**

B.U.T.L.E.R. is built around open systems, defensive cybersecurity, and user
control. Linux is the primary environment; other platforms and integrations may
have different levels of support.

See [CONTRIBUTING.md](CONTRIBUTING.md) for development and contribution guidance.
See [PRIVACY.md](PRIVACY.md) for the application privacy policy and optional network
services.
See [SECURITY_ROADMAP.md](SECURITY_ROADMAP.md) for planned security improvements
informed by ISO/IEC 27002 and ISO/IEC 27033. This is not a certification claim.

See [ANNOUNCEMENT.md](ANNOUNCEMENT.md) for the release announcement draft.

Account system (register / login) plus a modular voice and text assistant, in one package.

## Quick start

On Linux or macOS, run B.U.T.L.E.R. from the repository root:

```sh
./run.sh
```

Use `./run.sh --version` to identify the build or `./run.sh --debug` to print
safe startup diagnostics while saving them to the local log. Debug mode records
the Python/platform and selected launch mode, but not prompts or passwords.

The launcher creates `jarvis_prototype/.venv` and opens the local desktop
assistant. On a desktop Linux session it opens the GUI; on a headless Linux server
it starts the terminal assistant. The offline core uses Python's standard library
and needs no account, API key, or pip download. Python 3.10+ is required. See
[Linux setup](#linux-setup) for Tkinter and optional feature packages.

To add B.U.T.L.E.R. to the Linux application menu, run `./install-linux-desktop.sh`.
Then open it from the menu and pin it to your taskbar or dock using your desktop's
usual **Add to Favorites** or **Pin** action. The launcher points to this checkout,
so keep the repository in place.

For AI answers and live web search, configure an Anthropic API key and launch
with `./run.sh --online`:

```sh
export ANTHROPIC_API_KEY="your-key"
./run.sh --online
```

The desktop app also has a **Switch to online / Switch to offline** control.
Enabling online mode asks for confirmation because prompts can be sent to
Anthropic and API use may incur charges. Switching offline takes effect
immediately. **Settings** offers ten themes, including Sakura, SOC Blue, Terminal,
Red Team, Graphite, and Arctic, with a palette preview before applying.

Settings also let you choose the assistant language (including Japanese) and search browser, configure
an optional HTTP/HTTPS proxy for direct AI/weather connections, select Tor
Browser for opened search pages, and disable local system metric sampling.
Tor Browser selection affects only pages B.U.T.L.E.R. opens; it does not route API or
weather traffic through Tor. The Security tab provides the existing read-only
local check and defensive learning guides. Feedback is saved locally and is not
sent automatically.

B.U.T.L.E.R. also supports explicit personal memory (`remember that …`, `what do you
remember about me`, `forget everything`), work profiles including Gaming, code review,
a daily briefing, and a visible focus timer with pause, resume, reset, and
15/25/45/60-minute presets. The Gaming profile helps with game discovery,
troubleshooting, graphics settings, accessibility, and system requirements.
Saved memories stay local unless **Include my saved
memories in online AI chats** is enabled. Code review sends pasted code to the
configured AI only in online mode and does not execute it. OCR runs locally with
Tesseract (`sudo apt install tesseract-ocr` on Debian or Ubuntu); use **Export OCR
text** to save the latest result. **Save AI reply** opens an editor so you can
trim a useful answer to a local memory. Deleting an account also removes its
saved memory.

The Operations panel can export the visible conversation to a local text file or
start a new one. Starting a new conversation clears the current in-memory AI
context on this computer; it does not retract prompts already sent to an online
provider or remove saved memories. Focus sessions support 15, 25, 45, and 60-minute
presets. In chat, `Ctrl+L` focuses the message field and `Ctrl+Enter` sends.

**Open a file safely** reads UTF-8 text and source files, images (local Tesseract
OCR), PDFs (optional `pdftotext`), and DOCX/ODT documents. It does not execute
selected files. Offline mode shows a local preview; online analysis asks before
sending extracted text to Anthropic. Extraction is limited to 10 MB per file;
offline previews show up to 12,000 characters and online analysis sends up to
3,500 characters. Other binary and media formats need a suitable
text extractor and are not uploaded automatically.

Online mode sends your prompts to Anthropic and may use paid API credits. B.U.T.L.E.R.
includes cited URLs in web-grounded answers and asks you to assess the publishers
and confirm important claims. A citation is not a guarantee that a source is
trustworthy. Built-in commands such as calculator, timers, notes, date/time,
system status, and computer specs also work in this mode.

To open the account-based desktop app instead, use `cd jarvis_prototype &&
python3 -m butler`. For terminal use, run `cd jarvis_prototype && python3 -m
butler --cli` (account-based) or `python3 -m butler --local` (offline/local).

## Run
    cd jarvis_prototype
    python3 -m butler

This opens the desktop interface for registration, sign-in, account recovery, and
chatting with B.U.T.L.E.R. After signing in, changing the language updates both the
interface and assistant and saves the choice to your account. To use the text-only
terminal interface instead, run `python3 -m butler --cli`.
For a no-account, local-only terminal session, run `python3 -m butler --local`
(optionally with `--lang uk`). Local mode disables cloud AI and internet-based
commands; built-in assistance works on-device.
For the graphical local assistant, run `python3 -m butler --local --gui`, or
launch `./run_butler.sh` from `jarvis_prototype`.

## Linux setup
B.U.T.L.E.R. requires Python 3.10 or newer. From the repository directory, create and
activate a virtual environment, then install the project requirements:

```sh
cd jarvis_prototype
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m butler
```

The base app has no third-party Python runtime dependencies. Install Python 3.10+
and the Tk bindings for the same Python version to use its GUI:

```sh
# Debian, Ubuntu, Linux Mint, Pop!_OS
sudo apt install python3 python3-venv python3-tk

# Fedora
sudo dnf install python3 python3-tkinter

# Arch Linux, EndeavourOS, Manjaro
sudo pacman -S python tk
```

On openSUSE, install Python 3 and the Tk package matching its version (for
example, `python311-tk` for Python 3.11; names vary by release). On a headless
Linux host, `./run.sh` starts the terminal assistant without Tkinter. If the
display is configured but unreachable, it falls back to the terminal. X11 and
Wayland sessions are supported through system Tk.

OCR is optional. Install Tesseract from your distribution, for example
`sudo apt install tesseract-ocr` on Debian/Ubuntu, `sudo dnf install tesseract`
on Fedora, or `sudo pacman -S tesseract` on Arch.

Voice mode is optional. Install PortAudio development headers and a local speech
engine for fallback playback before the Python add-ons:

```sh
# Debian/Ubuntu
sudo apt install portaudio19-dev python3-dev espeak-ng

# Fedora
sudo dnf install portaudio-devel python3-devel espeak-ng

# Arch Linux
sudo pacman -S portaudio espeak-ng

python -m pip install -r ../requirements-voice.txt
```

Voice recognition needs an internet connection and sends audio to Google's speech
recognition service by default. Desktop microphone buttons are push-to-talk and do
not require a wake word; CLI voice commands start with "Butler", "Jarvis", or
"Джарвіс". Wake words are matched only at the beginning of a transcript. Saying
"stop" or "cancel" (or a Ukrainian equivalent) cancels that captured command.
In the desktop chat, speech output is opt-in via the **Speech output** button.
Settings → Voice uses Edge TTS by default, with natural English and Ukrainian
voices selected automatically from the assistant language. Install the optional
voice packages with `python -m pip install -r requirements-voice.txt`. Edge TTS
requires an internet connection and sends reply text to Microsoft; if the service
or playback dependencies are unavailable, B.U.T.L.E.R. falls back to local
pyttsx3. You can also select ElevenLabs for multilingual speech; its API key is
stored locally with owner-only permissions, while reply text is sent to
ElevenLabs and may use account quota. Both providers can be previewed, and rate
and volume are adjustable. System CPU/RAM details are optional:

```sh
python -m pip install -r ../requirements-metrics.txt
```

To enable AI replies, set `ANTHROPIC_API_KEY` in the shell before starting B.U.T.L.E.R.
Keep the key out of source files and shell command history.

## Security gateway GUI demo
The tagged security gateway demo has a separate desktop window with buttons for
each allowed action. The buttons only authorize demo requests; no lights, music,
weather service, or system actions are actually triggered. On Debian or Ubuntu,
install Tkinter if needed:

```sh
sudo apt install python3-tk
python3 "Security mode/prot"
```

In VS Code, run the **Run Security Gateway GUI** task. The B.U.T.L.E.R. assistant itself
continues to run in the terminal.

## Optional features
- Voice mode: install system PortAudio and a speech engine, then install
  `requirements-voice.txt`; say "Butler, what time is it".
- Optional offline AI: run an Ollama-compatible local inference engine (including
  OpenJarvis's Ollama engine), download a model, then set
  `BUTLER_LOCAL_MODEL=qwen2.5:3b` before launching `./run.sh --local`.
  The default endpoint is `http://127.0.0.1:11434`; optionally set
  `BUTLER_LOCAL_AI_URL` to another loopback endpoint. The adapter rejects remote
  hosts, proxies, and redirects, and sends no local-model prompts to Anthropic.
  No OpenJarvis Python package is required.
- Optional CPU/RAM percentages in text system status: install
  `requirements-metrics.txt`.
- The desktop chat includes a local PC monitor for CPU load and temperature,
  GPU temperature, memory, disk usage, and network rates. Linux temperatures
  appear when the kernel exposes readable sensors; unavailable readings show
  `N/A`. Monitoring stays on this computer and adds no package dependencies.
- B.U.T.L.E.R. supports English, Ukrainian, Spanish, French, German, Italian, Portuguese,
  Polish, Turkish, Arabic, and Japanese. Select the language in Settings or pass
  `--lang ja` or the locale tag `--lang ja-JP` at startup. Japanese built-in commands include time, date, timers,
  focus sessions, notes, unit conversion, search, weather, memory, game help, and
  PC/GPU specifications. Built-in
  calculator, date/time, notes, search, weather, and help commands recognize common
  phrases in these languages. AI replies follow the selected language. Voice
  recognition uses that language's locale. Speech output is off until enabled in
  the chat; Edge TTS selects a natural matching English or Ukrainian voice, sends
  reply text to Microsoft, and falls back to local pyttsx3 when needed. Voice
  recognition requires internet and sends audio to Google's speech-recognition
  service.
- More offline commands: `convert 5 km to mi` (also mass and temperature units),
  and `random number between 1 and 10`.
- Function calling: in online mode, the AI can call a small allowlisted set of
  local tools for arithmetic and local date/time. These tools do not run shell
  commands or modify files. `analyze: ...` asks for structured text analysis;
  code review remains available separately and does not execute submitted code.
- Local RAG: add private reference text with
  `knowledge add Project notes: your reference text`, then ask
  `knowledge search query` or simply ask a related question online. Knowledge
  is stored per account on this device. Matching excerpts are only included in
  online AI prompts when **Allow relevant local knowledge in online AI chats**
  is enabled in Settings → Permissions.
- MCP/API: start `python -m butler --mcp` inside `jarvis_prototype` to expose
  read-only `calculate` and `current_datetime` tools over MCP stdio for a
  locally configured MCP client. The online assistant uses Anthropic's Messages
  API and supports bounded function calls. Debug mode logs request metadata and
  tool names, never prompt contents, API keys, or tool arguments.

  Example MCP client configuration (replace paths with your checkout):

  ```json
  {
    "mcpServers": {
      "butler-local": {
        "command": "/path/to/Jarvis-main/jarvis_prototype/.venv/bin/python",
        "args": ["-m", "butler", "--mcp"],
        "cwd": "/path/to/Jarvis-main/jarvis_prototype"
      }
    }
  }
  ```
- AI answers for anything not covered by a skill: B.U.T.L.E.R. uses Anthropic's Messages
  API with Python's standard library (no AI SDK installation needed). Set
  `ANTHROPIC_API_KEY` in your environment before launching B.U.T.L.E.R.; optionally set
  `BUTLER_MODEL` (default `claude-sonnet-5-5`). The key requires an Anthropic account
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
new Git commits by `.gitignore`. If any were committed before adding these rules,
they must also be removed from Git tracking; `.gitignore` cannot erase past commits
or data already pushed to a remote.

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
    python -m pip install -r requirements-dev.txt
    python -m pytest
