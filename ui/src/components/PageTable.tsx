import type { PageSummary } from '../lib/envelopes';
import { describeReason } from '../lib/format';
import { routeHref } from '../routes';
import { EmptyState } from './EmptyState';
import { StateBadge, StatusChip } from './StateBadge';

// "reg" table of pages: id, title, owner, header status, state badge, reasons.
export function PageTable({
  pages,
  emptyTitle,
  emptyText,
  showDomain = true,
}: {
  pages: PageSummary[];
  emptyTitle: string;
  emptyText?: string;
  showDomain?: boolean;
}) {
  if (pages.length === 0) {
    return (
      <EmptyState title={emptyTitle}>{emptyText !== undefined ? emptyText : null}</EmptyState>
    );
  }
  return (
    <div className="table-wrap">
      <table className="reg">
        <thead>
          <tr>
            <th scope="col">Id</th>
            <th scope="col">Title</th>
            {showDomain && <th scope="col">Domain</th>}
            <th scope="col">Owner</th>
            <th scope="col">Status</th>
            <th scope="col">State</th>
            <th scope="col">Reasons</th>
          </tr>
        </thead>
        <tbody>
          {pages.map((page) => (
            <tr
              key={page.id}
              className="is-clickable"
              onClick={() => {
                window.location.hash = routeHref({ name: 'page', pageId: page.id });
              }}
            >
              <td className="cell-mono">{page.id}</td>
              <td>
                <a
                  className="row-link"
                  href={routeHref({ name: 'page', pageId: page.id })}
                  onClick={(event) => event.stopPropagation()}
                >
                  {page.title ?? page.id}
                </a>
              </td>
              {showDomain && <td className="cell-mono">{page.domain}</td>}
              <td>{page.owner ?? <span className="cell-muted">not set</span>}</td>
              <td>
                <StatusChip status={page.status} />
              </td>
              <td>
                <StateBadge state={page.state} />
              </td>
              <td>
                {page.reasons.length === 0 ? (
                  <span className="cell-muted">—</span>
                ) : (
                  <ul className="reasons">
                    {page.reasons.map((reason) => (
                      <li key={reason} title={reason}>
                        {describeReason(reason)}
                      </li>
                    ))}
                  </ul>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
