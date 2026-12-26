/**
 * Path of Diablo Filter Assistant — Host half.
 *
 * Skill-only bundle: the payload is the skill directory in
 * `skills/pod-loot-filter/` (SKILL.md + references/examples/tools). The
 * loader does not auto-scan package skill directories, so `apply` registers
 * the skill with the `skills` service from this package's own files.
 *
 * @module @local/dsh-pod-filter-assistant
 */

import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

export const name = 'pod-filter-assistant'

/** No activation dependencies beyond the skills registry injected below. */
export const inject = ['skills']

const HERE = dirname(fileURLToPath(import.meta.url))
const SKILL_DIR = join(HERE, 'skills', 'pod-loot-filter')
const SKILL_FILE = join(SKILL_DIR, 'SKILL.md')

/**
 * Minimal frontmatter reader: `name:` and `description:` from the leading
 * `---` block. Sufficient for the single SKILL.md this bundle ships.
 * @param {string} text - Full SKILL.md contents.
 * @returns {{ name: string, description: string }}
 */
function frontmatter(text) {
  const m = /^---\r?\n([\s\S]*?)\r?\n---/.exec(text)
  if (!m) throw new Error('SKILL.md missing frontmatter')
  const get = key => {
    const km = new RegExp(`^${key}:\\s*(.*)$`, 'm').exec(m[1])
    return km ? km[1].trim() : ''
  }
  return { name: get('name'), description: get('description') }
}

/**
 * Register the bundled skill so it appears in every session's catalog.
 * @param {import('@deepseek-ai/cordis').Context} ctx - Host plugin context.
 * @returns {void}
 */
export function apply(ctx) {
  const raw = readFileSync(SKILL_FILE, 'utf8')
  const { name: skillName, description } = frontmatter(raw)
  ctx.skills.register({
    name: skillName,
    description,
    content: raw,
    source: 'runtime',
    provider: name,
    resourceBase: { kind: 'directory', path: SKILL_DIR },
  })
}