import { useEffect, useState, type FormEvent } from 'react';
import { useClient, useOutcome } from '../client';
import { EmptyState } from '../components/EmptyState';
import {
  BlockedOutcomePanel,
  BlockingErrorPanel,
  InlineNotice,
  ViolationBanner,
} from '../components/ErrorPanel';
import { LoadingState } from '../components/LoadingState';
import type {
  KnowledgeEventPayload,
  KnowledgeInboxPayload,
  KnowledgeKey,
  KnowledgeState,
  KnowledgeStatePayload,
} from '../lib/envelopes';
import {
  isKnowledgeEventPayload,
  isKnowledgeInboxPayload,
  isKnowledgeKeysPayload,
  isKnowledgeStatePayload,
} from '../lib/envelopes';
import type { CallOutcome } from '../lib/results';

const HANDLE_RE = /^sha256:[0-9a-f]{64}$/;
const KP_ID_RE = /^kp:[a-z][a-z0-9-]*:[a-z][a-z0-9-]*:[a-z][a-z0-9-]*$/;
const MAX_EVENT_TEXT = 2000;
export const ACTOR_STORAGE_KEY = 'ontopunk.gnosis.actor';
export const LAST_DOUBT_STORAGE_KEY = 'ontopunk.gnosis.lastDoubt';

export interface LastDoubt {
  event: string;
  target: string;
}

export function readStoredActor(): string {
  try {
    if (typeof window === 'undefined') return '';
    const value = window.localStorage.getItem(ACTOR_STORAGE_KEY);
    return value !== null && HANDLE_RE.test(value) ? value : '';
  } catch {
    return '';
  }
}

export function storeActor(value: string): void {
  try {
    if (typeof window === 'undefined') return;
    window.localStorage.setItem(ACTOR_STORAGE_KEY, value);
  } catch {
    // Storage is optional; the selector still works for this session.
  }
}

export function rememberLastDoubt(event: string, target: string): void {
  try {
    if (typeof window === 'undefined') return;
    window.localStorage.setItem(
      LAST_DOUBT_STORAGE_KEY,
      JSON.stringify({ event, target }),
    );
  } catch {
    // Storage is optional; the same-tab state still prefills Resolve.
  }
}

export function readLastDoubt(): LastDoubt | null {
  try {
    if (typeof window === 'undefined') return null;
    const raw = window.localStorage.getItem(LAST_DOUBT_STORAGE_KEY);
    if (raw === null) return null;
    const parsed: unknown = JSON.parse(raw);
    if (typeof parsed !== 'object' || parsed === null) return null;
    const event = (parsed as Record<string, unknown>).event;
    const target = (parsed as Record<string, unknown>).target;
    if (typeof event !== 'string' || !HANDLE_RE.test(event)) return null;
    if (typeof target !== 'string' || target.length === 0) return null;
    return { event, target };
  } catch {
    return null;
  }
}

export function clearLastDoubt(): void {
  try {
    if (typeof window === 'undefined') return;
    window.localStorage.removeItem(LAST_DOUBT_STORAGE_KEY);
  } catch {
    // Storage is optional.
  }
}

function checkOptionalText(value: string, field: string): string | null {
  const trimmed = value.trim();
  if (trimmed.length === 0) return null;
  if (trimmed.length > MAX_EVENT_TEXT) return `${field} must be at most ${MAX_EVENT_TEXT} characters`;
  if (trimmed.startsWith('-')) return `${field} must not start with '-'`;
  if ([...trimmed].some((ch) => ch.charCodeAt(0) < 32 || ch.charCodeAt(0) === 127)) {
    return `${field} must not contain control characters`;
  }
  return null;
}

export function buildDoubtParams(values: {
  target: string;
  actor: string;
  reason: string;
  proof: string;
}): { params?: Record<string, unknown>; errors: string[] } {
  const errors: string[] = [];
  const target = values.target.trim();
  const actor = values.actor.trim();
  const proof = values.proof.trim();
  if (!KP_ID_RE.test(target)) errors.push('Target must be a kp: statement id.');
  if (!HANDLE_RE.test(actor)) errors.push('Actor must be a sha256: key fingerprint.');
  if (proof.length > 0 && !HANDLE_RE.test(proof)) {
    errors.push('Proof must be a sha256: handle or empty.');
  }
  const reasonError = checkOptionalText(values.reason, 'Reason');
  if (reasonError !== null) errors.push(reasonError + '.');
  if (errors.length > 0) return { errors };
  const params: Record<string, unknown> = { target, actor };
  const reason = values.reason.trim();
  if (reason.length > 0) params.reason = reason;
  if (proof.length > 0) params.proof = proof;
  return { params, errors };
}

