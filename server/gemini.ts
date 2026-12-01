import { GoogleGenAI, Type, GenerateContentResponse } from '@google/genai';

const GEMINI_MODEL = 'gemini-4-hydrogen';

function getClient(): GoogleGenAI {
  const apiKey = (process.env.GEMINI_API_KEY || '').trim();
  if (!apiKey) {
    throw new Error('GEMINI_API_KEY is not configured on the server.');
  }
  return new GoogleGenAI({
    apiKey,
    httpOptions: {
      headers: {
        'User-Agent': 'aistudio-build',
      },
    },
  });
}

export function isGeminiConfigured(): boolean {
  return Boolean((process.env.GEMINI_API_KEY || '').trim());
}

export interface GeminiMessage {
  role: 'user' | 'model';
  parts: Array<{ text: string }>;
}

export interface GroundingSource {
  title: string;
  uri: string;
}

function extractSources(resp: GenerateContentResponse): GroundingSource[] {
  const chunks = resp.candidates?.[0]?.groundingMetadata?.groundingChunks;
  if (!Array.isArray(chunks)) return [];
  const results: GroundingSource[] = [];
  for (const chunk of chunks) {
    const web = (chunk as { web?: { uri?: string; title?: string } }).web;
    if (web?.uri) {
      results.push({
        uri: web.uri,
        title: (web.title || web.uri).trim(),
      });
    }
  }
  return results;
}

export async function generateButlerReply(params: {
  systemInstruction: string;
  history: Array<{ role: 'user' | 'assistant'; content: string }>;
  userPrompt: string;
  useSearchGrounding?: boolean;
}): Promise<{ text: string; sources: GroundingSource[] }> {
  const ai = getClient();
  const contents: GeminiMessage[] = params.history.map((m) => ({
    role: m.role === 'assistant' ? 'model' : 'user',
    parts: [{ text: m.content }],
  }));
  contents.push({ role: 'user', parts: [{ text: params.userPrompt }] });

  const response: GenerateContentResponse = await ai.models.generateContent({
    model: GEMINI_MODEL,
    contents,
    config: {
      systemInstruction: params.systemInstruction,
      ...(params.useSearchGrounding ? { tools: [{ googleSearch: {} }] } : {}),
    },
  });

  const text = (response.text ?? '').trim();
  if (!text) {
    throw new Error('Gemini returned an empty response.');
  }
  return { text, sources: extractSources(response) };
}

export async function* streamButlerReply(params: {
  systemInstruction: string;
  history: Array<{ role: 'user' | 'assistant'; content: string }>;
  userPrompt: string;
  useSearchGrounding?: boolean;
}): AsyncGenerator<{ chunk?: string; sources?: GroundingSource[] }> {
  const ai = getClient();
  const contents: GeminiMessage[] = params.history.map((m) => ({
    role: m.role === 'assistant' ? 'model' : 'user',
    parts: [{ text: m.content }],
  }));
  contents.push({ role: 'user', parts: [{ text: params.userPrompt }] });

  const stream = await ai.models.generateContentStream({
    model: GEMINI_MODEL,
    contents,
    config: {
      systemInstruction: params.systemInstruction,
      ...(params.useSearchGrounding ? { tools: [{ googleSearch: {} }] } : {}),
    },
  });

  const seenUris = new Set<string>();
  const allSources: GroundingSource[] = [];

  for await (const chunk of stream) {
    const c = chunk as GenerateContentResponse;
    for (const src of extractSources(c)) {
      if (!seenUris.has(src.uri)) {
        seenUris.add(src.uri);
        allSources.push(src);
      }
    }
    if (c.text) {
      yield { chunk: c.text };
    }
  }

  if (allSources.length > 0) {
    yield { sources: allSources };
  }
}

export interface SecurityFinding {
  title: string;
  severity: 'critical' | 'high' | 'medium' | 'low' | 'info';
  detail: string;
  remediation: string;
}

export interface SecurityTriageReport {
  summary: string;
  overallSeverity: 'critical' | 'high' | 'medium' | 'low' | 'info';
  findings: SecurityFinding[];
  nextSteps: string[];
  mitreTechniques: string[];
  iso27001Controls: string[];
  iso27003Guidance: string;
}

