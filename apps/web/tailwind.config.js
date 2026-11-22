/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        'bento-canvas': 'var(--bg-outer)',
        'bento-backdrop': 'var(--bg-workspace)',
        'bento-card': 'var(--bg-bento)',
        'bento-inner': 'var(--bg-inner)',
        'bento-obsidian': 'var(--btn-dark-bg)',
        'bento-periwinkle': 'var(--accent-primary)',
        'bento-lavender': 'var(--accent-soft)',
        'bento-track': 'var(--chart-track)',
        'bento-primary': 'var(--text-primary)',
        'bento-secondary': 'var(--text-secondary)',
        'bento-muted': 'var(--text-muted)',
      },
      fontFamily: {
        'sans': ['var(--font-sans)', 'Inter', 'system-ui', 'sans-serif'],
        'display': ['var(--font-display)', '"Plus Jakarta Sans"', 'var(--font-sans)', 'sans-serif'],
        'mono': ['var(--font-mono)', '"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
      borderRadius: {
        'bento': '6px',
        'bento-inner': '4px',
        'bento-rail': '26px',
        'bento-pill': '4px',
      },
      boxShadow: {
        'bento-inner': '0 2px 10px rgba(17, 17, 26, 0.03)',
        'bento-card': '0 1px 3px rgba(17, 17, 26, 0.015)',
        'bento-rail': 'var(--sidebar-shadow)',
        'bento-popover': '0 20px 40px rgba(0, 0, 0, 0.12)',
        'bento-elevated': '0 8px 24px rgba(0, 0, 0, 0.08)',
      },
      transitionTimingFunction: {
        'bento': 'cubic-bezier(0.22, 1, 0.36, 1)',
      },
    },
  },
  plugins: [],
};
