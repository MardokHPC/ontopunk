import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

// Token contrast ledger (fg on --panel): [dark, light].
const LEDGER: Record<string, readonly [number, number]> = {
  bone: [13.43, 15.28],
  'text-soft': [10.68, 9.5],
  'text-bright': [12.54, 17.29],
  muted: [7.15, 5.58],
  brass: [6.3, 5.36],
  'brass-hi': [9.04, 7.47],
  amber: [8.5, 5.4],
  patina: [5.35, 5.94],
  red: [5.64, 6.16],
  ok: [9.52, 6.15],
};

const HEX = /^#[0-9a-fA-F]{6}$/;

function parseTokens(block: string): Record<string, string> {
  const tokens: Record<string, string> = {};
  const pattern = /--([a-z0-9-]+)\s*:\s*([^;]+);/g;
  let match = pattern.exec(block);
  while (match !== null) {
    tokens[match[1]] = match[2].trim();
    match = pattern.exec(block);
  }
  return tokens;
}

function loadThemes(): { light: Record<string, string>; dark: Record<string, string> } {
  const here = dirname(fileURLToPath(import.meta.url));
  const css = readFileSync(resolve(here, 'tokens.css'), 'utf8');
  const darkIndex = css.indexOf('prefers-color-scheme: dark');
  expect(darkIndex).toBeGreaterThan(0);
  const lightBlock = css.slice(0, darkIndex).match(/:root\s*\{([^}]*)\}/);
  const darkBlock = css.slice(darkIndex).match(/:root\s*\{([^}]*)\}/);
  if (!lightBlock || !darkBlock) throw new Error('tokens.css must define :root and dark :root');
  return { light: parseTokens(lightBlock[1]), dark: parseTokens(darkBlock[1]) };
}

function channel(value: number): number {
  return value / 255;
}

function luminance(hex: string): number {
  if (!HEX.test(hex)) throw new Error(`expected 6-digit hex color, got ${hex}`);
  const r = channel(Number.parseInt(hex.slice(1, 3), 16));
  const g = channel(Number.parseInt(hex.slice(3, 5), 16));
  const b = channel(Number.parseInt(hex.slice(5, 7), 16));
  const linear = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b);
}

function contrast(foreground: string, background: string): number {
  const a = luminance(foreground);
  const b = luminance(background);
  const high = Math.max(a, b);
  const low = Math.min(a, b);
  return (high + 0.05) / (low + 0.05);
}

const themes = loadThemes();
const ordered: Array<[string, Record<string, string>, number]> = [
  ['dark', themes.dark, 0],
  ['light', themes.light, 1],
];

describe('design tokens: palette and structure', () => {
  it('defines both themes with the contracted base palette', () => {
    for (const [name, tokens] of ordered) {
      for (const token of ['bg', 'panel', 'iron', 'line', 'border-strong', 'brass', 'amber', 'bone', 'red', 'ok']) {
        expect(tokens[token], `${name} --${token}`).toMatch(HEX);
      }
    }
    expect(themes.light['font-display']).toContain('serif');
    expect(themes.light['font-sans']).toContain('system-ui');
    expect(themes.light['font-mono']).toContain('monospace');
    expect(themes.dark.bg).toBe('#0B0F14');
    expect(themes.light.bg).toBe('#F3EDE1');
    expect(themes.dark.panel).toBe('#141B23');
    expect(themes.light.panel).toBe('#FBF8F1');
    expect(themes.dark.brass).toBe('#C8923A');
    expect(themes.light.brass).toBe('#8A5E18');
  });

  it('state tokens exist for all four states in both themes', () => {
    for (const [name, tokens] of ordered) {
      for (const state of ['fresh', 'review', 'stale', 'draft']) {
        for (const suffix of ['bg', 'fg', 'line']) {
          expect(tokens[`state-${state}-${suffix}`], `${name} ${state}-${suffix}`).toMatch(HEX);
        }
      }
    }
  });
});

describe('contrast ledger (fg on --panel)', () => {
  for (const [name, tokens, index] of ordered) {
    it(`matches the ledger and >= 4.5:1 in ${name}`, () => {
      for (const [token, expected] of Object.entries(LEDGER)) {
        const ratio = contrast(tokens[token], tokens.panel);
        expect(ratio, `${name} --${token} on --panel`).toBeGreaterThanOrEqual(4.5);
        expect(Math.abs(ratio - expected[index]), `${name} --${token} ledger`).toBeLessThan(0.02);
      }
    });

    it(`uses >= 3.0 for non-text tokens in ${name}`, () => {
      const borderStrong = contrast(tokens['border-strong'], tokens.panel);
      const expected = index === 0 ? 3.74 : 4.5;
      expect(Math.abs(borderStrong - expected)).toBeLessThan(0.02);
      expect(borderStrong).toBeGreaterThanOrEqual(3.0);
      const focus = contrast(tokens.focus, tokens.panel);
      expect(focus).toBeGreaterThanOrEqual(4.5);
    });

    it(`keeps every state fg readable on its bg and its line visible in ${name}`, () => {
      for (const state of ['fresh', 'review', 'stale', 'draft']) {
        const fg = contrast(tokens[`state-${state}-fg`], tokens[`state-${state}-bg`]);
        const line = contrast(tokens[`state-${state}-line`], tokens.panel);
        expect(fg, `${name} ${state} fg/bg`).toBeGreaterThanOrEqual(4.5);
        expect(line, `${name} ${state} line/panel`).toBeGreaterThanOrEqual(3.0);
      }
    });

    it(`keeps terminal and diff blocks readable in ${name}`, () => {
      expect(contrast(tokens['cmd-fg'], tokens['cmd-bg'])).toBeGreaterThanOrEqual(4.5);
      expect(contrast(tokens['cmd-muted'], tokens['cmd-bg'])).toBeGreaterThanOrEqual(4.5);
      expect(contrast(tokens['diff-add-fg'], tokens['diff-add-bg'])).toBeGreaterThanOrEqual(4.5);
      expect(contrast(tokens['diff-del-fg'], tokens['diff-del-bg'])).toBeGreaterThanOrEqual(4.5);
    });

    it(`keeps iron-surface text readable in ${name}`, () => {
      expect(contrast(tokens['text-soft'], tokens.iron)).toBeGreaterThanOrEqual(4.5);
      expect(contrast(tokens.muted, tokens.iron)).toBeGreaterThanOrEqual(4.5);
      expect(contrast(tokens['brass-hi'], tokens.iron)).toBeGreaterThanOrEqual(4.5);
      expect(contrast(tokens.bone, tokens.iron)).toBeGreaterThanOrEqual(4.5);
    });
  }

  it('keeps light brass below 4.5 on iron (brass-hi must be used there)', () => {
    expect(contrast(themes.light.brass, themes.light.iron)).toBeLessThan(4.5);
    expect(contrast(themes.light['brass-hi'], themes.light.iron)).toBeGreaterThanOrEqual(4.5);
  });
});
