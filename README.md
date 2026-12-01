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

Set `GEMINI_API_KEY` in `.env` (server-side only; never expose secrets in client code) to enable Online Gemini AI mode and structured triage.

## Scripts

- `npm run dev` — Start Express + Vite dev server on port `3000`
- `npm run build` — Build frontend bundle with Vite
- `npm run lint` — Run TypeScript type checks (`tsc --noEmit`)
- `npm start` — Run production server (`server.ts`)

## License

MIT License — see [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md).
