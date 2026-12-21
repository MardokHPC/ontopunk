import type { ReactElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import benchBriefRaw from '../fixtures/bench-brief.json';
import benchPageRaw from '../fixtures/bench-page.json';
import benchReviewRaw from '../fixtures/bench-review.json';
import benchSearchRaw from '../fixtures/bench-search.json';
import {
  isBriefPayload,
  isPagePayload,
  isReviewPayload,
  isSearchPayload,
  type BriefPayload,
  type Candidate,
  type CandidatesPayload,
  type PagePayload,
  type ReviewPayload,
  type SearchPayload,
} from '../lib/envelopes';
import { flattenPageSummaries } from '../lib/filters';
import { BriefView } from './Brief';
import { DashboardView } from './Dashboard';
import { PageDetailView } from './PageDetail';
import { PagesView } from './Pages';
import { CandidateCard, ReviewView } from './Review';
import { SearchView } from './Search';
import { INSTALL_COMMANDS, RESOLUTION_ORDER, SetupPanel } from './Setup';

function review(raw: unknown): ReviewPayload {
  if (!isReviewPayload(raw)) throw new Error('review fixture');
  return raw;
}
function page(raw: unknown): PagePayload {
  if (!isPagePayload(raw)) throw new Error('page fixture');
  return raw;
}
function brief(raw: unknown): BriefPayload {
  if (!isBriefPayload(raw)) throw new Error('brief fixture');
  return raw;
}
function search(raw: unknown): SearchPayload {
  if (!isSearchPayload(raw)) throw new Error('search fixture');
  return raw;
}

const benchReview = review(benchReviewRaw);
const benchPage = page(benchPageRaw);
const benchBrief = brief(benchBriefRaw);
const benchSearch = search(benchSearchRaw);

const pendingCandidate: Candidate = {
  id: '90394b59a266',
  kind: 'note',
  status: 'pending',
  state: 'fresh',
  reasons: [],
  text: 'Retry budget is per tenant and capped at 5 attempts.',
  title: 'Retry budget is per tenant and',
  source: 'uncommitted',
  sources: ['docs/retry.md'],
  domain: 'billing',
  page: null,
  promoted_page: null,
  anchors: ['src/config.py#load_config'],
  created_commit: null,
  term: null,
  source_kind: null,
  source_path: null,
  source_ref: null,
};

const candidatesPayload: CandidatesPayload = {
  schema: 'ontopunk.candidates/1',
  status_filter: 'pending',
  counts: { pending: 1, promoted: 0, dismissed: 0, total: 1 },
  candidates: [pendingCandidate],
};

function html(element: ReactElement): string {
  return renderToStaticMarkup(element);
}

describe('DashboardView', () => {
  it('shows attention pages first with reasons, tiles, domains and quick links', () => {
    const out = html(<DashboardView payload={benchReview} />);
    expect(out).toContain('Dashboard');
    expect(out).toContain('Needs attention');
    expect(out.indexOf('Stale (2)')).toBeGreaterThan(-1);
    expect(out.indexOf('Stale (2)')).toBeLessThan(out.indexOf('Needs review (1)'));
    expect(out).toContain('deploy/old-host');
    expect(out).toContain('Anchor symbol missing: src/deploy.py#retired_host');
    expect(out).toContain('Retired host configuration');
    expect(out).toContain('Pending candidates');
    expect(out).toContain('Stewardship');
    expect(out).toContain('#/pages?domain=billing');
    expect(out).toContain('#/graph');
    expect(out).toContain('state-badge');
    expect(out).toContain('shape-icon');
  });
});

describe('PagesView', () => {
  it('renders domain list, segmented state filter and filtered pages table', () => {
    const pages = flattenPageSummaries(benchReview.by_state);
    const out = html(
      <PagesView
        domains={benchReview.domains}
        pages={pages}
        lint={[]}
        filter={{ domain: 'deploy', state: 'stale' }}
        onFilterChange={() => undefined}
      />,
    );
    expect(out).toContain('Pages &amp; domains');
    expect(out).toContain('All domains');
    expect(out).toContain('steward: deploy-team');
    expect(out).toContain('aria-pressed="true"');
    expect(out).toContain('Showing 1 of 6 pages in deploy.');
    expect(out).toContain('deploy/old-host');
    expect(out).not.toContain('deploy/runbook');
    expect(out).toContain('Clear filters');
  });

  it('shows an explicit empty state when the filter matches nothing', () => {
    const pages = flattenPageSummaries(benchReview.by_state);
    const out = html(
      <PagesView
        domains={benchReview.domains}
        pages={pages}
        lint={[]}
        filter={{ domain: 'billing', state: 'stale' }}
        onFilterChange={() => undefined}
      />,
    );
    expect(out).toContain('No pages match this filter');
    expect(out).toContain('Clear filters');
  });
});

describe('PageDetailView', () => {
  it('renders header metadata, four sections with citations, anchors and actions', () => {
    const out = html(<PageDetailView payload={benchPage} />);
    expect(out).toContain('Service restart runbook');
    expect(out).toContain('deploy/runbook');
    expect(out).toContain('Needs review');
    expect(out).toContain('Re-certify');
    expect(out).toContain('Demote to draft');
    expect(out).toContain('Helpful');
    expect(out).toContain('Unhelpful');
    expect(out).toContain('## Facts');
    expect(out).toContain('## Decisions');
    expect(out).toContain('## Invariants and traps');
    expect(out).toContain('## Open questions');
    expect(out).toContain('memory/deploy/runbook.md:10');
    expect(out).toContain('Copy citation memory/deploy/runbook.md:10');
    expect(out).toContain('src/deploy.py#restart_service');
    expect(out).toContain('Anchor changed: src/deploy.py#restart_service');
    expect(out).toContain('No working diff and no commit found for src/deploy.py.');
  });

  it('renders diff and last commit anchor views with line tints', () => {
    const withViews: PagePayload = {
      ...benchPage,
      sections: benchPage.sections.slice(0, 1),
      anchors: [
        {
          ...benchPage.anchors[0],
          anchor_view: { kind: 'diff', text: '@@ -1 +1 @@\n-old line\n+new line' },
        },
        {
          ...benchPage.anchors[1],
          anchor_view: { kind: 'commit', text: 'abc1234 touch config' },
        },
      ],
    };
    const out = html(<PageDetailView payload={withViews} />);
    expect(out).toContain('Git view · diff HEAD -- src/deploy.py');
    expect(out).toContain('diff-line--add');
    expect(out).toContain('diff-line--del');
    expect(out).toContain('+new line');
    expect(out).toContain('Last commit · src/config.py');
    expect(out).toContain('abc1234 touch config');
    expect(out).toContain('No Decisions section in this page');
  });
});

describe('ReviewView and CandidateCard', () => {
  it('renders candidate details, preview and promote/discard actions', () => {
    const out = html(
      <ReviewView
        candidatesPayload={candidatesPayload}
        reviewPayload={benchReview}
        notice={<p>Created page billing/90394b59a266.</p>}
      />,
    );
    expect(out).toContain('Review queue');
    expect(out).toContain('Unverified candidate');
    expect(out).toContain('Retry budget is per tenant and capped at 5 attempts.');
    expect(out).toContain('memory/billing/90394b59a266.md');
    expect(out).toContain('Nothing is written until you promote.');
    expect(out).toContain('certified_anchors: (computed by onto certify)');
    expect(out).toContain('Promote candidate');
    expect(out).toContain('Discard candidate');
    expect(out).toContain('Page preview');
    expect(out).toContain('aria-label="Candidate 90394b59a266"');
    expect(out).toContain('Created page billing/90394b59a266.');
    expect(out).toContain('Needs review and stale pages');
    expect(out).toContain('deploy/runbook');
  });

  it('shows explicit empty states for candidate lists', () => {
    const empty: CandidatesPayload = {
      schema: 'ontopunk.candidates/1',
      status_filter: 'pending',
      counts: { pending: 0, promoted: 0, dismissed: 0, total: 0 },
      candidates: [],
    };
    const out = html(<ReviewView candidatesPayload={empty} reviewPayload={null} />);
    expect(out).toContain('No pending candidates');
    expect(out).toContain('Page state unavailable');
  });

  it('renders field labels tied to inputs and the JSON-safe preview', () => {
    const out = html(<CandidateCard candidate={pendingCandidate} />);
    expect(out).toContain('for="candidate-90394b59a266-owner"');
    expect(out).toContain('id="candidate-90394b59a266-owner"');
    expect(out).toContain('for="candidate-90394b59a266-domain"');
    expect(out).toContain('for="candidate-90394b59a266-slug"');
    expect(out).toContain('for="candidate-90394b59a266-title"');
    expect(out).toContain('for="candidate-90394b59a266-anchors"');
    expect(out).toContain('value="90394b59a266"');
    expect(out).toContain('## Facts');
    expect(out).not.toContain('aria-invalid="true"');
  });
});

describe('BriefView', () => {
  it('renders counts, markdown output, included items table and omitted list', () => {
    const out = html(<BriefView payload={benchBrief} />);
    expect(out).toContain('Preview · not recorded');
    expect(out).toContain('refund posting idempotency');
    expect(out).toContain('6 pages');
    expect(out).toContain('# ontopunk brief');
    expect(out).toContain('Copy Markdown');
    expect(out).toContain('aria-pressed="true"');
    expect(out).toContain('JSON');
    expect(out).toContain('Included items (2)');
    expect(out).toContain('billing/refunds');
    expect(out).toContain('Refund posting rules');
    expect(out).toContain('Omitted (budget) (0)');
    expect(out).toContain('(none)');
    expect(out).not.toContain('Brief lint errors');
  });

  it('shows omitted items and lint errors when present', () => {
    const withProblems: BriefPayload = {
      ...benchBrief,
      lint_errors: 2,
      omitted: [{ id: 'deploy/runbook', reason: 'budget' }],
    };
    const out = html(<BriefView payload={withProblems} />);
    expect(out).toContain('Memory has 2 lint errors');
    expect(out).toContain('deploy/runbook');
    expect(out).toContain('— budget');
  });
});

describe('SearchView', () => {
  it('renders summary, tokens and ranked results table', () => {
    const out = html(<SearchView payload={benchSearch} />);
    expect(out).toContain('Results for &quot;refund&quot;');
    expect(out).toContain('2 matches');
    expect(out).toContain('Query tokens');
    expect(out).toContain('refund');
    expect(out).toContain('Refund posting rules');
    expect(out).toContain('Score');
    expect(out).toContain('title +10, body +4');
    expect(out).toContain('Unverified');
    expect(out).toContain('#/page/billing/refunds');
    expect(out).toContain('shape-icon');
    expect(out).toContain('Components');
  });

  it('marks unverified candidates and empty results with a Clear action', () => {
    const withCandidate: SearchPayload = {
      ...benchSearch,
      counts: { pages: 0, candidates: 1, total: 1 },
      results: [
        {
          kind: 'candidate',
          id: '90394b59a266',
          title: 'Retry budget',
          status: 'pending',
          state: 'fresh',
          domain: 'billing',
          path: null,
          source: 'uncommitted',
          score: 6,
          components: { phrase: 0, title: 0, body: 0, anchors: 0, tokens: 6, note_reference: 0 },
          tier: 0,
          freshness: 2,
          helpful_net: 0,
          included: 0,
          reasons: [],
          unverified: true,
        },
      ],
    };
    const candidateHtml = html(<SearchView payload={withCandidate} onClear={() => undefined} />);
    expect(candidateHtml).toContain('Unverified candidate');
    expect(candidateHtml).toContain('#/review');
    expect(candidateHtml).toContain('tokens +6');

    const emptyHtml = html(
      <SearchView
        payload={{ ...benchSearch, counts: { pages: 0, candidates: 0, total: 0 }, results: [] }}
        onClear={() => undefined}
      />,
    );
    expect(emptyHtml).toContain('No matches for these filters.');
    expect(emptyHtml).toContain('Clear');
  });
});

describe('SetupPanel', () => {
  it('shows install commands, resolution order and fields', () => {
    const out = html(
      <SetupPanel
        ping={{ ok: false, version: null, onto_bin: null, repo: null, source: null, resolved: null, stderr: 'not found' }}
        onSave={async () => ({
          ok: false,
          version: null,
          onto_bin: null,
          repo: null,
          source: null,
          resolved: null,
          stderr: '',
        })}
      />,
    );
    expect(INSTALL_COMMANDS).toEqual([
      'cd <ontopunk checkout>',
      'python -m pip install -e .',
      'onto --version',
    ]);
    expect(out).toContain('cd &lt;ontopunk checkout&gt;');
    expect(out).toContain('python -m pip install -e .');
    expect(out).toContain('onto --version');
    expect(out).toContain(RESOLUTION_ORDER);
    expect(out).toContain('not found');
    expect(out).toContain('Repository path');
    expect(out).toContain('CLI path (onto_bin, optional)');
    expect(out).toContain('Save &amp; test CLI');
    expect(out).toContain('never in the repository');
  });

  it('shows connected version and source when the ping succeeds', () => {
    const out = html(
      <SetupPanel
        ping={{
          ok: true,
          version: 'onto 1.0.0',
          onto_bin: null,
          repo: 'repo',
          source: 'python',
          resolved: 'python -m ontopunk',
          stderr: '',
        }}
        onSave={async () => ({
          ok: true,
          version: 'onto 1.0.0',
          onto_bin: null,
          repo: 'repo',
          source: 'python',
          resolved: 'python -m ontopunk',
          stderr: '',
        })}
      />,
    );
    expect(out).toContain('Connected');
    expect(out).toContain('onto 1.0.0');
    expect(out).toContain('python -m ontopunk');
  });
});
