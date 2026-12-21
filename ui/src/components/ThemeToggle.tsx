import { useEffect, useState } from 'react';
import {
  applyThemePreference,
  browserStorage,
  nextThemePreference,
  readStoredTheme,
  storeThemePreference,
  themeButtonLabel,
  themeButtonTitle,
  type ThemePreference,
} from '../lib/theme';

// Compact theme button: cycles SYSTEM -> LIGHT -> DARK; SYSTEM removes data-theme.
export function ThemeToggle() {
  const [theme, setTheme] = useState<ThemePreference>(() => readStoredTheme(browserStorage()));

  useEffect(() => {
    if (typeof document !== 'undefined') applyThemePreference(document.documentElement, theme);
    storeThemePreference(browserStorage(), theme);
  }, [theme]);

  return (
    <button
      type="button"
      className="btn btn--small"
      onClick={() => setTheme((current) => nextThemePreference(current))}
      title={themeButtonTitle(theme)}
    >
      {themeButtonLabel(theme)}
    </button>
  );
}
