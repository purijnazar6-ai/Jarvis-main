import { readdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { askAi } from './ai.js';
import { findUserByUid, getOrCreatePreferences } from './store.js';
import type { SessionState } from './store.js';
import { t } from './i18n.js';
import { detectAiTaskMode, tryCoreLocalSkill } from './legacySkills.js';
import type { SkillContext, SkillPlugin, SkillResponse } from './skillTypes.js';

export { detectAiTaskMode };

const PLUGINS_DIR = fileURLToPath(new URL('./skills/plugins/', import.meta.url));
let pluginsPromise: Promise<SkillPlugin[]> | undefined;

async function loadPlugins(): Promise<SkillPlugin[]> {
  const entries = await readdir(PLUGINS_DIR, { withFileTypes: true });
  const pluginFiles = entries
    .filter((entry) => entry.isFile() && /\.(?:[cm]?js|ts)$/.test(entry.name) && !entry.name.endsWith('.d.ts'))
    .map((entry) => entry.name)
    .sort();

  const plugins = await Promise.all(
    pluginFiles.map(async (fileName) => {
      const moduleUrl = pathToFileURL(path.join(PLUGINS_DIR, fileName)).href;
      const loaded = (await import(moduleUrl)) as { default?: unknown };
      const plugin = loaded.default as Partial<SkillPlugin> | undefined;
      if (
        !plugin ||
        typeof plugin.name !== 'string' ||
        typeof plugin.canHandle !== 'function' ||
        typeof plugin.handle !== 'function'
      ) {
        throw new Error(`Invalid skill plugin "${fileName}": expected a default SkillPlugin export.`);
      }
      return plugin as SkillPlugin;
    }),
  );

  return plugins.sort(
    (left, right) => (left.priority ?? 100) - (right.priority ?? 100) || left.name.localeCompare(right.name),
  );
}

function getPlugins(): Promise<SkillPlugin[]> {
  pluginsPromise ??= loadPlugins().catch((error: unknown) => {
    pluginsPromise = undefined;
    throw error;
  });
  return pluginsPromise;
}

export async function tryLocalSkill(rawText: string, session: SessionState): Promise<SkillResponse | null> {
  const text = rawText.trim();
  const user = findUserByUid(session.uid);
  const preferences = getOrCreatePreferences(session.uid);
  const context: SkillContext = {
    session,
    language: preferences.language || user?.lang || 'en',
  };

  if (text && !preferences.recent_commands.some((command) => command.toLowerCase() === text.toLowerCase())) {
    preferences.recent_commands = [text, ...preferences.recent_commands].slice(0, 10);
  }

  for (const plugin of await getPlugins()) {
    if (!plugin.canHandle(text, context)) continue;
    const response = await plugin.handle(text, context);
    if (response) return response;
  }

  return null;
}

export async function handleAssistantInput(rawText: string, session: SessionState): Promise<SkillResponse> {
  const local = await tryLocalSkill(rawText, session);
  if (local) return local;

  const preferences = getOrCreatePreferences(session.uid);
  const user = findUserByUid(session.uid);
  const language = preferences.language || user?.lang || 'en';

  if (session.offline) {
    return { reply: t(language, 'offline_unknown') };
  }

  const { taskMode, prompt } = detectAiTaskMode(rawText);
  const response = await askAi(prompt, session, taskMode);
  return { reply: response.reply, sources: response.sources };
}
