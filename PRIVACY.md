# B.U.T.L.E.R. Privacy Policy

**Effective date:** 1 December 2026
**Scope:** The B.U.T.L.E.R. desktop application in this repository. A distributor,
operator, or person who modifies or hosts the software may have different practices
and is responsible for providing any additional notices required for their use.

## 1. Privacy management approach

This notice describes the application's data practices using privacy information
management principles informed by ISO/IEC 27701 and information-security principles
associated with ISO/IEC 27001. It is a project privacy notice, not an audit report,
certification, or claim of conformity with either standard. It is not legal advice.
The project’s future security work is outlined in
[SECURITY_ROADMAP.md](SECURITY_ROADMAP.md); it is planning, not evidence of
implementation or certification.

B.U.T.L.E.R. is designed to run locally. In the standard local configuration, there
is no project-operated account server, central conversation store, or automatic
upload of feedback. The person or organization that installs and configures the app
controls the local data directory. This statement may not describe a repackaged,
modified, or remotely hosted version.

## 2. Information the application may handle

Depending on features used, information may include:

- **Local account and profile:** username, age, location, IP address and port entered
  during registration, interface language, and profile fields such as display name,
  nickname, biography, avatar path, and profile date. Passwords are stored as salted
  scrypt hashes, not as plaintext passwords. Deleted-account recovery data can retain
  a username and password hash until recovery is used or disabled.
- **Preferences and activity:** theme, language, assistant personality, work mode,
  recent commands, selected voice settings, optional proxy and network indicators,
  and other preferences.
- **User-saved content:** notes, explicitly saved memories, and local knowledge files
  or content the user chooses to add. These are stored on the device.
- **Conversations and selected files:** messages are held in application memory for
  the current session. The app does not intentionally persist chat history between
  launches. Text extracted from a file selected by the user is processed locally
  before use; it is not uploaded unless the user submits it to an enabled online
  service.
- **Feedback:** feedback text, category, priority, reproduction steps, and timestamp
  are saved locally. If selected, a screenshot is copied into the local feedback
  attachments directory. Optional system details include the app version, operating
  system and release, and Python version. Feedback is not automatically sent to the
  project maintainers.
- **Diagnostics and credentials:** local logs can contain operational events and
  error details. Optional Anthropic and ElevenLabs API keys are stored in local files.
  The keys are not encrypted by the app; on POSIX systems the app restricts their
  file permissions where supported.

The application does not intentionally collect analytics or advertising identifiers.
The operating system, Python packages, model service, network provider, or other
software on the device may have separate logging and data practices.

## 3. When information leaves the device

Network features are optional and depend on the configuration:

- **Offline mode:** commands handled by built-in local features do not require a
  cloud AI provider. If a local model is configured, prompts and relevant conversation
  context are sent to the configured Ollama-compatible service, which the app
  restricts to a loopback address. That service is separate software and may keep its
  own logs or data.
- **Anthropic AI / online mode:** when used, the current prompt and bounded recent
  conversation context are sent to Anthropic's API. The request can include the
  account display name and assistant instructions. Saved memories and local
  knowledge are included only when their respective settings are enabled. Content
  extracted from user-selected files is sent if the user submits that content to
  online AI. Anthropic processes data under its own terms and privacy documentation.
- **ElevenLabs speech:** when enabled, assistant reply text is sent to ElevenLabs to
  generate audio. Its API key is used for the request. ElevenLabs processes this data
  under its own terms and privacy documentation.
- **Voice input and other speech output:** push-to-talk voice recognition uses
  Google's online recognition service by default, which receives the captured audio.
  To keep recognition on-device, configure the Vosk option and provide a local model.
  For speech output, the app may use the online Microsoft Edge TTS service when its
  optional package is installed; assistant reply text is sent to that service. If
  unavailable or not installed, speech output can fall back to the local system
  speech engine.
- **Other network skills:** a user-requested lookup, such as a public IP or weather
  lookup, may send the query or network request to the relevant service. Opening a
  search or web link may disclose the request to the selected browser and website.

Network requests can reveal ordinary connection metadata such as an IP address to
the service receiving the request. Review each provider's terms, privacy notice,
retention practices, and account settings before enabling it. This project does not
control third-party processing or retention.

## 4. Purposes and user choices

Information is used to provide local account and profile functions, remember
preferences explicitly saved by the user, execute requested assistant features,
provide optional AI or speech services, troubleshoot failures, and store feedback
on the user's device. Online AI and online voice services are optional. Some
separately invoked skills (for example, weather lookup, web search, or default
voice recognition) also use network services. Users can choose not to provide
optional profile fields, feedback attachments, system details, or provider
credentials.

## 5. Storage, security, and retention

By default, application data is kept in the `data` directory relative to the
application's working directory. `BUTLER_HOME` or `JARVIS_HOME` can select another
location. Files may include account records, settings, notes, memories, feedback,
attachments, logs, and provider keys. On POSIX systems, the app applies restrictive
permissions to selected data directories and files where supported. This does not
encrypt the data or protect it from a person or process with access to the operating
system account or device.

Data remains until the user removes it or uninstalls/cleans up the relevant data
directory, except for transient conversation state, which is held for the running
session. Feedback and attachments can be reviewed and deleted in the app. Saved
memories can be cleared in the app. Account deletion removes that account's saved
memory and disables recovery credentials, but does not necessarily remove general
preferences, feedback, logs, exported copies, backups, or data held by third-party
services. Logs are not automatically rotated by the application.

For complete local removal, close the application and remove the configured data
directory, after preserving anything the user needs. This permanently deletes local
accounts, settings, notes, memories, feedback, attachments, logs, and locally stored
provider keys in that directory. It does not delete exported files, operating-system
backups, data held by AI or speech providers, or data retained by other software.
Secure erasure depends on the device and storage medium.

## 6. Individual choices and requests

Users can edit profile and preference fields, remove saved provider keys, clear
memories, delete saved feedback and attachments, and delete an account using the
available application controls. Users can also remove the complete local data
directory as described above. For requests concerning a third-party provider, use
that provider's own account and privacy request process.

Because this is locally operated software, the project maintainers normally do not
receive or have access to the data on an installer's device. Questions about a
particular installation should be directed to the organization or person who
distributed or operates it. General project questions may be raised through the
contact channel published with the repository.

## 7. Children and sensitive information

The account flow requires users to be at least 18. Do not enter sensitive personal
information, passwords, financial details, health information, or other confidential
material into prompts, feedback, notes, or files unless you understand where that
content will be processed and have authorization to use the selected service.

## 8. Changes to this notice

This notice may be updated when application behavior changes. The effective date at
the top identifies the current revision. Review the notice again after upgrading or
changing the application's configuration.