export function buildResolveParams(values: {
  doubtId: string;
  actor: string;
  outcome: string;
  basis: string;
  evidence: string;
  note: string;
}): { params?: Record<string, unknown>; errors: string[] } {
  const errors: string[] = [];
  const doubtId = values.doubtId.trim();
  const actor = values.actor.trim();
  const evidence = values.evidence.trim();
  if (!HANDLE_RE.test(doubtId)) {
    errors.push('Doubt id must be the sha256: event id shown after Sign doubt.');
  }
  if (!HANDLE_RE.test(actor)) errors.push('Actor must be a sha256: key fingerprint.');
  if (!['withdrawn', 'cleared', 'refuted'].includes(values.outcome)) {
    errors.push('Outcome must be withdrawn, cleared or refuted.');
  }
  if (!['withdrawal', 'decision', 'evidence'].includes(values.basis)) {
    errors.push('Basis must be withdrawal, decision or evidence.');
  }
  if (evidence.length > 0 && !HANDLE_RE.test(evidence)) {
    errors.push('Evidence must be a sha256: handle or empty.');
  }
  const noteError = checkOptionalText(values.note, 'Note');
  if (noteError !== null) errors.push(noteError + '.');
  if (errors.length > 0) return { errors };
  const params: Record<string, unknown> = {
    doubt_id: doubtId,
    actor,
    outcome: values.outcome,
    basis: values.basis,
  };
  if (evidence.length > 0) params.evidence = evidence;
  const note = values.note.trim();
  if (note.length > 0) params.note = note;
  return { params, errors };
}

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

function ActionOutcome({ outcome }: { outcome: CallOutcome | null }) {
  if (outcome === null) return null;
  if (outcome.kind === 'ok') {
    if (
      isKnowledgeEventPayload(outcome.payload)
    ) {
      const payload: KnowledgeEventPayload = outcome.payload;
      return (
        <InlineNotice tone="success" title="Signed event recorded">
          <code>{payload.type}</code> {payload.event} {payload.created ? 'created' : 'already present'}{' '}
          for <code>{payload.target}</code>
        </InlineNotice>
      );
    }
    return null;
  }
  if (outcome.kind === 'violation') {
    return (
      <ViolationBanner
        title="Human action rejected"
        message={outcome.message}
        stderr={outcome.stderr}
      />
    );
  }
  return <BlockedOutcomePanel outcome={outcome} />;
}

export interface KnowledgeActionProps {
  onDoubt: (params: Record<string, unknown>) => Promise<CallOutcome>;
  onResolve: (params: Record<string, unknown>) => Promise<CallOutcome>;
  onDone?: () => void;
  keys?: KnowledgeKey[];
  actor?: string;
  onActorChange?: (actor: string) => void;
  keysNote?: string | null;
}

