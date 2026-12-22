import type { ReactElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import benchCheckRaw from '../fixtures/bench-check.json';
import benchInboxRaw from '../fixtures/bench-inbox.json';
import miniInboxRaw from '../fixtures/mini-inbox.json';
import { InboxCardView } from '../components/InboxCard';
import type {
  CheckPayload,
  InboxPayload,
  PageCard,
  ProposalCard,
} from '../lib/envelopes';
import { isCheckPayload, isInboxPayload } from '../lib/envelopes';
import { defaultInboxSection, CheckSummary, InboxView } from './Inbox';
import { InboxEditor } from './InboxEditor';
import type { CallOutcome } from '../lib/results';

function html(element: ReactElement): string {
  return renderToStaticMarkup(element);
}

function inbox(raw: unknown): InboxPayload {
  if (!isInboxPayload(raw)) throw new Error('inbox fixture');
  return raw;
}

function check(raw: unknown): CheckPayload {
  if (!isCheckPayload(raw)) throw new Error('check fixture');
  return raw;
}

const benchInbox = inbox(benchInboxRaw);
const miniInbox = inbox(miniInboxRaw);
const benchCheck = check(benchCheckRaw);

const proposalCard: ProposalCard = {
  id: '90394b59a266',
  kind: 'note',
  text: 'Retry budget is per tenant and capped at 5 attempts.',
  title: 'Retry budget is per tenant and',
  source: 'uncommitted',
  sources: ['docs/retry.md'],
  domain: 'billing',
  page_hint: null,
  anchors: ['src/config.py#load_config'],
  files: ['src/config.py'],
  diff: [],
  state: 'fresh',
  reasons: [],
  defaults: {
    domain: 'billing',
    slug: '90394b59a266',
    title: 'Retry budget is per tenant and',
    owner: 'billing-team',
    anchors: ['src/config.py#load_config'],
    ready: true,
    missing: [],
  },
};

const notReadyProposal: ProposalCard = {
  ...proposalCard,
  id: 'abcdef012345',
  kind: 'snippet',
  anchors: [],
  files: ['docs/retry.md'],
  defaults: {
    domain: 'billing',
    slug: 'abcdef012345',
    title: 'Retry delays double per attempt',
    owner: 'billing-team',
    anchors: [],
    ready: false,
    missing: ['at least one anchor is required'],
  },
};

describe('InboxView and InboxCardView', () => {
  it('renders the header counts, categories and card fields for needs review', () => {
    const out = html(<InboxView payload={benchInbox} />);
    expect(out).toContain('Needs certification');
    expect(out).toContain('total: 4');
    expect(out).toContain('proposals: 0');
    expect(out).toContain('needs review: 3');
    expect(out).toContain('new pages: 1');
    expect(out).toContain('Proposals (0)');
    expect(out).toContain('Needs review (3)');
    expect(out).toContain('New pages (1)');
    expect(out).toContain('Refresh snippets');
    expect(out).toContain('Run check');
    expect(out).toContain('Retired host configuration');
    expect(out).toContain('The retired host listens on port 8080.');
    expect(out).toContain('src/deploy.py#retired_host');
    expect(out).toContain('src/deploy.py');
    expect(out).toContain('No working diff and no commit found for src/deploy.py.');
    expect(out).toContain('Edit and certify');
    expect(out).toContain('One-click Certify unavailable');
    expect(out).not.toContain('>Discard<');
  });

  it('renders new pages from the fixture and defaults to the first non-empty category', () => {
    expect(defaultInboxSection(miniInbox.counts)).toBe('new_pages');
    const out = html(<InboxView payload={miniInbox} />);
    expect(out).toContain('new pages: 1');
    expect(out).toContain('New pages (1)');
    expect(out).toContain('Refund retry policy');
    expect(out).toContain('billing/notes');
    expect(out).toContain('src/refunds.py');
    expect(out).not.toContain('>Discard<');
    expect(out).not.toContain('One-click Certify unavailable');
  });

  it('renders a proposal card with anchors, files, diff placeholder and Discard', () => {
    const out = html(<InboxCardView card={proposalCard} />);
    expect(out).toContain('Unverified candidate');
    expect(out).toContain('Retry budget is per tenant and capped at 5 attempts.');
    expect(out).toContain('src/config.py#load_config');
    expect(out).toContain('src/config.py');
    expect(out).toContain('No file diff for proposals.');
    expect(out).toContain('Certify');
    expect(out).toContain('Edit and certify');
    expect(out).toContain('>Discard<');
    expect(out).not.toMatch(/<button[^>]*disabled[^>]*>Certify/);
  });

  it('disables one-click Certify with the missing reason and hides Discard on page cards', () => {
    const out = html(<InboxCardView card={notReadyProposal} />);
    expect(out).toContain('One-click Certify unavailable');
    expect(out).toContain('at least one anchor is required');
    expect(out).toMatch(/<button[^>]*disabled[^>]*>Certify/);
    expect(out).toContain('>Discard<');

    const pageCard: PageCard = benchInbox.sections.needs_review[0];
    const pageHtml = html(<InboxCardView card={pageCard} />);
    expect(pageHtml).toContain('Inbox card deploy/old-host');
    expect(pageHtml).toContain('src/deploy.py#retired_host');
    expect(pageHtml).toContain('No working diff and no commit found for src/deploy.py.');
    expect(pageHtml).not.toContain('>Discard<');
  });

  it('shows the check/2 summary with informational rows and lint findings', () => {
    const okOutcome: CallOutcome = { kind: 'ok', payload: benchCheck };
    const okHtml = html(<CheckSummary outcome={okOutcome} />);
    expect(okHtml).toContain('Check passed');
    expect(okHtml).toContain('Informational freshness (3)');
    expect(okHtml).toContain('deploy/old-host');
    expect(okHtml).toContain('stale');
    expect(okHtml).toContain('never block a commit');

    const failed: CheckPayload = {
      schema: 'ontopunk.check/2',
      ok: false,
      lint: [{ path: 'memory/a/b.md', line: 2, message: 'missing title key' }],
      info: benchCheck.info,
    };
    const violationOutcome: CallOutcome = {
      kind: 'violation',
      payload: failed,
      message: 'Check failed: 1 lint error.',
      stderr: '',
    };
    const failHtml = html(<CheckSummary outcome={violationOutcome} />);
    expect(failHtml).toContain('Check found structural lint');
    expect(failHtml).toContain('memory/a/b.md:2: missing title key');
    expect(failHtml).toContain('Informational freshness');

    const blockedOutcome: CallOutcome = {
      kind: 'blocked',
      title: 'The onto CLI cannot judge this request (exit 2)',
      message: 'missing memory/',
      stderr: 'onto: missing memory/\n',
      hint: null,
      exitCode: 2,
    };
    expect(html(<CheckSummary outcome={blockedOutcome} />)).toContain('missing memory/');
  });

  it('renders notices and an editor slot', () => {
    const out = html(
      <InboxView
        payload={benchInbox}
        section="new_pages"
        notice={{ tone: 'success', text: 'Certified billing/draft-notes.' }}
        editor={<p>Editor slot</p>}
      />,
    );
    expect(out).toContain('Certified billing/draft-notes.');
    expect(out).toContain('Editor slot');
    expect(out).toContain('Draft refund notes');
  });
});

describe('InboxEditor (minimal edit and certify)', () => {
  it('renders labelled fields for a proposal card', () => {
    const out = html(
      <InboxEditor
        card={proposalCard}
        onSubmit={async () => ({ kind: 'ok', payload: miniInbox })}
        onCancel={() => undefined}
      />,
    );
    expect(out).toContain('Edit and certify');
    expect(out).toContain('revise-note-90394b59a266-title');
    expect(out).toContain('revise-note-90394b59a266-owner');
    expect(out).toContain('revise-note-90394b59a266-domain');
    expect(out).toContain('revise-note-90394b59a266-slug');
    expect(out).toContain('revise-note-90394b59a266-anchors');
    expect(out).toContain('revise-note-90394b59a266-body');
    expect(out).toContain('Candidate text');
    expect(out).toContain('value="billing-team"');
    expect(out).toContain('Save as draft');
    expect(out).toContain('Certify and save');
    expect(out).toContain('Cancel');
    expect(out).not.toContain('aria-invalid="true"');
  });

  it('renders the page body editor without candidate-only fields', () => {
    const pageCard: PageCard = benchInbox.sections.new_pages[0];
    const out = html(
      <InboxEditor
        card={pageCard}
        onSubmit={async () => ({ kind: 'ok', payload: miniInbox })}
        onCancel={() => undefined}
      />,
    );
    expect(out).toContain('revise-page-billing/draft-notes-body');
    expect(out).toContain('Page body');
    expect(out).toContain('Full replacement body');
    expect(out).not.toContain('Candidate text');
    expect(out).not.toContain('revise-page-billing/draft-notes-domain');
    expect(out).toContain('Draft refund notes');
  });
});
