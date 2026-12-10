import { makeColors } from './make-colors.js'

export const { theme, problems } = makeColors({
  label: 'Zoo',
  roles: { accent: '#f06e1e', danger: '#d2332b', success: '#1e9650', warning: '#facd23', pro: '#005faa' },
  light: {
    gray: {
      anchors: {
        'surface-0': '#f6f1e7',
        'surface-1': '#faf6ee',
        'surface-2': '#fffdf8',
        'text-primary': '#1d1b18',
        'text-secondary': '#4a463f',
        'text-muted': '#645f56',
      },
    },
  },
  dark: {
    gray: {
      anchors: {
        'surface-0': '#101216',
        'surface-1': '#161a20',
        'surface-2': '#1c2128',
        'surface-3': '#22272e',
        'text-primary': '#e6edf3',
        'text-secondary': '#b7c0c9',
        'text-muted': '#98a1ab',
      },
    },
  },
})
