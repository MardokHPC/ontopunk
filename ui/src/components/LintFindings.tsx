import type { LintFinding } from '../lib/envelopes';
import { formatLintFinding } from '../lib/format';

// Structural lint findings (path:line: message) shown in place.
export function LintFindings({
  lint,
  title = 'Lint findings',
}: {
  lint: LintFinding[];
  title?: string;
}) {
  if (lint.length === 0) return null;
  return (
    <section className="panel" aria-label={title}>
      <div className="panel__head">
        <h3>{title}</h3>
        <span className="chip chip--missing">{lint.length} lint</span>
      </div>
      <ul className="lint-list">
        {lint.map((finding) => (
          <li key={`${finding.path}:${finding.line}:${finding.message}`} className="lint-finding">
            {formatLintFinding(finding)}
          </li>
        ))}
      </ul>
    </section>
  );
}
