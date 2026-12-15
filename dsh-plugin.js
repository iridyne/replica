import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const PROVIDER_NAME = 'replica'
const SKILL_DIR_URL = new URL('./skills/replica/', import.meta.url)
const SKILL_BODY_URL = new URL('./skills/replica/SKILL.md', import.meta.url)
const RESOURCE_BASE = {
  kind: 'directory',
  path: fileURLToPath(SKILL_DIR_URL),
}
const INVOCATION = { modelInvocable: true, userInvocable: true }
const DESCRIPTION =
  "中文去 AI 味、润色邮件和周报、按本人语气起草、复查改稿是否丢数字或改承诺。Review or minimally edit Chinese drafts, preserve facts and match the author's voice."

const CANDIDATE = {
  name: 'replica',
  description: DESCRIPTION,
  invocation: INVOCATION,
  provider: PROVIDER_NAME,
  source: 'bundled',
  resourceBase: RESOURCE_BASE,
  rank: 600,
  locator: SKILL_BODY_URL,
}

const provider = {
  name: PROVIDER_NAME,
  list: () => Promise.resolve([CANDIDATE]),
  async get(_candidate) {
    const raw = await readFile(SKILL_BODY_URL, 'utf8')
    const content = raw.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n/, '')
    return {
      name: CANDIDATE.name,
      description: CANDIDATE.description,
      invocation: CANDIDATE.invocation,
      provider: CANDIDATE.provider,
      source: CANDIDATE.source,
      resourceBase: RESOURCE_BASE,
      content,
    }
  },
}

export const name = 'replica-writing'
export const inject = ['skills']

export function apply(ctx) {
  ctx.skills.registerProvider(() => provider)
}