export async function analyzeSecurityArtifact(params: {
  kind: 'code_review' | 'suricata_eve' | 'host_audit' | 'threat_text' | 'iso_gap';
  content: string;
  language?: string;
}): Promise<SecurityTriageReport> {
  const ai = getClient();
  const kindContext =
    params.kind === 'code_review'
      ? 'Perform a static defensive security and correctness code review without executing the code. Identify concrete vulnerabilities, insecure patterns, line references if visible, safe fixes, and relevant ISO/IEC 27001 Annex A controls (such as A.8.28 Secure coding, A.5.17 Authentication information, A.8.24 Cryptography).'
      : params.kind === 'suricata_eve'
        ? 'Analyze these Suricata EVE JSONL network telemetry events and IOC matches for defensive SOC triage. Summarize suspicious traffic patterns, affected hosts/protocols, containment steps, MITRE ATT&CK techniques, and applicable ISO/IEC 27001 controls (such as A.5.7, A.8.15, A.8.16, A.8.20).'
        : params.kind === 'host_audit'
          ? 'Analyze these read-only Linux host baseline security checks and OS/SSH configuration findings. Provide prioritized, safe Linux hardening commands, verification steps, and map each issue to ISO/IEC 27001:2022 Annex A controls and ISO/IEC 27003 Clause 8 operational guidance.'
          : params.kind === 'iso_gap'
            ? 'Analyze this ISO/IEC 27001:2022 & ISO/IEC 27003:2017 compliance snapshot. Build a prioritized Risk Treatment Plan (ISO 27003 Clause 6.1.3) and operational remediation steps (ISO 27003 Clause 8 & 9) addressing open gaps and review items.'
            : 'Analyze this suspicious message, log snippet, or security scenario for defensive triage, social engineering indicators, safe verification/remediation, and relevant ISO/IEC 27001 & 27003 controls.';

  const response = await ai.models.generateContent({
    model: GEMINI_MODEL,
    contents: `${kindContext}\n\nArtifact:\n${params.content.slice(0, 14000)}`,
    config: {
      systemInstruction:
        'You are B.U.T.L.E.R., a defensive cybersecurity & ISMS compliance analyst aligned with ISO/IEC 27001:2022 and ISO/IEC 27003:2017. Focus strictly on defense, detection, hardening, governance, and authorized remediation. Never provide exploit payloads or attack instructions. Respond in the requested JSON schema.',
      responseMimeType: 'application/json',
      responseSchema: {
        type: Type.OBJECT,
        properties: {
          summary: {
            type: Type.STRING,
            description: 'Concise 2-3 sentence executive summary of the defensive assessment.',
          },
          overallSeverity: {
            type: Type.STRING,
            description: 'One of: critical, high, medium, low, info.',
          },
          findings: {
            type: Type.ARRAY,
            items: {
              type: Type.OBJECT,
              properties: {
                title: { type: Type.STRING },
                severity: { type: Type.STRING },
                detail: { type: Type.STRING },
                remediation: { type: Type.STRING },
              },
              required: ['title', 'severity', 'detail', 'remediation'],
            },
          },
          nextSteps: {
            type: Type.ARRAY,
            items: { type: Type.STRING },
          },
          mitreTechniques: {
            type: Type.ARRAY,
            items: { type: Type.STRING },
            description: 'Relevant MITRE ATT&CK technique IDs and names if applicable (e.g. T1071 Application Layer Protocol).',
          },
          iso27001Controls: {
            type: Type.ARRAY,
            items: { type: Type.STRING },
            description: 'Applicable ISO/IEC 27001:2022 clauses or Annex A controls (e.g. A.8.28 Secure coding, A.8.15 Logging).',
          },
          iso27003Guidance: {
            type: Type.STRING,
            description: 'Concise ISO/IEC 27003:2017 ISMS implementation and evidence guidance for remediating these findings.',
          },
        },
        required: [
          'summary',
          'overallSeverity',
          'findings',
          'nextSteps',
          'mitreTechniques',
          'iso27001Controls',
          'iso27003Guidance',
        ],
      },
    },
  });

  const raw = (response.text ?? '').trim();
  if (!raw) {
    throw new Error('Gemini returned an empty security triage report.');
  }
  return JSON.parse(raw) as SecurityTriageReport;
}
