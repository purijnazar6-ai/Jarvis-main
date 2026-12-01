import { tryCoreLocalSkill } from '../../legacySkills.js';
import type { SkillPlugin } from '../../skillTypes.js';

const corePlugin: SkillPlugin = {
  name: 'core-local-skills',
  priority: 1000,
  canHandle: () => true,
  handle: (text, context) => tryCoreLocalSkill(text, context.session),
};

export default corePlugin;