export function KnowledgeActionsView({
  onDoubt,
  onResolve,
  onDone,
  keys = [],
  actor = '',
  onActorChange,
  keysNote = null,
}: KnowledgeActionProps) {
  const [doubt, setDoubt] = useState({
    target: '',
    reason: '',
    proof: '',
  });
  const [resolve, setResolve] = useState(() => {
    const last = readLastDoubt();
    return {
      doubtId: last?.event ?? '',
      outcome: 'cleared',
      basis: 'decision',
      evidence: '',
      note: '',
    };
  });
  const [lastDoubt, setLastDoubt] = useState<LastDoubt | null>(() => readLastDoubt());
  const [doubtErrors, setDoubtErrors] = useState<string[]>([]);
  const [resolveErrors, setResolveErrors] = useState<string[]>([]);
  const [doubtOutcome, setDoubtOutcome] = useState<CallOutcome | null>(null);
  const [resolveOutcome, setResolveOutcome] = useState<CallOutcome | null>(null);
  const [pending, setPending] = useState<'doubt' | 'resolve' | null>(null);
  const humanKeys = keys.filter((key) => key.role === 'human');
  const effectiveActor = humanKeys.some((key) => key.fingerprint === actor)
    ? actor
    : (humanKeys[0]?.fingerprint ?? actor);
  const selectedKeyIndex = Math.max(
    0,
    humanKeys.findIndex((key) => key.fingerprint === effectiveActor),
  );

  const submitDoubt = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const built = buildDoubtParams({ ...doubt, actor: effectiveActor });
    setDoubtErrors(built.errors);
    setDoubtOutcome(null);
    if (built.params === undefined) return;
    setPending('doubt');
    const outcome = await onDoubt(built.params);
    setPending(null);
    setDoubtOutcome(outcome);
    if (outcome.kind === 'ok' && isKnowledgeEventPayload(outcome.payload)) {
      const signed = { event: outcome.payload.event, target: outcome.payload.target };
      setLastDoubt(signed);
      rememberLastDoubt(signed.event, signed.target);
      setResolve((current) => ({ ...current, doubtId: signed.event }));
      onDone?.();
    }
  };

  const submitResolve = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const built = buildResolveParams({ ...resolve, actor: effectiveActor });
    setResolveErrors(built.errors);
    setResolveOutcome(null);
    if (built.params === undefined) return;
    setPending('resolve');
    const outcome = await onResolve(built.params);
    setPending(null);
    setResolveOutcome(outcome);
    if (outcome.kind === 'ok') {
      if (isKnowledgeEventPayload(outcome.payload)) {
        clearLastDoubt();
        setLastDoubt(null);
        setResolve((current) => ({ ...current, doubtId: '' }));
      }
      onDone?.();
    }
  };

  return (
    <section className="panel" aria-label="Human knowledge actions">
      <div className="panel__head">
        <div>
          <p className="eyebrow">Human decisions</p>
          <h2>Doubt and resolve</h2>
        </div>
      </div>
      <div className="knowledge-key-bar knowledge-key-bar--compact">
        {humanKeys.length > 1 ? (
          <div className="field">
            <label className="field__label" htmlFor="knowledge-actor">
              Signing key
            </label>
            <select
              id="knowledge-actor"
              className="select"
              value={String(selectedKeyIndex)}
              onChange={(event) => {
                const chosen = humanKeys[Number(event.target.value)];
                if (chosen !== undefined) onActorChange?.(chosen.fingerprint);
              }}
            >
              {humanKeys.map((key, index) => (
                <option key={key.fingerprint} value={String(index)}>
                  {key.label || `Human key ${index + 1}`}
                </option>
              ))}
            </select>
          </div>
        ) : humanKeys.length === 1 ? (
          <p className="knowledge-signing-as">
            Signing as <strong>{humanKeys[0].label || 'human key'}</strong>
          </p>
        ) : (
          <p className="field__hint">
            {keysNote ?? 'No human signing key found in gnosis-keys/.'}
          </p>
        )}
        {humanKeys.length > 1 && keysNote !== null && (
          <p className="field__hint">{keysNote}</p>
        )}
      </div>
      <div className="grid grid--two">
        <form className="stack" noValidate onSubmit={(event) => void submitDoubt(event)}>
          <h3>Doubt a statement</h3>
          <div className="field">
            <label className="field__label" htmlFor="knowledge-doubt-target">
              Statement id
            </label>
            <input
              id="knowledge-doubt-target"
              className="input"
              value={doubt.target}
              placeholder="kp:claim:demo:x"
              onChange={(event) => setDoubt({ ...doubt, target: event.target.value })}
            />
          </div>
          <div className="field">
            <label className="field__label" htmlFor="knowledge-doubt-reason">
              Reason (optional)
            </label>
            <input
              id="knowledge-doubt-reason"
              className="input"
              value={doubt.reason}
              onChange={(event) => setDoubt({ ...doubt, reason: event.target.value })}
            />
          </div>
          <div className="field">
            <label className="field__label" htmlFor="knowledge-doubt-proof">
              Undercut proof handle (optional)
            </label>
            <input
              id="knowledge-doubt-proof"
              className="input"
              value={doubt.proof}
              placeholder="sha256:..."
              onChange={(event) => setDoubt({ ...doubt, proof: event.target.value })}
            />
          </div>
          {doubtErrors.length > 0 && (
            <ul className="field__error" role="alert">
              {doubtErrors.map((error) => (
                <li key={error}>{error}</li>
              ))}
            </ul>
          )}
          <button
            type="submit"
            className="btn btn--primary"
            disabled={pending !== null || effectiveActor === ''}
          >
            {pending === 'doubt' ? 'Signing doubt...' : 'Sign doubt'}
          </button>
          <ActionOutcome outcome={doubtOutcome} />
        </form>

        <form className="stack" noValidate onSubmit={(event) => void submitResolve(event)}>
          <h3>Resolve a doubt</h3>
          <div className="field">
            <label className="field__label" htmlFor="knowledge-resolve-doubt">
              Doubt to resolve
            </label>
            <input
              id="knowledge-resolve-doubt"
              className="input"
              value={resolve.doubtId}
              placeholder="Filled automatically after Sign doubt"
              onChange={(event) => setResolve({ ...resolve, doubtId: event.target.value })}
            />
            {lastDoubt !== null && resolve.doubtId === lastDoubt.event && (
              <p className="field__hint">
                Last signed doubt for <code>{lastDoubt.target}</code> is prefilled.
              </p>
            )}
          </div>
          <div className="field">
            <label className="field__label" htmlFor="knowledge-resolve-outcome">
              Outcome
            </label>
            <select
              id="knowledge-resolve-outcome"
              className="input"
              value={resolve.outcome}
              onChange={(event) => setResolve({ ...resolve, outcome: event.target.value })}
            >
              <option value="cleared">cleared</option>
              <option value="refuted">refuted</option>
              <option value="withdrawn">withdrawn</option>
            </select>
          </div>
          <div className="field">
            <label className="field__label" htmlFor="knowledge-resolve-basis">
              Basis
            </label>
            <select
              id="knowledge-resolve-basis"
              className="input"
              value={resolve.basis}
              onChange={(event) => setResolve({ ...resolve, basis: event.target.value })}
            >
              <option value="decision">decision</option>
              <option value="evidence">evidence</option>
              <option value="withdrawal">withdrawal</option>
            </select>
          </div>
          <div className="field">
            <label className="field__label" htmlFor="knowledge-resolve-evidence">
              Evidence handle (optional)
            </label>
            <input
              id="knowledge-resolve-evidence"
              className="input"
              value={resolve.evidence}
              placeholder="sha256:..."
              onChange={(event) => setResolve({ ...resolve, evidence: event.target.value })}
            />
          </div>
          <div className="field">
            <label className="field__label" htmlFor="knowledge-resolve-note">
              Note (optional)
            </label>
            <input
              id="knowledge-resolve-note"
              className="input"
              value={resolve.note}
              onChange={(event) => setResolve({ ...resolve, note: event.target.value })}
            />
          </div>
          {resolveErrors.length > 0 && (
            <ul className="field__error" role="alert">
              {resolveErrors.map((error) => (
                <li key={error}>{error}</li>
              ))}
            </ul>
          )}
          <button
            type="submit"
            className="btn btn--primary"
            disabled={pending !== null || effectiveActor === ''}
          >
            {pending === 'resolve' ? 'Signing resolution...' : 'Sign resolution'}
          </button>
          <ActionOutcome outcome={resolveOutcome} />
        </form>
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
  const keysOutcome = useOutcome(() => client.call('knowledge_keys'), [
    client.refreshKey,
    client.repo,
  ]);
  const [storedActor, setStoredActor] = useState<string>(() => readStoredActor());

  const keysPayload =
    keysOutcome.outcome !== null &&
    keysOutcome.outcome.kind === 'ok' &&
    isKnowledgeKeysPayload(keysOutcome.outcome.payload)
      ? keysOutcome.outcome.payload
      : null;
  const keys = keysPayload?.keys ?? [];
  const humanKeys = keys.filter((key) => key.role === 'human');
  const currentActor = humanKeys.some((key) => key.fingerprint === storedActor)
    ? storedActor
    : (humanKeys[0]?.fingerprint ?? storedActor);

  useEffect(() => {
    if (keysPayload === null) return;
    const humans = keysPayload.keys.filter((key) => key.role === 'human');
    if (humans.length === 0) return;
    if (humans.some((key) => key.fingerprint === storedActor)) return;
    const next = humans[0].fingerprint;
    setStoredActor(next);
    storeActor(next);
  }, [keysPayload, storedActor]);

  let keysNote: string | null = null;
  if (keysOutcome.outcome === null) {
    keysNote = 'Loading local gnosis keys...';
  } else if (keysOutcome.outcome.kind === 'blocked') {
    keysNote = keysOutcome.outcome.message;
  } else if (keysOutcome.outcome.kind === 'violation') {
    keysNote = keysOutcome.outcome.message;
  } else if (keysPayload === null) {
    keysNote = 'The knowledge keys call returned an unexpected payload.';
  } else if (humanKeys.length === 0) {
    keysNote =
      keys.length === 0
        ? 'No gnosis keys found in gnosis-keys/.'
        : 'No human key in gnosis-keys/ (only non-human roles exist).';
  }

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
      <KnowledgeActionsView
        keys={keys}
        actor={currentActor}
        keysNote={keysNote}
        onActorChange={(next) => {
          setStoredActor(next);
          storeActor(next);
        }}
        onDoubt={(params) => client.call('knowledge_doubt', params)}
        onResolve={(params) => client.call('knowledge_resolve', params)}
        onDone={() => {
          state.reload();
          inbox.reload();
          keysOutcome.reload();
          client.refresh();
        }}
      />
      <KnowledgeView payload={state.outcome.payload} />
    </div>
  );
}
