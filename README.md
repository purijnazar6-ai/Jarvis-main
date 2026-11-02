# Jarvis

Account system (register / login) plus a modular voice and text assistant, in one package.

## Run
    cd jarvis_prototype
    python3 -m jarvis

This opens the desktop interface for registration, sign-in, account recovery, and
chatting with Jarvis. After signing in, changing the language updates both the
interface and assistant and saves the choice to your account. To use the text-only
terminal interface instead, run `python3 -m jarvis --cli`.

## Linux setup
Jarvis requires Python 3.10 or newer. From the repository directory, create and
activate a virtual environment, then install the project requirements:

```sh
cd jarvis_prototype
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m jarvis
```

On Debian or Ubuntu, install `python3`, `python3-venv`, and `python3-pip` first if
they are not already available:

```sh
sudo apt update
sudo apt install python3 python3-venv python3-pip
```

Jarvis works in text mode without optional packages. For voice mode on Debian or
Ubuntu, install PortAudio and a speech engine before installing the Python extras:

```sh
sudo apt install portaudio19-dev python3-dev espeak-ng
python -m pip install pyttsx3 SpeechRecognition pyaudio
```

The desktop interface uses Python's built-in Tkinter. On Debian or Ubuntu, install
it with `sudo apt install python3-tk` if `import tkinter` is unavailable.

Voice recognition needs an internet connection and sends audio to Google's speech
recognition service. Speech output depends on the voices installed on your system;
install additional language voices through your Linux distribution if a preferred
voice is unavailable. System CPU/RAM details are optional:

```sh
python -m pip install psutil
```

To enable AI replies, set `ANTHROPIC_API_KEY` in the shell before starting Jarvis.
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

In VS Code, run the **Run Security Gateway GUI** task. The Jarvis assistant itself
continues to run in the terminal.

## Optional features
- Voice mode: `pip install pyttsx3 SpeechRecognition pyaudio`, say "Jarvis, what time is it".
- System status with CPU/RAM: `pip install psutil`.
- Jarvis supports English, Ukrainian, Spanish, French, German, Italian, Portuguese,
  Polish, Turkish, and Arabic. Select the language code at startup. Built-in
  calculator, date/time, notes, search, weather, and help commands recognize common
  phrases in these languages. AI replies follow the selected language. Voice
  recognition uses that language's locale; speech output selects a matching
  installed system voice when available. Voice recognition requires internet and
  sends audio to Google's speech-recognition service.
- More offline commands: `convert 5 km to mi` (also mass and temperature units),
  and `random number between 1 and 10`.
- AI answers for anything not covered by a skill: Jarvis uses Anthropic's Messages
  API with Python's standard library (no AI SDK installation needed). Set
  `ANTHROPIC_API_KEY` in your environment before launching Jarvis; optionally set
  `JARVIS_MODEL` (default `claude-sonnet-5-5`). The key requires an Anthropic account
  and API access, and requests require an internet connection. API usage may incur
  charges. Jarvis sends your name and conversation to Anthropic, never your password
  or saved profile details. Don't put API keys in source code or commit them.

## Data
Stored in `./data` (change with `JARVIS_HOME`): `users.json` (scrypt-hashed passwords),
`deleted_accounts.json` (minimal credential hashes for one-time account recovery),
`notes/<user-id>.txt`, `jarvis.log`. Files containing credentials are restricted to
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
    pip install pytest && pytest
