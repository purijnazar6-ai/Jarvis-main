# Security roadmap

This is a forward-looking engineering plan for B.U.T.L.E.R., informed by
ISO/IEC 27002:2022 information-security controls and the ISO/IEC 27033 network
security series. It is not a statement of current conformity, an audit, or a
certification. No certification date or compliance guarantee is implied.

The ISO standards are copyrighted publications. This roadmap describes project
work in our own words; it does not reproduce or replace the standards. A formal
assessment would require access to the applicable official editions and a defined
organizational scope.

## Current scope

B.U.T.L.E.R. is a local-first desktop application, not a hosted security-management
service. Its security boundary depends on the device, operating-system account,
optional local inference service, installed dependencies, and any third-party
services the operator enables. The organization or person distributing or
operating a modified deployment must assess its own environment and obligations.

## Planned work

Work will be prioritized by risk, available maintainers, and release scope. A
roadmap item is not complete until implementation evidence and appropriate tests
are recorded.

### 1. Establish an open and reviewable baseline

- Keep all original project-authored source, scripts, documentation, and bundled
  project assets under the repository MIT License, unless a file states a
  different compatible license.
- Preserve third-party license notices; document optional dependencies, models,
  and services separately rather than implying they are covered by the project
  license.
- Maintain a component inventory and generate a Software Bill of Materials (SBOM)
  for release builds; review dependency updates and license changes.
- Keep secrets, local databases, logs, screenshots, and user data out of source
  control. Review release artifacts for accidental personal data and credentials.
- Document a private vulnerability-reporting route controlled by project
  maintainers before inviting security reports; publish triage and coordinated
  disclosure expectations when that route is established.

### 2. Apply security controls informed by ISO/IEC 27002

- Maintain a scoped asset and data inventory, data-flow descriptions, and
  threat/risk assessments for account storage, local files, desktop boundaries,
  optional AI integrations, and release/update workflows.
- Review access control, least privilege, authentication, session handling, and
  account recovery. Test file permissions and error handling across supported
  operating systems.
- Review cryptographic choices and secret handling, including provider keys,
  password hashing, backups, and deletion limits. Document residual risks where
  local files are not encrypted.
- Define secure development practices: peer review, automated tests, dependency
  and static checks where practical, controlled releases, and a record of
  security-relevant changes.
- Establish operational guidance for logging, vulnerability handling, incident
  response, backup and recovery, and supported-version maintenance.

### 3. Apply network security design informed by ISO/IEC 27033

- Map network trust boundaries and data flows for AI providers, speech services,
  web search, weather, local inference, proxies, and browser hand-off.
- Keep network access explicit and feature-scoped; default to local processing
  where feasible, validate destinations, protect credentials, and use secure
  transport for external services.
- Review proxy behavior, redirect handling, DNS and loopback assumptions, error
  paths, and firewall guidance. Add tests for blocked destinations and unexpected
  network responses.
- Document a secure deployment profile and identify the additional controls
  required if the application is wrapped by a server, remote desktop, or managed
  organizational service.

### 4. Verify and report progress

- Maintain a risk register and a control-to-evidence mapping for the chosen
  release scope without copying proprietary standard text.
- Track planned, in-progress, completed, and accepted-risk items with owners and
  review dates when project governance is established.
- Perform a gap assessment before making any claim about alignment or
  certification. Independent assessment, organizational processes, and evidence
  may be necessary; code changes alone cannot certify an organization.

## Status

This document records future direction only. Work described above is not
implemented merely because it appears here. Until a documented assessment says
otherwise, describe the project as an open-source application with security
features and planned standards-informed improvements—not as ISO/IEC 27002- or
ISO/IEC 27033-compliant or certified.
