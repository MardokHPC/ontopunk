// Theme preference helpers: cycle SYSTEM -> LIGHT -> DARK, persist in localStorage.

export type ThemePreference = 'system' | 'light' | 'dark';
export type ResolvedTheme = 'light' | 'dark';

export const THEME_STORAGE_KEY = 'ontopunk.theme';
export const THEME_CYCLE: readonly ThemePreference[] = ['system', 'light', 'dark'];

export interface ThemeStorage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

export interface ThemeRoot {
  setAttribute(name: string, value: string): void;
  removeAttribute(name: string): void;
}

export function parseThemePreference(value: unknown): ThemePreference {
  return value === 'light' || value === 'dark' ? value : 'system';
}

export function nextThemePreference(current: ThemePreference): ThemePreference {
  const index = THEME_CYCLE.indexOf(current);
  return THEME_CYCLE[(index + 1) % THEME_CYCLE.length];
}

export function themeLabel(preference: ThemePreference): string {
  switch (preference) {
    case 'light':
      return 'LIGHT';
    case 'dark':
      return 'DARK';
    case 'system':
      return 'SYSTEM';
  }
}

export function themeButtonLabel(preference: ThemePreference): string {
  return `THEME: ${themeLabel(preference)}`;
}

export function themeButtonTitle(preference: ThemePreference): string {
  return `Theme ${preference}; click for ${nextThemePreference(preference)}`;
}

export function readStoredTheme(storage: ThemeStorage | null | undefined): ThemePreference {
  if (storage === null || storage === undefined) return 'system';
  try {
    return parseThemePreference(storage.getItem(THEME_STORAGE_KEY));
  } catch {
    return 'system';
  }
}

export function storeThemePreference(
  storage: ThemeStorage | null | undefined,
  preference: ThemePreference,
): void {
  if (storage === null || storage === undefined) return;
  try {
    if (preference === 'system') storage.removeItem(THEME_STORAGE_KEY);
    else storage.setItem(THEME_STORAGE_KEY, preference);
  } catch {
    // storage may be unavailable; the preference still applies for this session
  }
}

export function applyThemePreference(root: ThemeRoot, preference: ThemePreference): void {
  if (preference === 'system') root.removeAttribute('data-theme');
  else root.setAttribute('data-theme', preference);
}

export function resolveSystemTheme(prefersDark: boolean): ResolvedTheme {
  return prefersDark ? 'dark' : 'light';
}

export function browserStorage(): ThemeStorage | null {
  try {
    if (typeof window === 'undefined') return null;
    return window.localStorage;
  } catch {
    return null;
  }
}
