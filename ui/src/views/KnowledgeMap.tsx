import { useEffect, useMemo, useState, type FormEvent } from 'react';
import {
  Background,
  Controls,
  Handle,
  MiniMap,
  Position,
  ReactFlow,
  type NodeProps,
  type ReactFlowInstance,
} from '@xyflow/react';
import { useClient, useOutcome } from '../client';
import { EmptyState } from '../components/EmptyState';
import {
  BlockedOutcomePanel,
  BlockingErrorPanel,
  InlineNotice,
  ViolationBanner,
} from '../components/ErrorPanel';
import { LoadingState } from '../components/LoadingState';
import { StateShape } from '../components/StateShape';
import {
  isKnowledgeEventPayload,
  isKnowledgeGraphPayload,
  isKnowledgeKeysPayload,
  type KnowledgeGraphPayload,
  type KnowledgeKey,
  type KnowledgeState,
} from '../lib/envelopes';
import type { CallOutcome } from '../lib/results';
import {
  buildKnowledgeGraph,
  knowledgeStateLabel,
  type KnowledgeFlowEdge,
  type KnowledgeFlowNode,
} from '../graph/knowledgeGraph';
import {
  buildDoubtParams,
  buildResolveParams,
  clearLastDoubt,
  readLastDoubt,
  readStoredActor,
  rememberLastDoubt,
  storeActor,
  type LastDoubt,
} from './Knowledge';
import { routeHref } from '../routes';

// Summary chips: the five states plus the separate affected qualifier.
const SUMMARY_STATES: KnowledgeState[] = [
  'justified',
  'contested',
  'refuted',
  'proposed',
  'superseded',
];

function KnowledgeFlowNodeView({ data }: NodeProps<KnowledgeFlowNode>) {
  if (data.kind !== 'knowledge') return null;
  return (
    <>
      <Handle type="target" position={Position.Left} isConnectable={false} />
      <div className="knowledge-node__top">
        <span className="knowledge-node__kind">{data.statementKind}</span>
        {data.doubtful && <span className="knowledge-node__flag knowledge-node__flag--doubt">doubted</span>}
        {data.affected && (
          <span className="knowledge-node__flag knowledge-node__flag--affected">affected</span>
        )}
      </div>
      <div className="knowledge-node__title">{data.title}</div>
      <div className="knowledge-node__meta">
        <span className="knowledge-node__state">
          <StateShape shape={data.shape} size={11} />
          {knowledgeStateLabel(data.state, data.affected)}
        </span>
        {data.proof !== null && (
          <span className="knowledge-node__proof" title={data.proof}>
            proof
          </span>
        )}
      </div>
      <div className="knowledge-node__id" title={data.statementId}>
        {data.local}
      </div>
      <Handle type="source" position={Position.Right} isConnectable={false} />
    </>
  );
}

export const KNOWLEDGE_FLOW_NODE_TYPES = {
  knowledge: KnowledgeFlowNodeView,
};

function stateCounts(payload: KnowledgeGraphPayload): Record<KnowledgeState, number> {
  const counts: Record<KnowledgeState, number> = {
    proposed: 0,
    justified: 0,
    contested: 0,
    refuted: 0,
    superseded: 0,
  };
  for (const node of payload.nodes) counts[node.state] += 1;
  return counts;
}

function minimapColor(node: KnowledgeFlowNode): string {
  const data = node.data;
  if (data.affected) return 'var(--amber)';
  if (data.state === 'contested' || data.state === 'refuted') return 'var(--red)';
  if (data.state === 'justified') return 'var(--ok)';
  return 'var(--muted)';
}

