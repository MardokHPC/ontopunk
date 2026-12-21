import { StateShape } from './StateShape';

// Graph legend: two NODES/EDGES groups with swatches that mirror the render.
export function GraphLegend() {
  return (
    <div className="legend" aria-label="Memory map legend">
      <div className="legend__group">
        <p className="legend__title">Nodes</p>
        <div className="legend__item">
          <span className="legend-swatch legend-swatch--domain" aria-hidden="true">
            domain
          </span>
          <span>Domain node: neutral iron pill, brass border</span>
        </div>
        <div className="legend__item">
          <span className="legend-swatch legend-swatch--page-fresh" aria-hidden="true">
            <StateShape shape="circle" size={10} />
            fresh
          </span>
          <span>Page, certified and fresh: solid 2px patina border</span>
        </div>
        <div className="legend__item">
          <span className="legend-swatch legend-swatch--page-needs-review" aria-hidden="true">
            <StateShape shape="diamond" size={10} />
            review
          </span>
          <span>Page, needs review: solid 3px amber border</span>
        </div>
        <div className="legend__item">
          <span className="legend-swatch legend-swatch--page-stale" aria-hidden="true">
            <StateShape shape="triangle" size={10} />
            stale
          </span>
          <span>Page, stale: solid 3px red border</span>
        </div>
        <div className="legend__item">
          <span className="legend-swatch legend-swatch--page-draft" aria-hidden="true">
            <StateShape shape="square" size={10} />
            draft
          </span>
          <span>Page, draft: dashed grey border</span>
        </div>
        <div className="legend__item">
          <span className="legend-swatch legend-swatch--anchor" aria-hidden="true">
            a.py
          </span>
          <span>Anchor: path#symbol in monospace, iron node</span>
        </div>
        <div className="legend__item">
          <span className="legend-swatch legend-swatch--anchor legend-swatch--anchor-missing" aria-hidden="true">
            <StateShape shape="cross" size={9} />
            a.py
          </span>
          <span>Missing anchor: 1.5px red, struck-through, cross</span>
        </div>
      </div>
      <div className="legend__group">
        <p className="legend__title">Edges</p>
        <div className="legend__item">
          <span className="legend-line" aria-hidden="true" />
          <span>Domain to page: membership, 1px solid neutral</span>
        </div>
        <div className="legend__item">
          <span className="legend-line legend-line--fresh" aria-hidden="true" />
          <span>Page to anchor, fresh: 2px solid grey</span>
        </div>
        <div className="legend__item">
          <span className="legend-line legend-line--needs-review" aria-hidden="true" />
          <span>Page to anchor, needs review: 2px dashed amber (7 4)</span>
        </div>
        <div className="legend__item">
          <span className="legend-line legend-line--stale" aria-hidden="true" />
          <span>Page to anchor, stale or missing anchor: 2px dashed red (4 4)</span>
        </div>
        <div className="legend__item">
          <span className="legend-line legend-line--draft" aria-hidden="true" />
          <span>Page to anchor, draft: 2px dashed grey (2 6)</span>
        </div>
      </div>
      <p className="field__hint">
        Read-only map. Click a page node to open its detail; click an anchor node to highlight the
        pages that cite it (Esc clears). A file or symbol used by several pages is one shared anchor
        node.
      </p>
    </div>
  );
}
