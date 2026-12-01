# B.U.T.L.E.R. Vanilla Edition

Open-source, local-first defensive cybersecurity workbench, distributed under the [MIT License](LICENSE). See [NOTICE.md](NOTICE.md) for third-party open-source attributions and ISO standards notices.

## Features

- **Offline Mode (Deterministic & Local)**:
  - Host hardening baseline audit (privileges, ASLR, ptrace, dmesg, `/etc/shadow` & SSH key permissions)
  - Secret & credential leak scanner, static rule-based code scanner, and password entropy auditor
  - IP/CIDR inspector, TCP/UDP port security lookup (`port 22`), SHA-256/SHA-512/Base64/Hex helpers
  - Suricata EVE JSONL IOC parser with local top-talker insights
  - Local IDF-ranked Knowledge Base (RAG) and 9-lesson Defensive Cybersecurity Course
- **ISO/IEC 27001:2022 & ISO/IEC 27003:2017**:
  - 21 control rules across Clauses 4–10 and Annex A (`A.5`–`A.8`) mapped to live host checks
  - Per-control compliance tracking, evidence notes, Statement of Applicability (`.md`) export, and a 7-clause ISO/IEC 27003 implementation guide
- **Online Mode (Gemini AI)**:
  - Server-side streaming assistant via `@google/genai` with optional Google Search grounding and source citations
  - Structured security triage (`code_review`, `suricata_eve`, `host_audit`, `threat_text`, `iso_gap`) mapped to MITRE ATT&CK and ISO/IEC 27001/27003

## KISS Engineering Rules

This project follows the **KISS (Keep It Simple, Stupid)** principle:

1. **Minimal Dependencies**: Zero-bloat standard Node.js (`crypto`, `os`, `fs`) and React + Express without redundant state managers or ORMs.
2. **Single-Responsibility Modules**: Domain logic lives in small, focused server modules (`security.ts`, `isoStandards.ts`, `skills.ts`, `ai.ts`, `gemini.ts`, `store.ts`) and shared client primitives (`src/api.ts`, `src/components/TriageReportView.tsx`).
3. **Offline-First Safety**: Security inspection, parsing, and compliance scoring run deterministically without network access or executing untrusted code/files.

## Quick Start

```sh
npm install
npm run dev
```

Choose how to run B.U.T.L.E.R.:

- **Website:** `./run-site.sh` (or `./run.sh`) starts the web app at `http://localhost:3000`.
- **Desktop app (Linux/BSD):** `./run-app.sh` opens the same app in a Chromium app window in fullscreen, with a fresh temporary browser profile. A graphical session and Chromium are required; set `BUTLER_BROWSER` if its executable has a different name. The Linux desktop-menu installer is `./install-linux-desktop.sh`.

The website and desktop launchers use POSIX shell and support Linux and BSD hosts with Node.js 20+, npm, and the project dependencies installed (the launch scripts install dependencies on first run). On BSD, install Node.js/npm and, for the desktop variant, Chromium using your system's package manager. The desktop app's local server binds to `127.0.0.1`; Docker deployments continue to bind to the configured container host. System monitoring uses portable CPU, memory, disk, and uptime APIs; network rates and hardware temperatures may be unavailable outside Linux. Security checks run portable user/SSH checks on BSD and clearly mark Linux-specific kernel/container checks as unassessed.

Set `GEMINI_API_KEY` in `.env` (server-side only; never expose secrets in client code) to enable Online Gemini AI mode and structured triage.

## Reminders

Set reminders in chat or by voice, for example `remind me in 10 minutes to take a break` or `remind me at 18:30 to buy bread`. Ukrainian commands are supported too: `нагадай через 10 хвилин зателефонувати` or `нагадай о 18:30 купити хліб`. Use `show reminders` to list pending reminders and `cancel reminder <ID>` to cancel one. Reminders are stored locally under the app data directory (`$XDG_DATA_HOME/butler`, or `~/.local/share/butler` by default; override it with `BUTLER_DATA_DIR`) with private file permissions. The app must be running to show a reminder when it becomes due; overdue reminders are delivered the next time the app is open. Desktop notifications are used only if the browser has already granted notification permission.

## Adding a Skill Plugin

Local assistant skills are loaded from `server/skills/plugins/`. Add a `.ts` or `.js` module that default-exports a `SkillPlugin` from `server/skillTypes.ts`:

```ts
import type { SkillPlugin } from '../../skillTypes.js';

const exampleSkill: SkillPlugin = {
  name: 'example',
  priority: 50,
  canHandle: (text) => /^hello$/i.test(text.trim()),
  handle: () => ({ reply: 'Hello!' }),
};

export default exampleSkill;
```

Plugins run in ascending priority order; the built-in local skills are the final fallback. Keep `canHandle` specific and return `null` from `handle` if the plugin cannot produce a response. Invalid plugin modules or load errors are surfaced rather than silently ignored.

## Scripts

- `npm run dev` — Start Express + Vite dev server on port `3000`
- `npm run build` — Build frontend bundle with Vite
- `npm run lint` — Run TypeScript type checks (`tsc --noEmit`)
- `npm start` — Run production server (`server.ts`)

## License

MIT License — see [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md).
