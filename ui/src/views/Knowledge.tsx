import { useClient, useOutcome } from '../client';
import { EmptyState } from '../components/EmptyState';
import {
  BlockedOutcomePanel,
  BlockingErrorPanel,
  ViolationBanner,
} from '../components/ErrorPanel';
import { LoadingState } from '../components/LoadingState';
import type {
  KnowledgeInboxPayload,
  KnowledgeState,
  KnowledgeStatePayload,
} from '../lib/envelopes';
import { isKnowledgeInboxPayload, isKnowledgeStatePayload } from '../lib/envelopes';

const STATE_ORDER: KnowledgeState[] = [
  'proposed',
  'justified',
  'contested',
  'refuted',
  'superseded',
];

function stateCounts(payload: KnowledgeStatePayload): Record<KnowledgeState, number> {
  const counts: Record<KnowledgeState, number> = {
    proposed: 0,
    justified: 0,
    contested: 0,
    refuted: 0,
    superseded: 0,
  };
  for (const value of Object.values(payload.states)) counts[value] += 1;
  return counts;
}

// Pure gnosis view: computed states, yellow affected flag, proof handles and split impact.
export function KnowledgeView({ payload }: { payload: KnowledgeStatePayload }) {
  const ids = Object.keys(payload.states).sort();
  const affected = new Set(payload.affected);
  const counts = stateCounts(payload);
  const impactTargets = Object.keys(payload.impact).sort();
  return (
    <div className="stack">
      <div className="view-header">
        <div>
          <p className="eyebrow">Argumentation</p>
          <h1 className="view-title" tabIndex={-1}>
            Knowledge
          </h1>
          <p className="view-header__subtitle">
            {ids.length} statement{ids.length === 1 ? '' : 's'} · {counts.justified} justified ·{' '}
            {counts.contested} contested · {counts.refuted} refuted · {affected.size} affected
          </p>
        </div>
      </div>

      <section className="tiles" aria-label="Knowledge states">
        {STATE_ORDER.map((state) => (
          <div className="tile" key={state} data-knowledge-state={state}>
            <span className="tile__value">{counts[state]}</span>
            <span className="tile__label">
              <span className="eyebrow eyebrow--plain">{state}</span>
            </span>
            <span className="tile__desc">
              {state === 'justified'
                ? 'Accepted proof argument'
                : state === 'contested'
                  ? 'No accepted proof argument'
                  : state === 'proposed'
                    ? 'No proof object yet'
                    : state === 'refuted'
                      ? 'Rejected by a signed resolution'
                      : 'Replaced by an explicit supersedes link'}
            </span>
          </div>
        ))}
      </section>

      {ids.length === 0 ? (
        <EmptyState title="No gnosis knowledge statements">
          Knowledge pages with kind, id and evidence proofs appear here with their computed states.
        </EmptyState>
      ) : (
        <section className="panel" aria-label="Knowledge statements">
          <div className="panel__head">
            <div>
              <p className="eyebrow">Statements</p>
              <h2>Computed states</h2>
            </div>
            <span className="chip">{ids.length}</span>
          </div>
          <div className="table-wrap">
            <table className="reg">
              <thead>
                <tr>
                  <th scope="col">Statement</th>
                  <th scope="col">State</th>
                  <th scope="col">Affected</th>
                  <th scope="col">Proof handle</th>
                </tr>
              </thead>
              <tbody>
                {ids.map((id) => {
                  const state = payload.states[id];
                  const isAffected = affected.has(id);
                  return (
                    <tr key={id} data-knowledge-state={state}>
                      <td>
                        <code>{id}</code>
                      </td>
                      <td>
                        <span className="chip" title={state}>
                          {state}
                        </span>
                      </td>
                      <td>
                        {isAffected ? (
                          <span className="chip" title="Connected to the attacked cascade">
                            affected
                          </span>
                        ) : (
                          <span className="cell-muted">no</span>
                        )}
                      </td>
                      <td>
                        {payload.proofs[id] ? (
                          <code>{payload.proofs[id]}</code>
                        ) : (
                          <span className="cell-muted">none</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {impactTargets.length > 0 && (
        <section className="panel" aria-label="Doubt impact">
          <div className="panel__head">
            <div>
              <p className="eyebrow">Doubt impact</p>
              <h2>Red and yellow regions</h2>
            </div>
            <span className="chip">{impactTargets.length}</span>
          </div>
          <div className="stack">
            {impactTargets.map((target) => {
              const groups = payload.impact[target];
              return (
                <div key={target}>
                  <p>
                    <code>{target}</code>
                  </p>
                  <p className="cell-muted">
                    red: {groups.red.length > 0 ? groups.red.join(', ') : 'none'}
                  </p>
                  <p className="cell-muted">
                    yellow: {groups.yellow.length > 0 ? groups.yellow.join(', ') : 'none'}
                  </p>
                </div>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}

export function KnowledgeInboxView({ payload }: { payload: KnowledgeInboxPayload }) {
  const counts = payload.counts;
  return (
    <section className="panel" aria-label="Knowledge inbox">
      <div className="panel__head">
        <div>
          <p className="eyebrow">Attention</p>
          <h2>Knowledge inbox</h2>
        </div>
        <span className="chip">{counts.total}</span>
      </div>
      <p className="cell-muted">
        contested {counts.contested} · refuted {counts.refuted} · affected {counts.affected} ·
        proposed {counts.proposed}
      </p>
      <div className="stack">
        {(['contested', 'refuted', 'affected', 'proposed'] as const).map((key) => (
          <div key={key}>
            <h3>
              {key} ({payload.sections[key].length})
            </h3>
            {payload.sections[key].length === 0 ? (
              <p className="cell-muted">none</p>
            ) : (
              <ul>
                {payload.sections[key].map((id) => (
                  <li key={id}>
                    <code>{id}</code>
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}

export function KnowledgeScreen() {
  const client = useClient();
  const state = useOutcome(() => client.call('knowledge_state'), [
    client.refreshKey,
    client.repo,
  ]);
  const inbox = useOutcome(() => client.call('knowledge_inbox'), [
    client.refreshKey,
    client.repo,
  ]);
  if (state.outcome === null || inbox.outcome === null) {
    return <LoadingState label="Running onto knowledge state..." />;
  }
  if (state.outcome.kind === 'blocked') {
    return <BlockedOutcomePanel outcome={state.outcome} onRetry={state.reload} />;
  }
  if (inbox.outcome.kind === 'blocked') {
    return <BlockedOutcomePanel outcome={inbox.outcome} onRetry={inbox.reload} />;
  }
  if (state.outcome.kind === 'violation') {
    return (
      <ViolationBanner
        title="Knowledge state failed"
        message={state.outcome.message}
        stderr={state.outcome.stderr}
      />
    );
  }
  if (inbox.outcome.kind === 'violation') {
    return (
      <ViolationBanner
        title="Knowledge inbox failed"
        message={inbox.outcome.message}
        stderr={inbox.outcome.stderr}
      />
    );
  }
  if (!isKnowledgeStatePayload(state.outcome.payload)) {
    return (
      <BlockingErrorPanel
        title="Unexpected payload"
        message="The knowledge state call returned an envelope the app does not recognise."
      />
    );
  }
  if (!isKnowledgeInboxPayload(inbox.outcome.payload)) {
    return (
      <BlockingErrorPanel
        title="Unexpected payload"
        message="The knowledge inbox call returned an envelope the app does not recognise."
      />
    );
  }
  return (
    <div className="stack">
      <KnowledgeInboxView payload={inbox.outcome.payload} />
      <KnowledgeView payload={state.outcome.payload} />
    </div>
  );
}
