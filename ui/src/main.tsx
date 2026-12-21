import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import '@xyflow/react/dist/style.css';
import './styles/tokens.css';
import './styles/app.css';
import App from './App';
import { applyThemePreference, browserStorage, readStoredTheme } from './lib/theme';

// Apply the stored theme before the first render to avoid a theme flash.
applyThemePreference(document.documentElement, readStoredTheme(browserStorage()));

const container = document.getElementById('root');
if (container === null) {
  throw new Error('root element not found');
}

createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
