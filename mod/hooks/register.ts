import type { EngineInterface, Register } from 'claude-code'

const SERVER = 'claude-artifacts'
const DOC = 'usage/pc'
const PERIOD_MS = 5 * 60 * 1000
const MIN_GAP_MS = 45 * 1000

let isRunning = false
let lastSync = -Infinity
let lastSent = ''

const textOf = (content: readonly unknown[]): string =>
  content.map(b => (b as { text?: string }).text ?? '').join('\n')

const callDb = async ($: EngineInterface, slug: string, tool: string, args: Record<string, unknown>) => {
  const { content, isError } = await $.mcp.call(SERVER, tool, { slug, ...args })
  const text = textOf(content)
  if (isError) throw new Error(text.slice(0, 200))
  return text
}

// Lit les journaux, puis remplace le document de la page. Aucun appel au modèle.
const sync = async ($: EngineInterface) => {
  const now = await $.clock.now()
  if (isRunning || now - lastSync < MIN_GAP_MS) return
  isRunning = true
  lastSync = now
  try {
    const ran = await $.process.run(['python', '-I', `${$.plugin.root}/scripts/collecte.py`], { timeoutMs: 300_000 })
    if (ran.exitCode !== 0) throw new Error(ran.stderr.slice(-200))
    const { page, data } = JSON.parse(ran.stdout)
    if (!page) return // pas encore de réglages, ou un autre passage est en cours
    const totals = JSON.stringify(data.hours)
    if (totals === lastSent) return
    const version = /"version"\s*:\s*(\d+)/.exec(await callDb($, page, 'db_get', { path: DOC }))?.[1]
    await callDb($, page, 'db_write', {
      ops: [{ op: 'set', path: DOC, data, ...(version ? { ifVersion: Number(version) } : {}) }],
    })
    lastSent = totals
  } catch (error) {
    // Hors ligne ou page occupée : le passage suivant renvoie le total complet.
    $.ui.log(`compteur-tokens : envoi reporté (${String(error).slice(0, 160)})`)
  } finally {
    isRunning = false
  }
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const result = await next(e)
    $.clock.after(5_000, () => void sync($))
    $.clock.every(PERIOD_MS, () => void sync($))
    return result
  })
  on('turn.complete', async ($, e, next) => {
    const result = await next(e)
    void sync($)
    return result
  })
}
