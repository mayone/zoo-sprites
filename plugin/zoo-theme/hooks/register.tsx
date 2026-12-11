import type { EngineInterface, Register } from 'claude-code'

import { theme } from './colors'
import { SCENES, SOLID_SCENES } from './scenes.js'

const GROUPS = Object.keys(SCENES)
const GLASS = { blur: 0, opacity: 0.35 }
const SOLID = '-3d'
const USAGE = 'Use /zoo <group>, /zoo random, /zoo 3d, /zoo 2d or /zoo off.'

let shown: string | undefined

function randomGroup(): string | undefined {
  return GROUPS[Math.floor(Math.random() * GROUPS.length)]
}

async function choiceOf($: EngineInterface): Promise<string> {
  const stored = await $.store.get('choice')

  return stored === 'off' || (typeof stored === 'string' && GROUPS.includes(stored)) ? stored : 'random'
}

async function isSolid($: EngineInterface): Promise<boolean> {
  return (await $.store.get('depth')) === '3d'
}

async function show($: EngineInterface, group: string | undefined): Promise<void> {
  if (group === undefined) {
    return
  }
  const scene = (await isSolid($)) ? group + SOLID : group

  try {
    await $.theme.set({ colors: theme, backdrop: { scene, glass: GLASS } })
    shown = group
  } catch (error) {
    $.ui.log(`zoo-theme: ${String(error)}`)
  }
}

async function clear($: EngineInterface): Promise<void> {
  try {
    await $.theme.clear()
  } catch (error) {
    $.ui.log(`zoo-theme: ${String(error)}`)
  }
}

function groupOnShow(choice: string): string | undefined {
  if (GROUPS.includes(choice)) {
    return choice
  }

  return shown !== undefined && GROUPS.includes(shown) ? shown : randomGroup()
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'zoo',
      description: 'Show or change the zoo background: /zoo <group>, random, 3d, 2d or off',
    })
    const choice = await choiceOf($)

    if (choice !== 'off') {
      await show($, GROUPS.includes(choice) ? choice : randomGroup())
    }

    return next(e)
  })

  on('ui.render', { component: 'Backdrop' }, ($, e, next) => {
    if (e.surface !== 'desktop' && e.surface !== 'mobile') {
      return next(e)
    }

    const { scene } = e.props
    const source = scene.endsWith(SOLID) ? SOLID_SCENES[scene.slice(0, -SOLID.length)] : SCENES[scene]

    if (e.props.plugin !== $.plugin.name || source === undefined) {
      return next(e)
    }

    const { Svg } = $.ui.resolve(e)

    return <Svg source={source} alt="Pixel animals walk behind the conversation" isInteractive />
  })

  on('command.run', { command: 'zoo' }, async ($, e) => {
    const arg = e.args.trim()
    const word = arg.toLowerCase()
    const groups = GROUPS.join(', ')

    if (arg === '') {
      const depth = (await isSolid($)) ? '3D' : '2D'

      return { text: `Background: ${await choiceOf($)}, ${depth}. Groups: ${groups}. ${USAGE}` }
    }
    if (word === 'off') {
      await $.store.set('choice', 'off')
      await clear($)

      return { text: 'Background off. /zoo random turns it on again.' }
    }
    if (word === '3d' || word === '2d') {
      const choice = await choiceOf($)

      await $.store.set('depth', word)
      if (choice === 'off') {
        return { text: `Background off. It is ${word.toUpperCase()} when /zoo random turns it on again.` }
      }
      await show($, groupOnShow(choice))

      return { text: word === '3d' ? 'Background: 3D. /zoo 2d makes it flat again.' : 'Background: 2D.' }
    }
    if (word === 'random') {
      await $.store.set('choice', 'random')
      await show($, randomGroup())

      return { text: 'Background: a random group in each new session.' }
    }
    if (GROUPS.includes(arg)) {
      await $.store.set('choice', arg)
      await show($, arg)

      return { text: `Background: ${arg}.` }
    }

    return { text: `No group named ${arg}. Groups: ${groups}.` }
  })
}
