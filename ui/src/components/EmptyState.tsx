import type { ReactNode } from 'react';

// Explicit empty state: no view is ever left blank.
export function EmptyState({
  title,
  children,
  action,
}: {
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="empty-state" role="status">
      <p className="empty-state__title">{title}</p>
      {children && <p className="empty-state__copy">{children}</p>}
      {action && <div className="empty-state__action">{action}</div>}
    </div>
  );
}
