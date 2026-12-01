"""Read-only IOC matching and Suricata EVE summaries."""
from __future__ import annotations

import ipaddress
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

MAX_EVE_FILE_BYTES = 50 * 1024 * 1024
MAX_EVE_EVENTS = 200_000
MAX_IOCS = 500
_DOMAIN_RE = re.compile(
    r"(?=.{1,253}\Z)[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
    r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*\Z",
)


@dataclass(frozen=True)
class IocMatch:
    indicator: str
    event_type: str
    source: str
    destination: str
    protocol: str
    timestamp: str


@dataclass(frozen=True)
class SuricataSummary:
    events_seen: int
    flow_events: int
    protocols: dict[str, int]
    matches: tuple[IocMatch, ...]


def normalize_ioc(value: str) -> str:
    """Validate and normalize an IPv4/IPv6 address or a DNS hostname."""
    candidate = value.strip().rstrip(".")
    if not candidate or len(candidate) > 253:
        raise ValueError("Enter an IP address or a DNS hostname.")
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        if not _DOMAIN_RE.fullmatch(candidate):
            raise ValueError("IOC must be a valid IP address or DNS hostname.")
        return candidate.encode("idna").decode("ascii").lower()


def normalize_iocs(values: object) -> list[str]:
    if not isinstance(values, list):
        return []
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        if not isinstance(value, str):
            continue
        try:
            indicator = normalize_ioc(value)
        except ValueError:
            continue
        if indicator not in seen:
            result.append(indicator)
            seen.add(indicator)
        if len(result) >= MAX_IOCS:
            break
    return result


def _domain_matches(candidate: str, indicator: str) -> bool:
    candidate = candidate.rstrip(".").lower()
    return candidate == indicator or candidate.endswith("." + indicator)


def _indicator_for_event(event: dict, indicators: tuple[str, ...]) -> str | None:
    candidates: list[str] = []
    for key in ("src_ip", "dest_ip"):
        value = event.get(key)
        if isinstance(value, str):
            candidates.append(value)
    dns = event.get("dns")
    if isinstance(dns, dict):
        rrname = dns.get("rrname")
        if isinstance(rrname, str):
            candidates.append(rrname)
        answers = dns.get("answers", ())
        if isinstance(answers, list):
            for answer in answers:
                if isinstance(answer, dict):
                    answer_value = answer.get("rrname")
                    if isinstance(answer_value, str):
                        candidates.append(answer_value)
    http = event.get("http")
    if isinstance(http, dict) and isinstance(http.get("hostname"), str):
        candidates.append(http["hostname"])
    tls = event.get("tls")
    if isinstance(tls, dict) and isinstance(tls.get("sni"), str):
        candidates.append(tls["sni"])

    for candidate in candidates:
        try:
            normalized = normalize_ioc(candidate)
        except ValueError:
            continue
        for indicator in indicators:
            if normalized == indicator or _domain_matches(normalized, indicator):
                return indicator
    return None


def analyze_suricata_eve(path: Path, iocs: list[str]) -> SuricataSummary:
    """Read bounded Suricata EVE JSONL data and match events against local IOCs."""
    try:
        file_size = path.stat().st_size
    except OSError as exc:
        raise OSError(f"Cannot read Suricata EVE file: {exc}") from exc
    if file_size > MAX_EVE_FILE_BYTES:
        raise ValueError(f"EVE log exceeds the {MAX_EVE_FILE_BYTES // (1024 * 1024)} MB safety limit.")

    indicators = tuple(normalize_iocs(iocs))
    protocols: Counter[str] = Counter()
    matches: list[IocMatch] = []
    events_seen = flow_events = 0
    try:
        with path.open(encoding="utf-8") as event_file:
            for line_number, line in enumerate(event_file, start=1):
                if line_number > MAX_EVE_EVENTS:
                    raise ValueError(f"EVE log exceeds the {MAX_EVE_EVENTS:,} event safety limit.")
                if not line.strip():
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSON on EVE log line {line_number}.") from exc
                if not isinstance(event, dict):
                    continue
                events_seen += 1
                event_type = str(event.get("event_type", "unknown"))
                if event_type == "flow":
                    flow_events += 1
                    flow = event.get("flow")
                    if isinstance(flow, dict):
                        protocol = str(flow.get("proto") or event.get("proto") or "unknown").upper()
                    else:
                        protocol = str(event.get("proto") or "unknown").upper()
                    protocols[protocol] += 1
                indicator = _indicator_for_event(event, indicators) if indicators else None
                if indicator:
                    matches.append(IocMatch(
                        indicator=indicator,
                        event_type=event_type,
                        source=str(event.get("src_ip") or "—"),
                        destination=str(event.get("dest_ip") or "—"),
                        protocol=str(event.get("proto") or "—").upper(),
                        timestamp=str(event.get("timestamp") or "—"),
                    ))
    except UnicodeDecodeError as exc:
        raise ValueError("EVE log must be UTF-8 encoded JSON Lines.") from exc
    except OSError as exc:
        raise OSError(f"Cannot read Suricata EVE file: {exc}") from exc

    return SuricataSummary(
        events_seen=events_seen,
        flow_events=flow_events,
        protocols=dict(protocols),
        matches=tuple(matches),
    )
