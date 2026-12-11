import type { On, ThemeSetArgs } from 'claude-code'
import type { Engine } from 'claude-code/testing'
import { expect, test } from 'claude-code/testing'

import { problems } from '../hooks/colors'
import { SCENES, SOLID_SCENES } from '../hooks/scenes.js'

const PLUGIN = 'zoo-theme'
const GROUPS = Object.keys(SCENES)
const FIRST = GROUPS[0] ?? ''
const START = { cwd: '/work', surface: 'desktop', isInteractive: true } as const
const GLASS = { blur: 0, opacity: 0.35 }
const TYPED = { origin: { kind: 'composer' }, presentation: { isFullscreen: false, columns: 80 } } as const

type Calls = { sets: ThemeSetArgs[]; clears: number; storedKeys: string[] }

function world(on: On, stored: Record<string, unknown> = {}): Calls {
  const calls: Calls = { sets: [], clears: 0, storedKeys: [] }
  const store = new Map(Object.entries(stored))
  on('store.get', (_, e) => ({ value: store.get(e.key) }))
  on('store.set', (_, e) => {
    calls.storedKeys.push(e.key)
    store.set(e.key, e.value)

    return { value: undefined }
  })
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

for (const surface of ['desktop', 'mobile'] as const) {
  for (const group of Object.keys(SOLID_SCENES)) {
    // Equivalence Class: the 3D scene of a group on a surface that draws backdrops — the engine accepts it
    test(`${surface} accepts the ${group} scene in 3D`, async $ => {
      const ui = await $.ui.mount({
        plugin: PLUGIN,
        surface,
        component: 'Backdrop',
        requestId: 'backdrop',
        props: { scene: `${group}-3d`, plugin: PLUGIN, glass: GLASS },
      })

      expect(await ui.find({ type: 'Svg' })).toBeDefined()
      await ui.unmount()
    })
  }
}

// Equivalence Class: the two sets of scenes — the same groups, and another drawing for each
test('every group has a flat scene and a 3D scene', () => {
  expect(Object.keys(SOLID_SCENES)).toEqual(GROUPS)
  expect(SOLID_SCENES[FIRST]).not.toBe(SCENES[FIRST])
})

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

// Equivalence Class: /zoo alone with nothing stored — the choice is random, the drawing is flat, and every group is named
test('/zoo alone tells the choice, the depth and the groups', async ($, on) => {
  world(on)

  const answer = await zoo($)

  expect(answer.text).toBe(
    `Background: random, 2D. Groups: ${GROUPS.join(', ')}. Use /zoo <group>, /zoo random, /zoo 3d, /zoo 2d or /zoo off.`,
  )
})

// Equivalence Class: /zoo 3d with a group stored — that group in 3D now and in the next session
test('/zoo 3d shows the group in 3D and remembers it', async ($, on) => {
  const calls = world(on, { choice: FIRST })

  const answer = await zoo($, '3d')

  expect(answer.text).toBe('Background: 3D. /zoo 2d makes it flat again.')
  expect(sceneOf(calls.sets.at(-1))).toBe(`${FIRST}-3d`)
  expect(calls.sets.at(-1)?.backdrop).toEqual({ scene: `${FIRST}-3d`, glass: GLASS })
  await $.session.start(START)
  expect(sceneOf(calls.sets.at(-1))).toBe(`${FIRST}-3d`)
  expect((await zoo($)).text).toContain(`Background: ${FIRST}, 3D.`)
})

// Equivalence Class: /zoo 2d after 3D — the flat scene now and in the next session
test('/zoo 2d makes the background flat again', async ($, on) => {
  const calls = world(on, { choice: FIRST, depth: '3d' })

  const answer = await zoo($, '2d')

  expect(answer.text).toBe('Background: 2D.')
  expect(sceneOf(calls.sets.at(-1))).toBe(FIRST)
  await $.session.start(START)
  expect(sceneOf(calls.sets.at(-1))).toBe(FIRST)
})

// Equivalence Class: a random group on show — /zoo 3d keeps that group and changes only its depth
test('/zoo 3d keeps the group that a random choice shows', async ($, on) => {
  const calls = world(on)
  await $.session.start(START)
  const shown = sceneOf(calls.sets.at(-1))

  await zoo($, '3d')

  expect(GROUPS).toContain(shown)
  expect(sceneOf(calls.sets.at(-1))).toBe(`${shown}-3d`)
})

// Equivalence Class: /zoo <group> and /zoo random while the depth is 3D — the 3D scenes
test('/zoo <group> and /zoo random keep the 3D depth', async ($, on) => {
  const calls = world(on, { depth: '3d' })

  await zoo($, FIRST)
  expect(sceneOf(calls.sets.at(-1))).toBe(`${FIRST}-3d`)
  await zoo($, 'random')

  expect(sceneOf(calls.sets.at(-1))?.endsWith('-3d')).toBe(true)
})

// Equivalence Class: the words of /zoo in capitals, as the answers of the mod print 3D — the same as in small letters
test('/zoo takes its words in any case', async ($, on) => {
  const calls = world(on, { choice: FIRST })

  expect((await zoo($, '3D')).text).toBe('Background: 3D. /zoo 2d makes it flat again.')
  expect(sceneOf(calls.sets.at(-1))).toBe(`${FIRST}-3d`)
  expect((await zoo($, '2D')).text).toBe('Background: 2D.')
  expect((await zoo($, 'Random')).text).toBe('Background: a random group in each new session.')
  expect((await zoo($, 'OFF')).text).toBe('Background off. /zoo random turns it on again.')
  expect(calls.clears).toBe(1)
})

// Equivalence Class: a choice stored before the mod had 3D scenes, with no depth next to it — the flat scene, and /zoo says 2D
test('a choice from before the 3D scenes stays 2D', async ($, on) => {
  const calls = world(on, { choice: FIRST })

  await $.session.start(START)

  expect(sceneOf(calls.sets.at(-1))).toBe(FIRST)
  expect((await zoo($)).text).toContain(`Background: ${FIRST}, 2D.`)
})

// Equivalence Class: what the mod writes to its store, which all sessions share — the choice and the depth only: the group on show belongs to one session
test('the group on show stays out of the shared store', async ($, on) => {
  const calls = world(on)

  await $.session.start(START)
  await zoo($, '3d')
  await zoo($, 'random')

  expect([...new Set(calls.storedKeys)].sort()).toEqual(['choice', 'depth'])
})

// Equivalence Class: a depth stored by nothing this version writes — 2D
test('a stored depth that is not 3d is 2D', async ($, on) => {
  const calls = world(on, { choice: FIRST, depth: 'deep' })

  await $.session.start(START)

  expect(sceneOf(calls.sets.at(-1))).toBe(FIRST)
})

// Equivalence Class: /zoo 3d while the background is off — nothing shows, and the depth is kept for when it is on again
test('/zoo 3d while off only remembers the depth', async ($, on) => {
  const calls = world(on, { choice: 'off' })

  const answer = await zoo($, '3d')

  expect(answer.text).toBe('Background off. It is 3D when /zoo random turns it on again.')
  expect(calls.sets.length).toBe(0)
  await zoo($, 'random')
  expect(sceneOf(calls.sets.at(-1))?.endsWith('-3d')).toBe(true)
})

// Equivalence Class: a 3D scene name for a group that the scenes do not hold — the mod draws nothing for it
test('an unknown 3D scene is left to the engine', async $ => {
  const ui = await $.ui.mount({
    plugin: PLUGIN,
    surface: 'desktop',
    component: 'Backdrop',
    requestId: 'backdrop',
    props: { scene: 'gone-3d', plugin: PLUGIN, glass: GLASS },
  })

  expect(await ui.find({ type: 'Svg' })).toBeUndefined()
  await ui.unmount()
})
