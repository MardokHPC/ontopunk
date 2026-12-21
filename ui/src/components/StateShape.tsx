import type { ShapeName } from '../lib/shapes';

// 12px shape icon (inline SVG, aria-hidden): state is never colour alone.
export function StateShape({
  shape,
  size = 12,
  className,
}: {
  shape: ShapeName;
  size?: number;
  className?: string;
}) {
  const classes = ['shape-icon', className].filter(Boolean).join(' ');
  const common = {
    width: size,
    height: size,
    viewBox: '0 0 12 12',
    className: classes,
    'aria-hidden': true as const,
    focusable: 'false' as const,
  };
  switch (shape) {
    case 'circle':
      return (
        <svg {...common}>
          <circle cx="6" cy="6" r="4.2" fill="currentColor" />
        </svg>
      );
    case 'diamond':
      return (
        <svg {...common}>
          <path d="M6 1.2 10.8 6 6 10.8 1.2 6Z" fill="currentColor" />
        </svg>
      );
    case 'triangle':
      return (
        <svg {...common}>
          <path d="M6 1.3 11.1 10.5H0.9Z" fill="currentColor" />
        </svg>
      );
    case 'square':
      return (
        <svg {...common}>
          <rect x="2.2" y="2.2" width="7.6" height="7.6" fill="none" stroke="currentColor" strokeWidth="1.8" />
        </svg>
      );
    case 'cross':
      return (
        <svg {...common}>
          <path d="M2.2 2.2 9.8 9.8M9.8 2.2 2.2 9.8" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </svg>
      );
    case 'check':
      return (
        <svg {...common}>
          <path d="M2 6.4 4.9 9.2 10 3.4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    case 'hollow-diamond':
      return (
        <svg {...common}>
          <path d="M6 1.2 10.8 6 6 10.8 1.2 6Z" fill="none" stroke="currentColor" strokeWidth="1.8" />
        </svg>
      );
  }
}
