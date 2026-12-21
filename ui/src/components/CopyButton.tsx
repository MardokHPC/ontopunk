import { useState } from 'react';

// Copies text to the clipboard with a fallback; no network call.
export async function copyText(text: string): Promise<boolean> {
  try {
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // fallback below
  }
  try {
    const area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    const copied = document.execCommand('copy');
    document.body.removeChild(area);
    return copied;
  } catch {
    return false;
  }
}

export function CopyButton({
  text,
  label = 'Copy',
  copiedLabel = 'Copied',
  className = 'btn btn--small',
  ariaLabel,
}: {
  text: string;
  label?: string;
  copiedLabel?: string;
  className?: string;
  ariaLabel?: string;
}) {
  const [status, setStatus] = useState<'idle' | 'copied' | 'failed'>('idle');
  const handleClick = () => {
    void copyText(text).then((ok) => setStatus(ok ? 'copied' : 'failed'));
  };
  const shown = status === 'copied' ? copiedLabel : status === 'failed' ? 'Copy failed' : label;
  return (
    <button type="button" className={className} onClick={handleClick} aria-label={ariaLabel}>
      {shown}
    </button>
  );
}
