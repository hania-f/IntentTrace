export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#0f1420', panel: '#161d2e', raised: '#1e2740', line: '#2a3552',
        text: '#e8ecf5', muted: '#98a4c2', amber: '#ffc233', alert: '#ff4d5e', mint: '#3dd9c4',
      },
      fontFamily: {
        sans: ['Sora', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
    },
  },
}
