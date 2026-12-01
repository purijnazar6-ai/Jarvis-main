export interface ThemePalette {
  background: string;
  panel: string;
  panel_light: string;
  border: string;
  text: string;
  muted: string;
  accent: string;
  accent_hover: string;
}

export const THEMES: Record<string, ThemePalette> = {
  Dark: {
    background: '#0b1115',
    panel: '#121a20',
    panel_light: '#1b272e',
    border: '#2a3940',
    text: '#e9f1f1',
    muted: '#9aabad',
    accent: '#7bd3bd',
    accent_hover: '#9be4d0',
  },
  Light: {
    background: '#f2f0ec',
    panel: '#faf8f4',
    panel_light: '#eeece7',
    border: '#d8d4cc',
    text: '#34343a',
    muted: '#686873',
    accent: '#367b7e',
    accent_hover: '#4d8d90',
  },
  Ocean: {
    background: '#071b2b',
    panel: '#0b2a40',
    panel_light: '#123b55',
    border: '#24506a',
    text: '#e1f5ff',
    muted: '#91b7cb',
    accent: '#43c6e8',
    accent_hover: '#71dcf4',
  },
  Forest: {
    background: '#101b18',
    panel: '#1b2b24',
    panel_light: '#263b31',
    border: '#3a5547',
    text: '#edf7ef',
    muted: '#a4b9aa',
    accent: '#74d49a',
    accent_hover: '#93e8b3',
  },
  'SOC Blue': {
    background: '#050a16',
    panel: '#0b1425',
    panel_light: '#101f36',
    border: '#24466d',
    text: '#e8f1ff',
    muted: '#8fa7c6',
    accent: '#36a3ff',
    accent_hover: '#76c2ff',
  },
  Terminal: {
    background: '#070d09',
    panel: '#0d1710',
    panel_light: '#14251a',
    border: '#294630',
    text: '#e5ffe9',
    muted: '#91b49a',
    accent: '#42e879',
    accent_hover: '#79ff9d',
  },
  'Red Team': {
    background: '#10090d',
    panel: '#1d1118',
    panel_light: '#2d1723',
    border: '#503042',
    text: '#fff0f3',
    muted: '#c4a1ad',
    accent: '#ff526b',
    accent_hover: '#ff8798',
  },
  Graphite: {
    background: '#111318',
    panel: '#191c22',
    panel_light: '#232831',
    border: '#343b47',
    text: '#f0f1f4',
    muted: '#a1a8b3',
    accent: '#97a9c5',
    accent_hover: '#bbcce4',
  },
  Arctic: {
    background: '#e9edef',
    panel: '#f4f6f5',
    panel_light: '#e6ebeb',
    border: '#cbd3d5',
    text: '#2d3a40',
    muted: '#64747a',
    accent: '#527b91',
    accent_hover: '#698da0',
  },
  Sakura: {
    background: '#f7f1f5',
    panel: '#fffafd',
    panel_light: '#f1e5ec',
    border: '#ddc3d2',
    text: '#30232b',
    muted: '#765e6c',
    accent: '#d64f83',
    accent_hover: '#ed78a2',
  },
};

export function applyThemeCss(themeName: string, accentOverride = '', textSize = 'comfortable'): void {
  const palette = THEMES[themeName] ?? THEMES.Dark;
  const root = document.documentElement;
  root.style.setProperty('--bg', palette.background);
  root.style.setProperty('--panel', palette.panel);
  root.style.setProperty('--panel-light', palette.panel_light);
  root.style.setProperty('--border', palette.border);
  root.style.setProperty('--text', palette.text);
  root.style.setProperty('--muted', palette.muted);
  root.style.setProperty('--accent', accentOverride || palette.accent);
  root.style.setProperty('--accent-hover', accentOverride || palette.accent_hover);
  const fontSize = textSize === 'compact' ? '13px' : textSize === 'large' ? '16px' : '14.5px';
  root.style.setProperty('--font-size-base', fontSize);
}
