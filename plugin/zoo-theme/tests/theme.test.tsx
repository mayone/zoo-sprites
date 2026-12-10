import type { On, ThemeSetArgs } from 'claude-code'
import type { Engine } from 'claude-code/testing'
import { expect, mock, test } from 'claude-code/testing'

import { problems } from '../hooks/colors'
import { SCENES } from '../hooks/scenes.js'

const PLUGIN = 'zoo-theme'
const GROUPS = Object.keys(SCENES)
const FIRST = GROUPS[0] ?? ''
const START = { cwd: '/work', surface: 'desktop', isInteractive: true } as const
const GLASS = { blur: 0, opacity: 0.35 }
const TYPED = { origin: { kind: 'composer' }, presentation: { isFullscreen: false, columns: 80 } } as const

type Calls = { sets: ThemeSetArgs[]; clears: number }

function world(on: On, stored: Record<string, unknown> = {}): Calls {
  const calls: Calls = { sets: [], clears: 0 }
  mock.store(on, stored)
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('command.register', (_, e) => ({ value: { command: e.name } }))
  on('theme.set', (_, e) => {
    calls.sets.push(e)

    return { value: { isDrawn: true, requestId: 'backdrop' } }
  })
  on('theme.clear', () => {
    calls.clears += 1

    return { value: { isDrawn: false, reason: 'the theme is cleared' } }
  })

  return calls
}

function zoo($: Engine, args = '') {
  return $.command.run({ command: 'zoo', args, ...TYPED })
}

function sceneOf(args: ThemeSetArgs | undefined): string | undefined {
  const backdrop = args?.backdrop

  return backdrop !== undefined && 'scene' in backdrop ? backdrop.scene : undefined
}

for (const surface of ['desktop', 'mobile'] as const) {
  for (const scene of GROUPS) {
    // Equivalence Class: a surface that draws backdrops — the engine accepts the scene
    test(`${surface} accepts the ${scene} scene`, async $ => {
      const ui = await $.ui.mount({
        plugin: PLUGIN,
        surface,
        component: 'Backdrop',
        requestId: 'backdrop',
        props: { scene, plugin: PLUGIN, glass: GLASS },
      })

      expect(await ui.find({ type: 'Svg' })).toBeDefined()
      await ui.unmount()
    })
  }
}

// Equivalence Class: the palette — no line that would stop the desktop app painting it
test('the desktop app paints the palette', () => {
  expect(problems.filter(line => line.startsWith("Desktop won't paint"))).toEqual([])
})

// Equivalence Class: a new session with nothing stored — one theme with the palette and one of the groups
test('a new session with no choice shows one of the groups', async ($, on) => {
  const calls = world(on)

  await $.session.start(START)

  expect(calls.sets.length).toBe(1)
  expect(GROUPS).toContain(sceneOf(calls.sets[0]))
  expect(calls.sets[0]?.colors?.label).toBe('Zoo')
  expect(calls.sets[0]?.backdrop).toEqual({ scene: sceneOf(calls.sets[0]), glass: GLASS })
})

// Equivalence Class: a new session with a group stored — that group
test('a new session shows the stored group', async ($, on) => {
  const calls = world(on, { choice: FIRST })

  await $.session.start(START)

  expect(sceneOf(calls.sets[0])).toBe(FIRST)
})

// Equivalence Class: a new session with off stored — no theme
test('a new session after /zoo off shows nothing', async ($, on) => {
  const calls = world(on, { choice: 'off' })

  await $.session.start(START)

  expect(calls.sets.length).toBe(0)
})

// Equivalence Class: a stored group that the scenes no longer hold — one of the groups that exist
test('a stored group that no longer exists falls back to a random group', async ($, on) => {
  const calls = world(on, { choice: 'gone' })

  await $.session.start(START)

  expect(calls.sets.length).toBe(1)
  expect(GROUPS).toContain(sceneOf(calls.sets[0]))
})

// Equivalence Class: /zoo off — the theme cleared now and in the next session
test('/zoo off clears the theme and remembers it', async ($, on) => {
  const calls = world(on)

  const answer = await zoo($, 'off')

  expect(calls.clears).toBe(1)
  expect(answer.text).toBe('Background off. /zoo random turns it on again.')
  await $.session.start(START)
  expect(calls.sets.length).toBe(0)
})

// Equivalence Class: /zoo with a group — that group now and in the next session
test('/zoo <group> shows it and remembers it', async ($, on) => {
  const calls = world(on)

  const answer = await zoo($, ` ${FIRST} `)

  expect(answer.text).toBe(`Background: ${FIRST}.`)
  expect(sceneOf(calls.sets.at(-1))).toBe(FIRST)
  await $.session.start(START)
  expect(sceneOf(calls.sets.at(-1))).toBe(FIRST)
})

// Equivalence Class: /zoo random after off — a theme now and in the next session
test('/zoo random turns the background on again', async ($, on) => {
  const calls = world(on, { choice: 'off' })

  const answer = await zoo($, 'random')

  expect(answer.text).toBe('Background: a random group in each new session.')
  expect(calls.sets.length).toBe(1)
  await $.session.start(START)
  expect(calls.sets.length).toBe(2)
})

// Equivalence Class: /zoo with a word that is no group — nothing changes and the groups are listed
test('/zoo with an unknown group changes nothing', async ($, on) => {
  const calls = world(on, { choice: FIRST })

  const answer = await zoo($, 'nope')

  expect(answer.text).toBe(`No group named nope. Groups: ${GROUPS.join(', ')}.`)
  expect(calls.sets.length).toBe(0)
  expect(calls.clears).toBe(0)
  await $.session.start(START)
  expect(sceneOf(calls.sets.at(-1))).toBe(FIRST)
})

// Equivalence Class: /zoo alone with nothing stored — the choice is random and every group is named
test('/zoo alone tells the choice and the groups', async ($, on) => {
  world(on)

  const answer = await zoo($)

  expect(answer.text).toBe(
    `Background: random. Groups: ${GROUPS.join(', ')}. Use /zoo <group>, /zoo random or /zoo off.`,
  )
})
