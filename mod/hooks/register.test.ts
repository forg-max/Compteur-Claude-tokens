import { expect, mock, test } from 'claude-code/testing'

test('envoie le total avec la version lue, une seule fois si rien ne change', async ($, on) => {
  const calls: any[] = []
  const logs: string[] = []
  on('process.run', async () => ({ value: { exitCode: 0, stdout: '{"page":"ma-page","data":{"updatedAt":"x","hours":{"2026-12-26T14":{"o6":[1,2,3,4,5,6,1]}},"unpriced":[]}}', stderr: '' } }) as any)
  on('mcp.call', async (_$: any, e: any) => {
    calls.push(e)
    return { value: { content: [{ type: 'text', text: '{"exists":true,"version":7}' }], isError: false } } as any
  })
  on('ui.log', async (_$: any, e: any) => { logs.push(JSON.stringify(e)); return { value: undefined } as any })
  on('session.start', async (_$: any, e: any) => ({ cwd: e.cwd }) as any)
  const clock = mock.clock(on)
  await $.session.start({ cwd: '/tmp', source: 'startup' } as any)
  await clock.advance(6_000)
  expect(logs.join()).toBe('')
  expect(calls.length).toBe(2)
  expect(JSON.stringify(calls[1])).toContain('"ifVersion":7')
  expect(JSON.stringify(calls[1])).toContain('"slug":"ma-page"')
  await clock.advance(300_000)
  expect(calls.length).toBe(2)
})
