import { useEffect, useMemo, useState } from 'react';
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
  ViolationBanner,
} from '../components/ErrorPanel';
import { GraphLegend } from '../components/GraphLegend';
import { LoadingState } from '../components/LoadingState';
import { StateShape } from '../components/StateShape';
import { isGraphPayload, type GraphPayload } from '../lib/envelopes';
import type { StateFilter } from '../lib/filters';
import { ALL_STATES, stateMeta } from '../lib/format';
import {
  buildGraph,
  filterGraphPayload,
  incidentPageNodeIds,
  type GraphFilter,
  type OntoFlowEdge,
  type OntoFlowNode,
} from '../graph/buildGraph';
import { routeHref } from '../routes';

function DomainFlowNode({ data }: NodeProps<OntoFlowNode>) {
  if (data.kind !== 'domain') return null;
  return (
    <>
      <Handle type="target" position={Position.Left} isConnectable={false} />
      <span>{data.label}</span>
      <Handle type="source" position={Position.Right} isConnectable={false} />
    </>
  );
}

function PageFlowNode({ data }: NodeProps<OntoFlowNode>) {
  if (data.kind !== 'page') return null;
  return (
    <>
      <Handle type="target" position={Position.Left} isConnectable={false} />
      <span className="onto-node__title">{data.title}</span>
      <span className="onto-node__state">
        <StateShape shape={data.shape} size={11} />
        {data.stateLabel}
      </span>
      <Handle type="source" position={Position.Right} isConnectable={false} />
    </>
  );
}

function AnchorFlowNode({ data }: NodeProps<OntoFlowNode>) {
  if (data.kind !== 'anchor') return null;
  return (
    <>
      <Handle type="target" position={Position.Left} isConnectable={false} />
      {data.missing && <StateShape shape="cross" size={10} />}{' '}
      <span className="onto-node__label">{data.label}</span>
      {data.missing && <span> (missing)</span>}
    </>
  );
}

// Node types registered once (React Flow needs a stable reference).
export const GRAPH_NODE_TYPES = {
  domain: DomainFlowNode,
  page: PageFlowNode,
  anchor: AnchorFlowNode,
};

