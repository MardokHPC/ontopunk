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
const VAR_REF = /^var\(--([a-z0-9-]+)\)$/;

interface Rule {
  selector: string;
  media: string | null;
  raw: string;
  decls: Record<string, string>;
}

function parseDecls(body: string): Record<string, string> {
  const decls: Record<string, string> = {};
  const pattern = /--([a-z0-9-]+)\s*:\s*([^;]+);/g;
  let match = pattern.exec(body);
  while (match !== null) {
    decls[match[1]] = match[2].trim();
    match = pattern.exec(body);
  }
  return decls;
}

function parseRules(css: string): Rule[] {
  const clean = css.replace(/\/\*[\s\S]*?\*\//g, '');
  const rules: Rule[] = [];
  let index = 0;
  while (index < clean.length) {
    const open = clean.indexOf('{', index);
    if (open < 0) break;
    const prelude = clean.slice(index, open).trim().replace(/\s+/g, ' ');
    let depth = 1;
    let cursor = open + 1;
    while (cursor < clean.length && depth > 0) {
      if (clean[cursor] === '{') depth += 1;
      else if (clean[cursor] === '}') depth -= 1;
      cursor += 1;
    }
    const body = clean.slice(open + 1, cursor - 1);
    if (prelude.startsWith('@media')) {
      const media = prelude.replace(/^@media\s*/, '').trim();
      for (const inner of parseRules(body)) rules.push({ ...inner, media });
    } else {
      rules.push({ selector: prelude, media: null, raw: body, decls: parseDecls(body) });
    }
    index = cursor;
  }
  return rules;
}

function resolveValue(value: string, sources: Array<Record<string, string>>): string {
  let current = value.trim();
  for (let depth = 0; depth < 8; depth += 1) {
    const match = VAR_REF.exec(current);
    if (match === null) return current;
    const key = match[1];
    const found = sources.map((source) => source[key]).find((candidate) => candidate !== undefined);
    if (found === undefined) throw new Error(`unresolved token reference --${key}`);
    current = found.trim();
  }
  throw new Error(`token reference chain too deep: ${value}`);
}

function loadThemeModel(): {
  css: string;
  rules: Rule[];
  lightRule: Rule;
  paletteRule: Rule;
  forcedDark: Rule;
  forcedLight: Rule;
  mediaDark: Rule;
  light: Record<string, string>;
  dark: Record<string, string>;
} {
  const here = dirname(fileURLToPath(import.meta.url));
  const css = readFileSync(resolve(here, 'tokens.css'), 'utf8');
  const rules = parseRules(css);

  const lightRule = rules.find(
    (rule) => rule.media === null && rule.selector.includes(':root[data-theme="light"]'),
  );
  const paletteRule = rules.find(
    (rule) =>
      rule.media === null &&
      rule.selector === ':root' &&
      Object.keys(rule.decls).some((key) => key.startsWith('dark-')),
  );
  const forcedDark = rules.find(
    (rule) => rule.media === null && rule.selector === ':root[data-theme="dark"]',
  );
  const forcedLight = rules.find(
    (rule) => rule.media === null && rule.selector === ':root[data-theme="light"]',
  );
  const mediaDark = rules.find(
    (rule) =>
      rule.media !== null &&
      rule.media.includes('prefers-color-scheme: dark') &&
      rule.selector.includes(':not([data-theme])'),
  );
  if (!lightRule || !paletteRule || !forcedDark || !forcedLight || !mediaDark) {
    throw new Error('tokens.css is missing a theme selector block');
  }

  const light: Record<string, string> = {};
  for (const [key, value] of Object.entries(lightRule.decls)) {
    if (key.startsWith('dark-')) continue;
    light[key] = resolveValue(value, [lightRule.decls, paletteRule.decls]);
  }
  const dark: Record<string, string> = { ...light };
  for (const [key, value] of Object.entries(forcedDark.decls)) {
    dark[key] = resolveValue(value, [paletteRule.decls, forcedDark.decls]);
  }
  return { css, rules, lightRule, paletteRule, forcedDark, forcedLight, mediaDark, light, dark };
}

const model = loadThemeModel();
const ordered: Array<[string, Record<string, string>, number]> = [
  ['dark', model.dark, 0],
  ['light', model.light, 1],
];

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

describe('theme structure: system media query plus forced data-theme', () => {
  it('defines the light tokens on :root and :root[data-theme="light"]', () => {
    expect(model.lightRule.selector).toBe(':root, :root[data-theme="light"]');
    expect(model.lightRule.raw).toContain('color-scheme: light dark');
    expect(Object.keys(model.lightRule.decls).some((key) => key.startsWith('dark-'))).toBe(false);
    expect(model.forcedLight.raw).toContain('color-scheme: light');
  });

  it('applies dark tokens under :root[data-theme="dark"] and under the media query', () => {
    expect(model.forcedDark.selector).toBe(':root[data-theme="dark"]');
    expect(model.forcedDark.raw).toContain('color-scheme: dark');
    expect(model.mediaDark.selector).toBe(':root:not([data-theme])');
    expect(model.mediaDark.raw).toContain('color-scheme: dark');
  });

  it('never duplicates the dark palette: both dark blocks reference the grouped --dark-* values', () => {
    expect(Object.keys(model.forcedDark.decls).length).toBeGreaterThan(30);
    expect(model.forcedDark.decls).toEqual(model.mediaDark.decls);
    expect(model.forcedDark.raw).not.toMatch(/#[0-9a-fA-F]{3,8}/);
    expect(model.mediaDark.raw).not.toMatch(/#[0-9a-fA-F]{3,8}/);
    for (const [key, value] of Object.entries(model.forcedDark.decls)) {
      const match = VAR_REF.exec(value);
      expect(match, `--${key} should reference a grouped dark token`).not.toBeNull();
      expect(match![1]).toBe(`dark-${key}`);
      expect(model.paletteRule.decls[match![1]], `palette entry for ${key}`).toBeDefined();
      const occurrences = model.css.split(`--${match![1]}:`).length - 1;
      expect(occurrences, `--${match![1]} defined once`).toBe(1);
    }
    for (const key of Object.keys(model.paletteRule.decls)) {
      expect(key.startsWith('dark-'), `palette token ${key}`).toBe(true);
    }
  });

  it('forced themes resolve to the expected palettes', () => {
    expect(model.light.bg).toBe('#F3EDE1');
    expect(model.light.panel).toBe('#FBF8F1');
    expect(model.light.brass).toBe('#8A5E18');
    expect(model.dark.bg).toBe('#0B0F14');
    expect(model.dark.panel).toBe('#141B23');
    expect(model.dark.brass).toBe('#C8923A');
    expect(model.light['cmd-bg']).toBe('#171C22');
    expect(model.dark['cmd-bg']).toBe('#070B10');
    expect(model.light['font-display']).toContain('serif');
    expect(model.light['font-sans']).toContain('system-ui');
    expect(model.light['font-mono']).toContain('monospace');
  });
});

describe('resolved theme tokens', () => {
  it('defines every base and state token in both resolved themes', () => {
    for (const [name, tokens] of ordered) {
      for (const token of ['bg', 'panel', 'iron', 'line', 'border-strong', 'brass', 'amber', 'bone', 'red', 'ok', 'focus']) {
        expect(tokens[token], `${name} --${token}`).toMatch(HEX);
      }
      for (const state of ['fresh', 'review', 'stale', 'draft']) {
        for (const suffix of ['bg', 'fg', 'line']) {
          expect(tokens[`state-${state}-${suffix}`], `${name} ${state}-${suffix}`).toMatch(HEX);
        }
      }
    }
  });

  for (const [name, tokens, index] of ordered) {
    it(`matches the contrast ledger and >= 4.5:1 in ${name}`, () => {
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
      expect(contrast(tokens.focus, tokens.panel)).toBeGreaterThanOrEqual(4.5);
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
    expect(contrast(model.light.brass, model.light.iron)).toBeLessThan(4.5);
    expect(contrast(model.light['brass-hi'], model.light.iron)).toBeGreaterThanOrEqual(4.5);
  });
});
