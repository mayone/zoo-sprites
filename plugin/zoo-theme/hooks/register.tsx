import type { EngineInterface, Register } from 'claude-code'

import { theme } from './colors'
import { SCENES } from './scenes.js'

const GROUPS = Object.keys(SCENES)
const GLASS = { blur: 0, opacity: 0.35 }
const USAGE = 'Use /zoo <group>, /zoo random or /zoo off.'

function randomGroup(): string | undefined {
  return GROUPS[Math.floor(Math.random() * GROUPS.length)]
}

async function choiceOf($: EngineInterface): Promise<string> {
  const stored = await $.store.get('choice')

  return stored === 'off' || (typeof stored === 'string' && GROUPS.includes(stored)) ? stored : 'random'
}

async function show($: EngineInterface, scene: string | undefined): Promise<void> {
  if (scene === undefined) {
    return
  }
  try {
    await $.theme.set({ colors: theme, backdrop: { scene, glass: GLASS } })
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

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'zoo',
      description: 'Show or change the zoo background: /zoo <group>, random or off',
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

    const source = SCENES[e.props.scene]

    if (e.props.plugin !== $.plugin.name || source === undefined) {
      return next(e)
    }

    const { Svg } = $.ui.resolve(e)

    return <Svg source={source} alt="Pixel animals walk behind the conversation" isInteractive />
  })

  on('command.run', { command: 'zoo' }, async ($, e) => {
    const arg = e.args.trim()
    const groups = GROUPS.join(', ')

    if (arg === '') {
      return { text: `Background: ${await choiceOf($)}. Groups: ${groups}. ${USAGE}` }
    }
    if (arg === 'off') {
      await $.store.set('choice', 'off')
      await clear($)

      return { text: 'Background off. /zoo random turns it on again.' }
    }
    if (arg === 'random') {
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
