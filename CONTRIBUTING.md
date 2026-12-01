# Contributing

Thanks for helping improve B.U.T.L.E.R. Contributions are welcome for the
assistant, documentation, translations, accessibility, and Linux support.

## Development setup

Use Python 3.10 or newer. The app's basic local mode uses only the standard
library; the desktop interface also needs Tkinter. From the repository root:

```sh
./run.sh
```

For development, install pytest in a virtual environment and run the existing
suite from `jarvis_prototype`:

```sh
python -m pip install -r requirements-dev.txt
cd jarvis_prototype
python -m pytest
```

Please include the Linux distribution, Python version, desktop session (X11 or
Wayland), and relevant error output when reporting platform-specific problems.
Remove personal data, API keys, and other secrets from logs and examples.

## Pull requests

- Keep changes focused and explain the user-facing effect.
- Preserve offline behavior and make network use explicit.
- Keep optional integrations optional; the base assistant should not need cloud
  credentials.
- Update the README when setup requirements or supported behavior changes.
- Never include account data, local settings, API keys, or private screenshots.
- Submit original or appropriately licensed contributions and preserve third-party
  attribution and license notices.
- For security-sensitive changes, include the threat addressed and tests or other
  evidence of the mitigation; do not make unsupported standards-compliance claims.

By contributing, you agree that your contribution is provided under the
project's MIT License.

## License and attribution

Contributions to this repository are accepted under the MIT License. Keep
copyright and license notices intact when copying or adapting code, and retain
third-party notices for any separately licensed material. This repository does
not currently include a separate contributor agreement.
