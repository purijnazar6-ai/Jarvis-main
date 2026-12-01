import type { SessionState } from './store.js';

export interface SkillResponse {
  reply: string;
  openUrl?: string;
  timer?: { seconds: number; label: string; kind: 'timer' | 'focus' };
  sources?: Array<{ title: string; uri: string }>;
}

export interface SkillContext {
  session: SessionState;
  language: string;
}

export interface SkillPlugin {
  name: string;
  priority?: number;
  canHandle(text: string, context: SkillContext): boolean;
  handle(text: string, context: SkillContext): SkillResponse | null | Promise<SkillResponse | null>;
}