export function ImpactPanel({
  payload,
  selectedId,
  onSelect,
}: {
  payload: KnowledgeGraphPayload;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
}) {
  const entries = Object.entries(payload.impact).sort(([a], [b]) =>
    a < b ? -1 : a > b ? 1 : 0,
  );
  return (
    <section className="panel" aria-label="Doubt propagation">
      <div className="panel__head">
        <div>
          <p className="eyebrow">Doubt propagation</p>
          <h2>Active cascades</h2>
        </div>
        <span className="chip">{entries.length}</span>
      </div>
      {entries.length === 0 ? (
        <p className="field__hint">
          No open doubt. Sign a Doubt in the Knowledge tab and the red and yellow cascade will light
          up here.
        </p>
      ) : (
        <div className="stack stack--tight">
          {entries.map(([target, groups]) => (
            <div className="knowledge-impact" key={target}>
              <button
                type="button"
                className="knowledge-impact__target"
                aria-pressed={selectedId === target}
                onClick={() => onSelect(selectedId === target ? null : target)}
              >
                {target}
              </button>
              <p className="knowledge-impact__counts">
                <span className="knowledge-impact__red">red {groups.red.length}</span>
                <span className="knowledge-impact__yellow">yellow {groups.yellow.length}</span>
              </p>
              <p className="knowledge-impact__list">
                <span className="knowledge-impact__red">red:</span> {groups.red.join(', ') || 'none'}
              </p>
              <p className="knowledge-impact__list">
                <span className="knowledge-impact__yellow">yellow:</span>{' '}
                {groups.yellow.join(', ') || 'none'}
              </p>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

export function NodeDetails({
  payload,
  selectedId,
  onSelect,
}: {
  payload: KnowledgeGraphPayload;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
}) {
  const ordered = useMemo(
    () =>
      [...payload.nodes].sort((a, b) =>
        a.id < b.id ? -1 : a.id > b.id ? 1 : 0,
      ),
    [payload.nodes],
  );
  const node = selectedId === null ? null : ordered.find((item) => item.id === selectedId) ?? null;
  const edges = useMemo(
    () =>
      node === null
        ? []
        : payload.edges.filter((edge) => edge.source === node.id || edge.target === node.id),
    [payload.edges, node],
  );
  return (
    <section className="panel" aria-label="Statement details">
      <div className="panel__head">
        <div>
          <p className="eyebrow">Inspector</p>
          <h2>Statement details</h2>
        </div>
      </div>
      <div className="field">
        <label className="field__label" htmlFor="knowledge-map-select">
          Statement
        </label>
        <select
          id="knowledge-map-select"
          className="select"
          value={selectedId ?? ''}
          onChange={(event) => onSelect(event.target.value === '' ? null : event.target.value)}
        >
          <option value="">Select a statement...</option>
          {ordered.map((item) => (
            <option key={item.id} value={item.id}>
              {item.id}
            </option>
          ))}
        </select>
      </div>
      {node === null ? (
        <p className="field__hint">
          Click a node or pick a statement to inspect its state, proof handle, evidence and links.
        </p>
      ) : (
        <div className="knowledge-details">
          <p className="knowledge-details__title">{node.title}</p>
          <p>
            <code>{node.id}</code>
          </p>
          <p className="knowledge-details__chips">
            <span className="chip">{node.kind}</span>
            <span className="chip">{knowledgeStateLabel(node.state, node.affected)}</span>
            {node.affected && <span className="chip knowledge-chip--affected">affected</span>}
          </p>
          <dl className="knowledge-details__dl">
            <dt>Proof handle</dt>
            <dd>{node.proof === null ? 'none yet' : <code>{node.proof}</code>}</dd>
            <dt>Evidence manifest</dt>
            <dd>{node.evidence === null ? 'none' : <code>{node.evidence}</code>}</dd>
          </dl>
          <div>
            <p className="field__label">Links ({edges.length})</p>
            {edges.length === 0 ? (
              <p className="field__hint">No declared links on this statement.</p>
            ) : (
              <ul className="knowledge-details__links">
                {edges.map((edge) => {
                  const outgoing = edge.source === node.id;
                  return (
                    <li key={edge.id}>
                      <span className="knowledge-details__relation">{edge.relation}</span>{' '}
                      {outgoing ? 'to' : 'from'}{' '}
                      <button
                        type="button"
                        className="link-button"
                        onClick={() => onSelect(outgoing ? edge.target : edge.source)}
                      >
                        {outgoing ? edge.target : edge.source}
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
          <p className="field__hint">
            Need to sign? <a href={routeHref({ name: 'knowledge' })}>Open Knowledge</a>.
          </p>
        </div>
      )}
    </section>
  );
}

export interface KnowledgeMapDoubtProps {
  selectedId: string | null;
  keys: KnowledgeKey[];
  actor: string;
  keysNote: string | null;
  onActorChange: (actor: string) => void;
  onDoubt: (params: Record<string, unknown>) => Promise<CallOutcome>;
  onDone: () => void;
}

function MapDoubtOutcome({ outcome }: { outcome: CallOutcome | null }) {
  if (outcome === null) return null;
  if (outcome.kind === 'ok') {
    if (isKnowledgeEventPayload(outcome.payload)) {
      return (
        <InlineNotice tone="success" title="Doubt signed from the map">
          <code>{outcome.payload.type}</code> for <code>{outcome.payload.target}</code>{' '}
          {outcome.payload.created ? 'created' : 'already present'}. The Resolve form in{' '}
          <a href={routeHref({ name: 'knowledge' })}>Knowledge</a> is prefilled.
        </InlineNotice>
      );
    }
    return null;
  }
  if (outcome.kind === 'violation') {
    return (
      <ViolationBanner
        title="Doubt rejected"
        message={outcome.message}
        stderr={outcome.stderr}
      />
    );
  }
  return <BlockedOutcomePanel outcome={outcome} />;
}

export function KnowledgeMapDoubtPanel({
  selectedId,
  keys,
  actor,
  keysNote,
  onActorChange,
  onDoubt,
  onDone,
}: KnowledgeMapDoubtProps) {
  const [reason, setReason] = useState('');
  const [proof, setProof] = useState('');
  const [errors, setErrors] = useState<string[]>([]);
  const [outcome, setOutcome] = useState<CallOutcome | null>(null);
  const [pending, setPending] = useState(false);
  const humanKeys = keys.filter((key) => key.role === 'human');
  const effectiveActor = humanKeys.some((key) => key.fingerprint === actor)
    ? actor
    : (humanKeys[0]?.fingerprint ?? actor);
  const selectedKeyIndex = Math.max(
    0,
    humanKeys.findIndex((key) => key.fingerprint === effectiveActor),
  );

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const built = buildDoubtParams({
      target: selectedId ?? '',
      actor: effectiveActor,
      reason,
      proof,
    });
    setErrors(built.errors);
    setOutcome(null);
    if (built.params === undefined) return;
    setPending(true);
    const result = await onDoubt(built.params);
    setPending(false);
    setOutcome(result);
    if (result.kind === 'ok' && isKnowledgeEventPayload(result.payload)) {
      rememberLastDoubt(result.payload.event, result.payload.target);
      setReason('');
      setProof('');
      onDone();
    }
  };

  return (
    <section className="panel" aria-label="Sign a doubt from the map">
      <div className="panel__head">
        <div>
          <p className="eyebrow">Quick action</p>
          <h2>Sign a doubt</h2>
        </div>
      </div>
      <div className="knowledge-key-bar knowledge-key-bar--compact">
        {humanKeys.length > 1 ? (
          <div className="field">
            <label className="field__label" htmlFor="knowledge-map-actor">
              Signing key
            </label>
            <select
              id="knowledge-map-actor"
              className="select"
              value={String(selectedKeyIndex)}
              onChange={(event) => {
                const chosen = humanKeys[Number(event.target.value)];
                if (chosen !== undefined) onActorChange(chosen.fingerprint);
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
      {selectedId === null ? (
        <p className="field__hint">
          Click a statement node or choose it in Statement details to doubt it from the map.
        </p>
      ) : (
        <form className="stack stack--tight" noValidate onSubmit={(event) => void submit(event)}>
          <div className="field">
            <span className="field__label">Statement target</span>
            <p className="knowledge-doubt-target">
              <code>{selectedId}</code>
            </p>
          </div>
          <div className="field">
            <label className="field__label" htmlFor="knowledge-map-reason">
              Reason (optional)
            </label>
            <input
              id="knowledge-map-reason"
              className="input"
              value={reason}
              onChange={(event) => setReason(event.target.value)}
            />
          </div>
          <div className="field">
            <label className="field__label" htmlFor="knowledge-map-proof">
              Undercut proof handle (optional)
            </label>
            <input
              id="knowledge-map-proof"
              className="input"
              value={proof}
              placeholder="sha256:..."
              onChange={(event) => setProof(event.target.value)}
            />
          </div>
          {errors.length > 0 && (
            <ul className="field__error" role="alert">
              {errors.map((error) => (
                <li key={error}>{error}</li>
              ))}
            </ul>
          )}
          <button
            type="submit"
            className="btn btn--primary"
            disabled={pending || effectiveActor === ''}
          >
            {pending ? 'Signing doubt...' : 'Sign doubt'}
          </button>
          <MapDoubtOutcome outcome={outcome} />
        </form>
      )}
    </section>
  );
}

export interface KnowledgeMapResolveProps {
  lastDoubt: LastDoubt | null;
  keys: KnowledgeKey[];
  actor: string;
  keysNote: string | null;
  onActorChange: (actor: string) => void;
  onResolve: (params: Record<string, unknown>) => Promise<CallOutcome>;
  onDone: () => void;
}

function MapResolveOutcome({ outcome }: { outcome: CallOutcome | null }) {
  if (outcome === null) return null;
  if (outcome.kind === 'ok') {
    if (isKnowledgeEventPayload(outcome.payload)) {
      return (
        <InlineNotice tone="success" title="Resolution signed from the map">
          <code>{outcome.payload.type}</code> for <code>{outcome.payload.target}</code>{' '}
          {outcome.payload.created ? 'created' : 'already present'}.
        </InlineNotice>
      );
    }
    return null;
  }
  if (outcome.kind === 'violation') {
    return (
      <ViolationBanner
        title="Resolution rejected"
        message={outcome.message}
        stderr={outcome.stderr}
      />
    );
  }
  return <BlockedOutcomePanel outcome={outcome} />;
}

export function KnowledgeMapResolvePanel({
  lastDoubt,
  keys,
  actor,
  keysNote,
  onActorChange,
  onResolve,
  onDone,
}: KnowledgeMapResolveProps) {
  const [outcomeChoice, setOutcomeChoice] = useState('cleared');
  const [basis, setBasis] = useState('decision');
  const [evidence, setEvidence] = useState('');
  const [note, setNote] = useState('');
  const [errors, setErrors] = useState<string[]>([]);
  const [outcome, setOutcome] = useState<CallOutcome | null>(null);
  const [pending, setPending] = useState(false);
  const humanKeys = keys.filter((key) => key.role === 'human');
  const effectiveActor = humanKeys.some((key) => key.fingerprint === actor)
    ? actor
    : (humanKeys[0]?.fingerprint ?? actor);
  const selectedKeyIndex = Math.max(
    0,
    humanKeys.findIndex((key) => key.fingerprint === effectiveActor),
  );

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (lastDoubt === null) return;
    const built = buildResolveParams({
      doubtId: lastDoubt.event,
      actor: effectiveActor,
      outcome: outcomeChoice,
      basis,
      evidence,
      note,
    });
    setErrors(built.errors);
    setOutcome(null);
    if (built.params === undefined) return;
    setPending(true);
    const result = await onResolve(built.params);
    setPending(false);
    setOutcome(result);
    if (result.kind === 'ok') {
      clearLastDoubt();
      setEvidence('');
      setNote('');
      onDone();
    }
  };

  return (
    <section className="panel" aria-label="Resolve a doubt from the map">
      <div className="panel__head">
        <div>
          <p className="eyebrow">Quick action</p>
          <h2>Resolve a doubt</h2>
        </div>
      </div>
      <div className="knowledge-key-bar knowledge-key-bar--compact">
        {humanKeys.length > 1 ? (
          <div className="field">
            <label className="field__label" htmlFor="knowledge-map-resolve-actor">
              Signing key
            </label>
            <select
              id="knowledge-map-resolve-actor"
              className="select"
              value={String(selectedKeyIndex)}
              onChange={(event) => {
                const chosen = humanKeys[Number(event.target.value)];
                if (chosen !== undefined) onActorChange(chosen.fingerprint);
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
      </div>
      {lastDoubt === null ? (
        <p className="field__hint">
          No signed doubt waiting. Sign a doubt here or in Knowledge and it will be ready to
          resolve here.
        </p>
      ) : (
        <form className="stack stack--tight" noValidate onSubmit={(event) => void submit(event)}>
          <div className="field">
            <span className="field__label">Doubt waiting</span>
            <p className="knowledge-doubt-target">
              <code>{lastDoubt.target}</code>
            </p>
          </div>
          <div className="field">
            <label className="field__label" htmlFor="knowledge-map-resolve-outcome">
              Outcome
            </label>
            <select
              id="knowledge-map-resolve-outcome"
              className="input"
              value={outcomeChoice}
              onChange={(event) => setOutcomeChoice(event.target.value)}
            >
              <option value="cleared">cleared</option>
              <option value="refuted">refuted</option>
              <option value="withdrawn">withdrawn</option>
            </select>
          </div>
          <div className="field">
            <label className="field__label" htmlFor="knowledge-map-resolve-basis">
              Basis
            </label>
            <select
              id="knowledge-map-resolve-basis"
              className="input"
              value={basis}
              onChange={(event) => setBasis(event.target.value)}
            >
              <option value="decision">decision</option>
              <option value="evidence">evidence</option>
              <option value="withdrawal">withdrawal</option>
            </select>
          </div>
          <div className="field">
            <label className="field__label" htmlFor="knowledge-map-resolve-evidence">
              Evidence handle (optional)
            </label>
            <input
              id="knowledge-map-resolve-evidence"
              className="input"
              value={evidence}
              placeholder="sha256:..."
              onChange={(event) => setEvidence(event.target.value)}
            />
          </div>
          <div className="field">
            <label className="field__label" htmlFor="knowledge-map-resolve-note">
              Note (optional)
            </label>
            <input
              id="knowledge-map-resolve-note"
              className="input"
              value={note}
              onChange={(event) => setNote(event.target.value)}
            />
          </div>
          {errors.length > 0 && (
            <ul className="field__error" role="alert">
              {errors.map((error) => (
                <li key={error}>{error}</li>
              ))}
            </ul>
          )}
          <button
            type="submit"
            className="btn btn--primary"
            disabled={pending || effectiveActor === ''}
          >
            {pending ? 'Signing resolution...' : 'Sign resolution'}
          </button>
        </form>
      )}
      <MapResolveOutcome outcome={outcome} />
    </section>
  );
}

export function KnowledgeMapLegend() {
  return (
    <section className="panel" aria-label="Knowledge map legend">
      <div className="legend" aria-label="Knowledge map legend">
        <div className="legend__group">
          <p className="legend__title">Statements</p>
          <div className="legend__item">
            <span className="knowledge-legend-swatch knowledge-legend-swatch--justified" aria-hidden="true">
              <StateShape shape="circle" size={10} />
              justified
            </span>
            <span>Accepted proof, green</span>
          </div>
          <div className="legend__item">
            <span className="knowledge-legend-swatch knowledge-legend-swatch--affected" aria-hidden="true">
              <StateShape shape="diamond" size={10} />
              affected
            </span>
            <span>Justified but in an attacked cascade, yellow</span>
          </div>
          <div className="legend__item">
            <span className="knowledge-legend-swatch knowledge-legend-swatch--contested" aria-hidden="true">
              <StateShape shape="triangle" size={10} />
              contested
            </span>
            <span>No accepted proof, red</span>
          </div>
          <div className="legend__item">
            <span className="knowledge-legend-swatch knowledge-legend-swatch--refuted" aria-hidden="true">
              <StateShape shape="cross" size={10} />
              refuted
            </span>
            <span>Rejected by a signed resolution, deep red</span>
          </div>
          <div className="legend__item">
            <span className="knowledge-legend-swatch knowledge-legend-swatch--proposed" aria-hidden="true">
              <StateShape shape="square" size={10} />
              proposed
            </span>
            <span>No proof object yet, dashed grey</span>
          </div>
          <div className="legend__item">
            <span className="knowledge-legend-swatch knowledge-legend-swatch--superseded" aria-hidden="true">
              <StateShape shape="hollow-diamond" size={10} />
              superseded
            </span>
            <span>Replaced by a green supersedes link, muted</span>
          </div>
        </div>
        <div className="legend__group">
          <p className="legend__title">Links</p>
          <div className="legend__item">
            <span className="knowledge-legend-line knowledge-legend-line--derived" aria-hidden="true" />
            <span>derived_from proof edge; red/yellow follows the target cascade</span>
          </div>
          <div className="legend__item">
            <span className="knowledge-legend-line knowledge-legend-line--contradicts" aria-hidden="true" />
            <span>contradicts: symmetric conflict</span>
          </div>
          <div className="legend__item">
            <span className="knowledge-legend-line knowledge-legend-line--supersedes" aria-hidden="true" />
            <span>supersedes: green source replaces target</span>
          </div>
          <div className="legend__item">
            <span className="knowledge-legend-line knowledge-legend-line--supports" aria-hidden="true" />
            <span>supports / quotes: corroboration and reference, never proof</span>
          </div>
          <div className="legend__item">
            <span className="knowledge-legend-line knowledge-legend-line--structural" aria-hidden="true" />
            <span>about / answers / objects_to / broader / part_of</span>
          </div>
        </div>
        <p className="field__hint">
          Read-only map: premises on the left, derived statements to the right. A doubt propagates
          to statements derived from the doubted node (not to its premises), so doubt a premise to
          see the red/yellow cascade. Animated links are in an active cascade. Click a statement
          to inspect it; Doubt and Resolve are signed here or in the Knowledge tab.
        </p>
      </div>
    </section>
  );
}

export function KnowledgeMapBoard({
  payload,
  selectedId,
  onSelect,
  keys,
  actor,
  keysNote,
  onActorChange,
  onDoubt,
  onDone,
  lastDoubt,
  onResolve,
  onResolveDone,
}: {
  payload: KnowledgeGraphPayload;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  keys: KnowledgeKey[];
  actor: string;
  keysNote: string | null;
  onActorChange: (actor: string) => void;
  onDoubt: (params: Record<string, unknown>) => Promise<CallOutcome>;
  onDone: () => void;
  lastDoubt: LastDoubt | null;
  onResolve: (params: Record<string, unknown>) => Promise<CallOutcome>;
  onResolveDone: () => void;
}) {
  const [instance, setInstance] = useState<ReactFlowInstance<KnowledgeFlowNode, KnowledgeFlowEdge> | null>(
    null,
  );
  const [legendOpen, setLegendOpen] = useState(false);
  const model = useMemo(
    () => buildKnowledgeGraph(payload, { selectedId }),
    [payload, selectedId],
  );
  const counts = useMemo(() => stateCounts(payload), [payload]);
  const activeDoubts = Object.keys(payload.impact).length;
  const affectedCount = payload.nodes.filter((node) => node.affected).length;

  return (
    <div className="graph-layout knowledge-map-layout">
      <aside
        className={`knowledge-legend-rail${legendOpen ? ' knowledge-legend-rail--open' : ''}`}
        aria-label="Knowledge map legend rail"
      >
        <button
          type="button"
          className="knowledge-legend-toggle"
          aria-expanded={legendOpen}
          aria-controls="knowledge-legend-content"
          onClick={() => setLegendOpen((open) => !open)}
        >
          {legendOpen ? 'Hide legend' : 'Legend'}
        </button>
        {legendOpen && (
          <div className="knowledge-legend-content" id="knowledge-legend-content">
            <KnowledgeMapLegend />
          </div>
        )}
      </aside>
      <div className="stack stack--tight knowledge-map-main">
        <div className="graph-toolbar knowledge-map-toolbar">
          <span className="graph-counts">
            {payload.nodes.length} statement{payload.nodes.length === 1 ? '' : 's'} ·{' '}
            {payload.edges.length} link{payload.edges.length === 1 ? '' : 's'} ·{' '}
            {affectedCount} affected · {activeDoubts} active doubt{activeDoubts === 1 ? '' : 's'}
          </span>
          <button
            type="button"
            className="btn btn--small"
            disabled={instance === null}
            onClick={() => instance?.fitView({ padding: 0.2 })}
          >
            Fit view
          </button>
          <a className="btn btn--small" href={routeHref({ name: 'knowledge' })}>
            Knowledge actions
          </a>
        </div>
        <div className="knowledge-state-strip" aria-label="Statement state counts">
          {SUMMARY_STATES.map((state) => (
            <span className={`knowledge-state-chip knowledge-state-chip--${state}`} key={state}>
              {state} <strong>{counts[state]}</strong>
            </span>
          ))}
          <span className="knowledge-state-chip knowledge-state-chip--affected">
            affected <strong>{affectedCount}</strong>
          </span>
        </div>
        <div className="graph-canvas-wrap knowledge-map-canvas onto-graph">
          <div className="graph-canvas">
            <ReactFlow
              nodes={model.nodes}
              edges={model.edges}
              nodeTypes={KNOWLEDGE_FLOW_NODE_TYPES}
              nodesDraggable={false}
              nodesConnectable={false}
              elementsSelectable
              fitView
              fitViewOptions={{ padding: 0.2 }}
              minZoom={0.2}
              maxZoom={2}
              onInit={(flowInstance) => setInstance(flowInstance)}
              onNodeClick={(_, node) =>
                onSelect(node.data.statementId === selectedId ? null : node.data.statementId)
              }
              onPaneClick={() => onSelect(null)}
            >
              <Background gap={22} size={1} color="var(--line)" />
              <Controls showInteractive={false} />
              <MiniMap
                pannable
                zoomable
                ariaLabel="Knowledge map minimap"
                nodeColor={minimapColor}
                maskColor="var(--scrim)"
              />
            </ReactFlow>
          </div>
        </div>
      </div>
      <aside className="graph-side knowledge-map-side">
        <ImpactPanel payload={payload} selectedId={selectedId} onSelect={onSelect} />
        <NodeDetails payload={payload} selectedId={selectedId} onSelect={onSelect} />
        <KnowledgeMapDoubtPanel
          selectedId={selectedId}
          keys={keys}
          actor={actor}
          keysNote={keysNote}
          onActorChange={onActorChange}
          onDoubt={onDoubt}
          onDone={onDone}
        />
        <KnowledgeMapResolvePanel
          lastDoubt={lastDoubt}
          keys={keys}
          actor={actor}
          keysNote={keysNote}
          onActorChange={onActorChange}
          onResolve={onResolve}
          onDone={onResolveDone}
        />
      </aside>
    </div>
  );
}

export function KnowledgeMapScreen() {
  const client = useClient();
  const state = useOutcome(() => client.call('knowledge_graph'), [
    client.refreshKey,
    client.repo,
  ]);
  const keysOutcome = useOutcome(() => client.call('knowledge_keys'), [
    client.refreshKey,
    client.repo,
  ]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [storedActor, setStoredActor] = useState<string>(() => readStoredActor());
  const [lastDoubt, setLastDoubt] = useState<LastDoubt | null>(() => readLastDoubt());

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

  if (state.outcome === null) {
    return <LoadingState label="Running onto knowledge graph..." />;
  }
  if (state.outcome.kind === 'blocked') {
    return <BlockedOutcomePanel outcome={state.outcome} onRetry={state.reload} />;
  }
  if (state.outcome.kind === 'violation') {
    return (
      <ViolationBanner
        title="Knowledge graph failed"
        message={state.outcome.message}
        stderr={state.outcome.stderr}
      />
    );
  }
  if (!isKnowledgeGraphPayload(state.outcome.payload)) {
    return (
      <BlockingErrorPanel
        title="Unexpected payload"
        message="The knowledge graph call returned an envelope the app does not recognise."
      />
    );
  }
  const payload = state.outcome.payload;
  if (payload.nodes.length === 0) {
    return (
      <div className="stack">
        <div className="view-header">
          <div>
            <p className="eyebrow">Gnosis graph</p>
            <h1 className="view-title" tabIndex={-1}>
              Knowledge map
            </h1>
            <p className="view-header__subtitle">
              Statements, proof links and doubt propagation from ontopunk.knowledge_graph/1.
            </p>
          </div>
        </div>
        <EmptyState title="No knowledge statements to map">
          Knowledge pages with kind appear here with their proofs, links and doubt cascade.
        </EmptyState>
        <KnowledgeMapLegend />
      </div>
    );
  }
  return (
    <div className="stack">
      <div className="view-header">
        <div>
          <p className="eyebrow">Gnosis graph</p>
          <h1 className="view-title" tabIndex={-1}>
            Knowledge map
          </h1>
          <p className="view-header__subtitle">
            Premises on the left, derived statements to the right; proof handles, conflict links
            and the red/yellow doubt propagation update after every Doubt or Resolve.
          </p>
        </div>
      </div>
      <KnowledgeMapBoard
        payload={payload}
        selectedId={selectedId}
        onSelect={setSelectedId}
        keys={keys}
        actor={currentActor}
        keysNote={keysNote}
        onActorChange={(next) => {
          setStoredActor(next);
          storeActor(next);
        }}
        onDoubt={(params) => client.call('knowledge_doubt', params)}
        onDone={() => {
          setLastDoubt(readLastDoubt());
          state.reload();
          keysOutcome.reload();
          client.refresh();
        }}
        lastDoubt={lastDoubt}
        onResolve={(params) => client.call('knowledge_resolve', params)}
        onResolveDone={() => {
          setLastDoubt(null);
          state.reload();
          keysOutcome.reload();
          client.refresh();
        }}
      />
    </div>
  );
}