export function GraphBoard({
  payload,
  filter,
  highlightAnchor,
  onOpenPage,
  onSelectAnchor,
}: {
  payload: GraphPayload;
  filter: GraphFilter;
  highlightAnchor: string | null;
  onOpenPage?: (pageId: string) => void;
  onSelectAnchor?: (anchor: string | null) => void;
}) {
  const [instance, setInstance] = useState<ReactFlowInstance<OntoFlowNode, OntoFlowEdge> | null>(
    null,
  );
  const filtered = useMemo(() => filterGraphPayload(payload, filter), [payload, filter]);
  const model = useMemo(
    () => buildGraph(filtered, { highlightAnchor }),
    [filtered, highlightAnchor],
  );
  const domains = useMemo(
    () => filtered.nodes.filter((node) => node.type === 'domain'),
    [filtered],
  );
  const pages = useMemo(
    () => filtered.nodes.filter((node) => node.type === 'page'),
    [filtered],
  );
  const anchors = useMemo(
    () => filtered.nodes.filter((node) => node.type === 'anchor'),
    [filtered],
  );
  const incidentPages = useMemo(
    () =>
      highlightAnchor === null
        ? []
        : incidentPageNodeIds(filtered.edges, `anchor:${highlightAnchor}`),
    [filtered.edges, highlightAnchor],
  );

  useEffect(() => {
    if (highlightAnchor === null) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onSelectAnchor?.(null);
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [highlightAnchor, onSelectAnchor]);

  return (
    <div className="graph-layout">
      <div className="stack stack--tight">
        <div className="graph-toolbar">
          <span className="graph-counts">
            {domains.length} domain{domains.length === 1 ? '' : 's'} · {pages.length} page
            {pages.length === 1 ? '' : 's'} · {anchors.length} anchor{anchors.length === 1 ? '' : 's'}
          </span>
          <button
            type="button"
            className="btn btn--small"
            disabled={instance === null}
            onClick={() => instance?.fitView({ padding: 0.15 })}
          >
            Fit view
          </button>
        </div>

        {pages.length === 0 ? (
          <EmptyState title="No nodes match the current filters">
            Choose another domain or state, or reset both filters to All.
          </EmptyState>
        ) : (
          <div className="graph-canvas-wrap onto-graph">
            <div className="graph-canvas">
              <ReactFlow
                key={`${filter.domain}|${filter.state}`}
                nodes={model.nodes}
                edges={model.edges}
                nodeTypes={GRAPH_NODE_TYPES}
                nodesDraggable={false}
                nodesConnectable={false}
                elementsSelectable
                fitView
                fitViewOptions={{ padding: 0.15 }}
                minZoom={0.2}
                maxZoom={2}
                onInit={(flowInstance) => setInstance(flowInstance)}
                onNodeClick={(_, node) => {
                  if (node.data.kind === 'page') {
                    onOpenPage?.(node.data.pageId);
                  } else if (node.data.kind === 'anchor') {
                    onSelectAnchor?.(node.data.anchor === highlightAnchor ? null : node.data.anchor);
                  }
                }}
                onPaneClick={() => onSelectAnchor?.(null)}
              >
                <Background gap={22} size={1} color="var(--line)" />
                <Controls showInteractive={false} />
                <MiniMap pannable zoomable ariaLabel="Memory map minimap" />
              </ReactFlow>
            </div>
          </div>
        )}
        <p className="field__hint">
          Read-only map: nodes cannot be dragged or connected; edges are only domain → page and page
          → anchor. Click a page to open it, click an anchor to highlight incident pages.
        </p>
      </div>

      <aside className="graph-side">
        <section className="panel" aria-label="Graph legend">
          <GraphLegend />
        </section>

        <section className="panel" aria-label="Highlighted anchor">
          <p className="eyebrow">Anchor highlight</p>
          <h3>Incident pages</h3>
          {highlightAnchor === null ? (
            <p className="field__hint">
              Click an anchor node or an anchor button below to highlight the pages that cite it.
            </p>
          ) : (
            <div className="stack stack--tight">
              <p>
                <code>{highlightAnchor}</code>
              </p>
              <p className="field__hint">
                {incidentPages.length === 0
                  ? 'No pages cite this anchor in the current view.'
                  : `Highlighting ${incidentPages.length} page${incidentPages.length === 1 ? '' : 's'} · Esc clears.`}
              </p>
              <ul>
                {incidentPages.map((pageNodeId) => (
                  <li key={pageNodeId}>
                    <code>{pageNodeId.slice('page:'.length)}</code>
                  </li>
                ))}
              </ul>
              <button type="button" className="btn btn--small" onClick={() => onSelectAnchor?.(null)}>
                Clear highlight
              </button>
            </div>
          )}
        </section>

        <section className="panel" aria-label="Pages in view">
          <details className="details-list" open>
            <summary>Pages in view ({pages.length})</summary>
            <ul>
              {pages.map((node) => (
                <li key={node.id}>
                  <a href={routeHref({ name: 'page', pageId: node.page })}>{node.title ?? node.page}</a>{' '}
                  <code>{node.page}</code>
                </li>
              ))}
            </ul>
          </details>
        </section>

        <section className="panel" aria-label="Anchors in view">
          <details className="details-list">
            <summary>Anchors in view ({anchors.length})</summary>
            <ul>
              {anchors.map((node) => (
                <li key={node.id}>
                  <button
                    type="button"
                    className="btn btn--small"
                    aria-pressed={highlightAnchor === node.anchor}
                    onClick={() =>
                      onSelectAnchor?.(highlightAnchor === node.anchor ? null : node.anchor)
                    }
                  >
                    {node.label}
                  </button>
                  {node.missing && <span className="chip chip--missing">missing</span>}
                </li>
              ))}
            </ul>
          </details>
        </section>
      </aside>
    </div>
  );
}

export function GraphScreen() {
  const client = useClient();
  const call = client.call;
  const [domainFilter, setDomainFilter] = useState<'all' | string>('all');
  const [stateFilter, setStateFilter] = useState<StateFilter>('all');
  const [highlightAnchor, setHighlightAnchor] = useState<string | null>(null);
  const params = domainFilter === 'all' ? {} : { domain: domainFilter };
  const state = useOutcome(() => call('graph', params), [client.refreshKey, domainFilter]);
  const domainOptions = client.review?.domains.map((domain) => domain.name) ?? [];
  const filter: GraphFilter = { domain: domainFilter, state: stateFilter };

  const updateDomain = (value: string) => {
    setDomainFilter(value);
    setHighlightAnchor(null);
  };
  const updateState = (value: StateFilter) => {
    setStateFilter(value);
    setHighlightAnchor(null);
  };

  return (
    <div className="stack">
      <div className="view-header">
        <div>
          <p className="eyebrow">Graph</p>
          <h1 className="view-title" tabIndex={-1}>
            Memory map
          </h1>
          <p className="view-header__subtitle">
            Domains, pages and anchors from ontopunk.graph/1. Click a page to open it; click an
            anchor to highlight incident pages.
          </p>
        </div>
      </div>

      <div className="panel graph-toolbar" aria-label="Graph filters">
        <div className="field">
          <label className="field__label" htmlFor="graph-domain">
            Domain
          </label>
          <select
            id="graph-domain"
            className="select"
            value={domainFilter}
            onChange={(event) => updateDomain(event.target.value)}
          >
            <option value="all">All domains</option>
            {domainOptions.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
            {domainFilter !== 'all' && !domainOptions.includes(domainFilter) && (
              <option value={domainFilter}>{domainFilter}</option>
            )}
          </select>
        </div>
        <div className="field">
          <label className="field__label" htmlFor="graph-state">
            Page state
          </label>
          <select
            id="graph-state"
            className="select"
            value={stateFilter}
            onChange={(event) => updateState(event.target.value as StateFilter)}
          >
            <option value="all">All states</option>
            {ALL_STATES.map((item) => (
              <option key={item} value={item}>
                {stateMeta(item).label}
              </option>
            ))}
          </select>
        </div>
        <span className="field__hint">
          Domain filters the graph CLI call; state filters the view.
        </span>
      </div>

      {state.outcome === null ? (
        <LoadingState label="Running onto graph..." />
      ) : state.outcome.kind === 'blocked' ? (
        <BlockedOutcomePanel outcome={state.outcome} onRetry={state.reload} />
      ) : state.outcome.kind === 'violation' ? (
        <ViolationBanner
          title="Graph failed"
          message={state.outcome.message}
          stderr={state.outcome.stderr}
        />
      ) : !isGraphPayload(state.outcome.payload) ? (
        <BlockingErrorPanel
          title="Unexpected payload"
          message="The graph call returned an envelope the app does not recognise."
        />
      ) : state.outcome.payload.nodes.length === 0 ? (
        <div className="stack">
          <EmptyState title="No memory pages to map">
            Create and certify pages under memory/ to see the domain → page → anchor graph.
          </EmptyState>
          <section className="panel" aria-label="Graph legend">
            <GraphLegend />
          </section>
        </div>
      ) : (
        <GraphBoard
          payload={state.outcome.payload}
          filter={filter}
          highlightAnchor={highlightAnchor}
          onOpenPage={client.openPage}
          onSelectAnchor={setHighlightAnchor}
        />
      )}
    </div>
  );
}
