import { describe, expect, it } from 'vitest';
import {
  applyThemePreference,
  browserStorage,
  nextThemePreference,
  parseThemePreference,
  readStoredTheme,
  resolveSystemTheme,
  storeThemePreference,
  THEME_CYCLE,
  THEME_STORAGE_KEY,
  themeButtonLabel,
  themeButtonTitle,
  type ThemePreference,
  type ThemeRoot,
  type ThemeStorage,
} from './theme';

class MemoryStorage implements ThemeStorage {
  readonly items = new Map<string, string>();

  getItem(key: string): string | null {
    return this.items.has(key) ? (this.items.get(key) as string) : null;
  }

  setItem(key: string, value: string): void {
    this.items.set(key, value);
  }

  removeItem(key: string): void {
    this.items.delete(key);
  }
}

class BrokenStorage implements ThemeStorage {
  getItem(): string | null {
    throw new Error('storage disabled');
  }

  setItem(): void {
    throw new Error('storage disabled');
  }

  removeItem(): void {
    throw new Error('storage disabled');
  }
}

class FakeRoot implements ThemeRoot {
  readonly attributes = new Map<string, string>();

  setAttribute(name: string, value: string): void {
    this.attributes.set(name, value);
  }

  removeAttribute(name: string): void {
    this.attributes.delete(name);
  }
}

describe('theme preference cycle and parsing', () => {
  it('cycles SYSTEM -> LIGHT -> DARK -> SYSTEM', () => {
    expect(THEME_CYCLE).toEqual(['system', 'light', 'dark']);
    expect(nextThemePreference('system')).toBe('light');
    expect(nextThemePreference('light')).toBe('dark');
    expect(nextThemePreference('dark')).toBe('system');
    let current: ThemePreference = 'system';
    for (let step = 0; step < 3; step += 1) current = nextThemePreference(current);
    expect(current).toBe('system');
  });

  it('parses only light and dark, everything else is system', () => {
    expect(parseThemePreference('light')).toBe('light');
    expect(parseThemePreference('dark')).toBe('dark');
    expect(parseThemePreference('system')).toBe('system');
    expect(parseThemePreference('sepia')).toBe('system');
    expect(parseThemePreference(null)).toBe('system');
    expect(parseThemePreference(undefined)).toBe('system');
    expect(parseThemePreference(3)).toBe('system');
  });

  it('labels the button and the next step', () => {
    expect(themeButtonLabel('system')).toBe('THEME: SYSTEM');
    expect(themeButtonLabel('light')).toBe('THEME: LIGHT');
    expect(themeButtonLabel('dark')).toBe('THEME: DARK');
    expect(themeButtonTitle('system')).toBe('Theme system; click for light');
    expect(themeButtonTitle('light')).toBe('Theme light; click for dark');
    expect(themeButtonTitle('dark')).toBe('Theme dark; click for system');
  });

  it('resolves the system preference to the OS scheme', () => {
    expect(resolveSystemTheme(true)).toBe('dark');
    expect(resolveSystemTheme(false)).toBe('light');
  });
});

describe('theme persistence', () => {
  it('stores light and dark, and removes the key for system', () => {
    const storage = new MemoryStorage();
    expect(readStoredTheme(storage)).toBe('system');
    storeThemePreference(storage, 'dark');
    expect(storage.getItem(THEME_STORAGE_KEY)).toBe('dark');
    expect(readStoredTheme(storage)).toBe('dark');
    storeThemePreference(storage, 'light');
    expect(storage.getItem(THEME_STORAGE_KEY)).toBe('light');
    expect(readStoredTheme(storage)).toBe('light');
    storeThemePreference(storage, 'system');
    expect(storage.getItem(THEME_STORAGE_KEY)).toBeNull();
    expect(readStoredTheme(storage)).toBe('system');
  });

  it('falls back to system for unknown stored values or missing storage', () => {
    const storage = new MemoryStorage();
    storage.setItem(THEME_STORAGE_KEY, 'neon');
    expect(readStoredTheme(storage)).toBe('system');
    expect(readStoredTheme(null)).toBe('system');
    expect(readStoredTheme(undefined)).toBe('system');
    storeThemePreference(null, 'dark');
    expect(() => storeThemePreference(null, 'system')).not.toThrow();
  });

  it('never throws when storage is broken', () => {
    const storage = new BrokenStorage();
    expect(readStoredTheme(storage)).toBe('system');
    expect(() => storeThemePreference(storage, 'dark')).not.toThrow();
    expect(() => storeThemePreference(storage, 'system')).not.toThrow();
  });

  it('browserStorage is null or exposes the storage interface', () => {
    const storage = browserStorage();
    expect(storage === null || typeof storage.getItem === 'function').toBe(true);
  });
});

describe('applying the theme to documentElement', () => {
  it('sets data-theme for light and dark and removes it for system', () => {
    const root = new FakeRoot();
    applyThemePreference(root, 'dark');
    expect(root.attributes.get('data-theme')).toBe('dark');
    applyThemePreference(root, 'light');
    expect(root.attributes.get('data-theme')).toBe('light');
    applyThemePreference(root, 'system');
    expect(root.attributes.has('data-theme')).toBe(false);
    applyThemePreference(root, 'dark');
    applyThemePreference(root, 'system');
    expect(root.attributes.size).toBe(0);
  });

  it('round-trips a stored preference into the root attribute', () => {
    const storage = new MemoryStorage();
    const root = new FakeRoot();
    storeThemePreference(storage, 'dark');
    applyThemePreference(root, readStoredTheme(storage));
    expect(root.attributes.get('data-theme')).toBe('dark');
    storeThemePreference(storage, 'system');
    applyThemePreference(root, readStoredTheme(storage));
    expect(root.attributes.has('data-theme')).toBe(false);
  });
});
