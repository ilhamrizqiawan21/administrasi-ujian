/** Programmatic WCAG 2.2 contrast ratio utilities for theme tokens. */

function srgbChannel(hexByte: number): number {
  const c = hexByte / 255;
  return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

export function relativeLuminance(hex: string): number {
  const clean = hex.replace(/^#/, "");
  if (clean.length !== 6) {
    throw new Error(`Invalid hex color: ${hex}`);
  }
  const r = srgbChannel(parseInt(clean.slice(0, 2), 16));
  const g = srgbChannel(parseInt(clean.slice(2, 4), 16));
  const b = srgbChannel(parseInt(clean.slice(4, 6), 16));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrastRatio(fgHex: string, bgHex: string): number {
  const l1 = relativeLuminance(fgHex);
  const l2 = relativeLuminance(bgHex);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

/** Mocha Soft hex equivalents (design/DESIGN_SYSTEM.md); tokens.css holds OKLCH. */
export const MOCHA_SOFT_PALETTE = {
  light: {
    background: "#f8f6f5",
    card: "#ffffff",
    foreground: "#291f18",
    muted: "#6d6059",
    primary: "#82583b",
    primaryOn: "#fdfbfa",
    accent: "#69bac3",
    accentOn: "#02242b",
    rail: "#5e4433",
    pane: "#725745",
    sidebarText: "#fdfbfa",
    sidebarMuted: "#e3d9d1",
    sidebarActive: "#8b6e57",
  },
  dark: {
    background: "#18120f",
    card: "#221b17",
    foreground: "#f2eeea",
    muted: "#b2a9a2",
    primary: "#d3a784",
    primaryOn: "#1d140d",
    accent: "#77c6d4",
    accentOn: "#04191e",
    rail: "#1d140d",
    pane: "#2b1f16",
    sidebarText: "#f2eeea",
    sidebarMuted: "#bcb2ab",
    sidebarActive: "#433123",
  },
} as const;
