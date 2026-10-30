export const appTheme = {
  colors: {
    background: '#0B0B0B',
    backgroundSecondary: '#181818',
    surface: 'rgba(11, 11, 11, 0.75)',
    surfaceElevated: 'rgba(11, 11, 11, 0.88)',
    surfaceHover: 'rgba(231, 221, 201, 0.12)',
    border: 'rgba(231, 221, 201, 0.22)',
    borderSubtle: 'rgba(231, 221, 201, 0.15)',
    textPrimary: '#E7DDC9',
    textSecondary: '#ffffff',
    textMuted: '#A7A198',
    accent: '#C56B45',
    accentHover: '#DFB37A',
    accentSubtle: 'rgba(197, 107, 69, 0.5)',
  },
  status: {
    success: '#4a7a4a',
    warning: '#DFA764',
    error: '#C56B45',
    info: '#7A9BB8',
  },
  buttons: {
    primary: {
      background: '#ffffff',
      text: '#0B0B0B',
      hover: '#f0ebe0',
    },
    secondary: {
      background: 'rgba(255,255,255,0.04)',
      text: '#E7DDC9',
      border: 'rgba(231, 221, 201, 0.22)',
      hoverBg: 'rgba(255,255,255,0.08)',
      hoverBorder: 'rgba(231, 221, 201, 0.45)',
    },
    ghost: {
      background: 'transparent',
      text: '#E7DDC9',
      hover: 'rgba(231, 221, 201, 0.10)',
    },
    danger: {
      background: '#C56B45',
      text: '#ffffff',
      hover: '#a85635',
    }
  },
  cards: {
    background: 'rgba(11, 11, 11, 0.80)',
    border: 'rgba(231, 221, 201, 0.15)',
    shadow: '0 8px 32px rgba(0,0,0,0.6)',
    radius: '10px',
  },
  navigation: {
    sidebarBackground: '#0B0B0B',
    sidebarActive: 'rgba(231, 221, 201, 0.15)',
    sidebarHover: 'rgba(231, 221, 201, 0.08)',
    sidebarText: '#E7DDC9',
    sidebarTextMuted: '#A7A198',
  },
  inputs: {
    background: 'rgba(255,255,255,0.04)',
    border: 'rgba(231, 221, 201, 0.25)',
    focusBorder: 'rgba(231, 221, 201, 0.50)',
    placeholder: '#A7A198',
    text: '#E7DDC9',
  },
  typography: {
    fontFamily: '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
    headingFont: 'Impact, "Arial Black", system-ui, sans-serif',
    monoFont: '"JetBrains Mono", "Fira Code", monospace',
    headingSizes: {
      hero: 'clamp(3.6rem, 10vw, 9rem)',
      h1: '2.5rem',
      h2: '2rem',
      h3: '1.5rem',
    },
    bodySizes: {
      large: '1.2rem',
      base: '0.95rem',
      small: '0.82rem',
      tiny: '0.70rem',
    },
    weights: {
      regular: 400,
      medium: 500,
      semibold: 600,
      bold: 700,
      black: 900,
    }
  },
  layout: {
    borderRadius: {
      small: '8px',
      base: '10px',
      pill: '50px',
      round: '50%',
    },
    spacing: {
      xs: '0.25rem',
      sm: '0.5rem',
      md: '1rem',
      lg: '2rem',
      xl: '4rem',
    },
    containerWidths: {
      max: '1200px',
      panel: '320px',
    },
  },
  effects: {
    shadows: {
      sm: '0 2px 8px rgba(0,0,0,0.4)',
      md: '0 4px 20px rgba(0,0,0,0.5)',
      lg: '0 8px 32px rgba(0,0,0,0.6)',
      text: '0 2px 24px rgba(0,0,0,0.6)',
    },
    glassBlur: '12px',
    glassBlurHeavy: '20px',
    transitionDuration: '0.2s',
  }
} as const;
