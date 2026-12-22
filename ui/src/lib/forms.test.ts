import { describe, expect, it } from 'vitest';
import benchInboxRaw from '../fixtures/bench-inbox.json';
import type { Candidate, InboxCard, PageCard, ProposalCard } from './envelopes';
import {
  buildBriefParams,
  buildPromoteParams,
  buildPromotionPreview,
  buildReviseParams,
  buildSearchParams,
  hasControlCharacters,
  initialPromoteForm,
  initialReviseForm,
  isSafeAnchor,
  isValidName,
  isValidPageId,
  resolvePromotionAnchors,
  validatePromoteForm,
  validateSetupForm,
  type PromoteFormValues,
  type ReviseFormValues,
} from './forms';

const noteCandidate: Candidate = {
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

const snippetCandidate: Candidate = {
  id: 'abcdef012345',
  kind: 'snippet',
  status: 'pending',
  state: 'fresh',
  reasons: [],
  text: 'Retry delays double per attempt',
  title: 'Retry delays double per attempt',
  source: 'docs/retry.md:12',
  sources: ['docs/retry.md:12'],
  domain: null,
  page: 'billing/retry-policy',
  promoted_page: null,
  anchors: [],
  created_commit: null,
  term: 'retry',
  source_kind: 'doc',
  source_path: 'docs/retry.md',
  source_ref: 'docs/retry.md:12',
};

const validValues: PromoteFormValues = {
  owner: 'billing-team',
  domain: 'billing',
  slug: 'retry-budget',
  title: 'Retry budget',
  anchors: 'src/config.py#load_config, docs/retry.md',
  mode: 'certified',
};

describe('name and anchor validation', () => {
  it('validates slugs and page ids', () => {
    expect(isValidName('billing')).toBe(true);
    expect(isValidName('retry-budget-2')).toBe(true);
    expect(isValidName('Billing')).toBe(false);
    expect(isValidName('-billing')).toBe(false);
    expect(isValidName('billing_x')).toBe(false);
    expect(isValidName('')).toBe(false);
    expect(isValidPageId('billing/refunds')).toBe(true);
    expect(isValidPageId('billing')).toBe(false);
    expect(isValidPageId('billing/refunds/extra')).toBe(false);
    expect(isValidPageId('Billing/refunds')).toBe(false);
  });

  it('accepts safe anchors and rejects injected tokens', () => {
    expect(isSafeAnchor('src/config.py#load_config')).toBe(true);
    expect(isSafeAnchor('src/ledger.py#Ledger.post')).toBe(true);
    expect(isSafeAnchor('docs/retry.md')).toBe(true);
    expect(isSafeAnchor('src/my-file_1+bak.py')).toBe(true);
    expect(isSafeAnchor('--draft')).toBe(false);
    expect(isSafeAnchor('-src/a.py')).toBe(false);
    expect(isSafeAnchor('src/a.py#x; rm')).toBe(false);
    expect(isSafeAnchor('src/../a.py')).toBe(false);
    expect(isSafeAnchor('./a.py')).toBe(false);
    expect(isSafeAnchor('/abs/a.py')).toBe(false);
    expect(isSafeAnchor('src//a.py')).toBe(false);
    expect(isSafeAnchor('src/a.py#')).toBe(false);
    expect(isSafeAnchor('src/a.py#a.b.c')).toBe(false);
    expect(isSafeAnchor('src/a.py#1bad')).toBe(false);
    expect(isSafeAnchor('src/a b.py')).toBe(false);
    expect(isSafeAnchor('src/a.py,docs/b.md')).toBe(false);
    expect(isSafeAnchor('')).toBe(false);
    expect(hasControlCharacters('a\tb')).toBe(true);
    expect(hasControlCharacters('plain')).toBe(false);
  });
});

describe('brief form', () => {
  it('builds params and omits blank task and domain', () => {
    const built = buildBriefParams({ task: '  refund idempotency ', domain: '', maxChars: '6000' });
    expect(built.errors).toEqual([]);
    expect(built.params).toEqual({ task: 'refund idempotency', max_chars: 6000 });
    const empty = buildBriefParams({ task: '   ', domain: 'billing', maxChars: '1000' });
    expect(empty.params).toEqual({ domain: 'billing', max_chars: 1000 });
  });

  it('rejects bad max chars, dashed tasks and bad domains', () => {
    expect(buildBriefParams({ task: '', domain: '', maxChars: '0' }).errors.length).toBe(1);
    expect(buildBriefParams({ task: '', domain: '', maxChars: 'abc' }).errors.length).toBe(1);
    expect(buildBriefParams({ task: '', domain: '', maxChars: '' }).errors.length).toBe(1);
    expect(buildBriefParams({ task: '--no-usage', domain: '', maxChars: '6000' }).errors[0]).toContain(
      'must not start',
    );
    expect(buildBriefParams({ task: 'two\nlines', domain: '', maxChars: '6000' }).errors[0]).toContain(
      'control',
    );
    expect(buildBriefParams({ task: '', domain: 'Bad_Domain', maxChars: '6000' }).errors[0]).toContain(
      'Invalid domain',
    );
    expect(
      buildBriefParams({ task: '', domain: '', maxChars: '1000001' }).errors[0],
    ).toContain('at most');
  });
});

describe('search form', () => {
  const base = { query: 'refund', domain: '', status: '', kind: '', limit: '20' };

  it('builds full params', () => {
    const built = buildSearchParams({
      query: '  refund ',
      domain: 'billing',
      status: 'pending',
      kind: 'candidate',
      limit: '10',
    });
    expect(built.errors).toEqual([]);
    expect(built.params).toEqual({
      query: 'refund',
      domain: 'billing',
      status: 'pending',
      kind: 'candidate',
      limit: 10,
    });
    expect(buildSearchParams(base).params).toEqual({ query: 'refund', limit: 20 });
  });

  it('rejects empty queries, dashed queries and bad filters', () => {
    expect(buildSearchParams({ ...base, query: '   ' }).errors[0]).toContain('required');
    expect(buildSearchParams({ ...base, query: '--status' }).errors[0]).toContain('must not start');
    expect(buildSearchParams({ ...base, query: 'a\nb' }).errors[0]).toContain('control');
    expect(buildSearchParams({ ...base, status: 'stale' }).errors[0]).toContain('Invalid status');
    expect(buildSearchParams({ ...base, kind: 'snippet' }).errors[0]).toContain('Invalid kind');
    expect(buildSearchParams({ ...base, domain: 'Bad' }).errors[0]).toContain('Invalid domain');
    expect(buildSearchParams({ ...base, limit: '0' }).errors[0]).toContain('positive');
    expect(buildSearchParams({ ...base, limit: '201' }).errors[0]).toContain('at most');
  });
});

describe('promote form and preview', () => {
  it('derives defaults from the candidate, defaulting slug to the candidate id', () => {
    expect(initialPromoteForm(noteCandidate)).toEqual({
      owner: '',
      domain: 'billing',
      slug: '90394b59a266',
      title: 'Retry budget is per tenant and',
      anchors: 'src/config.py#load_config',
      mode: 'certified',
    });
    const snippetForm = initialPromoteForm(snippetCandidate);
    expect(snippetForm.domain).toBe('billing');
    expect(snippetForm.slug).toBe('retry-policy');
    expect(snippetForm.anchors).toBe('');
    const noHints = initialPromoteForm({
      ...noteCandidate,
      domain: null,
      page: null,
      id: 'not valid!',
    });
    expect(noHints.domain).toBe('');
    expect(noHints.slug).toBe('retry-budget-is-per-tenant-and');
  });

  it('validates every field', () => {
    expect(validatePromoteForm(validValues)).toEqual([]);
    expect(validatePromoteForm({ ...validValues, owner: '' }).join(' ')).toContain('Owner is required');
    expect(validatePromoteForm({ ...validValues, owner: '-team' }).join(' ')).toContain('Owner must be');
    expect(validatePromoteForm({ ...validValues, domain: 'Bad' }).join(' ')).toContain('Invalid domain');
    expect(validatePromoteForm({ ...validValues, slug: 'Bad_Slug' }).join(' ')).toContain(
      'Invalid page name',
    );
    expect(validatePromoteForm({ ...validValues, title: '' }).join(' ')).toContain('Title is required');
    expect(validatePromoteForm({ ...validValues, title: '--draft' }).join(' ')).toContain(
      'must not start',
    );
    expect(validatePromoteForm({ ...validValues, anchors: '--draft' }).join(' ')).toContain(
      'Invalid anchor',
    );
  });

  it('resolves anchors with fallback to the candidate anchors', () => {
    expect(resolvePromotionAnchors(noteCandidate, validValues)).toEqual([
      'src/config.py#load_config',
      'docs/retry.md',
    ]);
    expect(resolvePromotionAnchors(noteCandidate, { ...validValues, anchors: '   ' })).toEqual([
      'src/config.py#load_config',
    ]);
    expect(resolvePromotionAnchors(snippetCandidate, { ...validValues, anchors: '' })).toEqual([]);
  });

  it('builds certify params and omits empty anchors', () => {
    const certified = buildPromoteParams(noteCandidate, validValues);
    expect(certified.errors).toEqual([]);
    expect(certified.params).toEqual({
      candidate_id: '90394b59a266',
      owner: 'billing-team',
      domain: 'billing',
      page: 'retry-budget',
      title: 'Retry budget',
      anchors: ['src/config.py#load_config', 'docs/retry.md'],
      draft: false,
    });

    const draft = buildPromoteParams(noteCandidate, { ...validValues, anchors: '', mode: 'draft' });
    expect(draft.errors).toEqual([]);
    expect(draft.params).toEqual({
      candidate_id: '90394b59a266',
      owner: 'billing-team',
      domain: 'billing',
      page: 'retry-budget',
      title: 'Retry budget',
      draft: true,
    });
    expect('anchors' in (draft.params ?? {})).toBe(false);
  });

  it('requires an anchor for a certified page', () => {
    const result = buildPromoteParams(snippetCandidate, {
      ...validValues,
      domain: 'billing',
      anchors: '',
      mode: 'certified',
    });
    expect(result.params).toBeUndefined();
    expect(result.errors.join(' ')).toContain('at least one anchor');

    const asDraft = buildPromoteParams(snippetCandidate, {
      ...validValues,
      domain: 'billing',
      anchors: '',
      mode: 'draft',
    });
    expect(asDraft.errors).toEqual([]);
    expect(asDraft.params?.draft).toBe(true);
  });

  it('previews the page a promotion would create', () => {
    const preview = buildPromotionPreview(noteCandidate, validValues);
    expect(preview.errors).toEqual([]);
    expect(preview.path).toBe('memory/billing/retry-budget.md');
    expect(preview.content.startsWith('---\ntitle: Retry budget\nowner: billing-team\nstatus: certified\n')).toBe(
      true,
    );
    expect(preview.content).toContain('anchors: src/config.py#load_config, docs/retry.md');
    expect(preview.content).toContain('sources: docs/retry.md');
    expect(preview.content).toContain('certified_anchors: (computed by onto certify)');
    expect(preview.content).toContain('## Facts\n- Retry budget is per tenant and capped at 5 attempts. (uncommitted)');
    expect(preview.content).toContain('## Decisions\nNone.\n## Invariants and traps\nNone.\n## Open questions\nNone.\n');
    expect(preview.content.endsWith('\n')).toBe(true);
  });

  it('previews a draft without certified stamps and reports invalid fields', () => {
    const draft = buildPromotionPreview(snippetCandidate, {
      ...validValues,
      domain: 'billing',
      slug: 'retry-policy',
      anchors: '',
      mode: 'draft',
    });
    expect(draft.path).toBe('memory/billing/retry-policy.md');
    expect(draft.content).toContain('status: draft');
    expect(draft.content).not.toContain('certified_anchors');
    expect(draft.content).toContain('anchors: \n');
    expect(draft.errors).toEqual([]);

    const broken = buildPromotionPreview(noteCandidate, {
      owner: '',
      domain: 'Bad',
      slug: '',
      title: '',
      anchors: '--bad',
      mode: 'certified',
    });
    expect(broken.errors.length).toBeGreaterThanOrEqual(4);
    expect(broken.path).toBe('memory/Bad/<slug>.md');
    expect(broken.content).toContain('owner: <owner>');
    expect(broken.content).toContain('title: Retry budget is per tenant and');
  });
});

describe('setup form', () => {
  it('requires a repository path and accepts an empty CLI path', () => {
    expect(validateSetupForm({ repo: '  ', ontoBin: '' })).toHaveLength(1);
    expect(validateSetupForm({ repo: '/srv/repo', ontoBin: '' })).toEqual([]);
    expect(validateSetupForm({ repo: '/repo', ontoBin: 'onto\n--evil' }).join(' ')).toContain(
      'control characters',
    );
  });
});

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

const benchInbox = benchInboxRaw as { sections: { new_pages: PageCard[] } };
const pageCard: PageCard = benchInbox.sections.new_pages[0];

const validRevise: ReviseFormValues = {
  title: 'Retry budget',
  owner: 'billing-team',
  domain: 'billing',
  slug: 'retry-budget',
  anchors: 'src/config.py#load_config, docs/retry.md',
  body: 'Retry budget is per tenant and capped at 5 attempts.',
  draft: false,
};

describe('edit and certify (revise) form', () => {
  it('prefills the form from card defaults and text', () => {
    expect(initialReviseForm(proposalCard)).toEqual({
      title: 'Retry budget is per tenant and',
      owner: 'billing-team',
      domain: 'billing',
      slug: '90394b59a266',
      anchors: 'src/config.py#load_config',
      body: 'Retry budget is per tenant and capped at 5 attempts.',
      draft: false,
    });
    const pageForm = initialReviseForm(pageCard);
    expect(pageForm.domain).toBe('billing');
    expect(pageForm.slug).toBe('draft-notes');
    expect(pageForm.owner).toBe('billing-team');
    expect(pageForm.body).toBe(pageCard.text);
    expect(pageForm.draft).toBe(false);
  });

  it('builds candidate revise params with text and defaults', () => {
    const built = buildReviseParams(proposalCard, validRevise);
    expect(built.errors).toEqual([]);
    expect(built.params).toEqual({
      target: '90394b59a266',
      owner: 'billing-team',
      title: 'Retry budget',
      domain: 'billing',
      page: 'retry-budget',
      anchors: ['src/config.py#load_config', 'docs/retry.md'],
      text: 'Retry budget is per tenant and capped at 5 attempts.',
      draft: false,
    });
  });

  it('builds page revise params with body and without domain/page', () => {
    const built = buildReviseParams(pageCard, {
      ...validRevise,
      title: 'Draft refund notes',
      domain: 'ignored',
      slug: 'ignored',
      body: '## Facts\n- Edited body.\n',
    });
    expect(built.errors).toEqual([]);
    expect(built.params).toEqual({
      target: 'billing/draft-notes',
      owner: 'billing-team',
      title: 'Draft refund notes',
      anchors: ['src/config.py#load_config', 'docs/retry.md'],
      body: '## Facts\n- Edited body.\n',
      draft: false,
    });
    expect('domain' in (built.params ?? {})).toBe(false);
    expect('page' in (built.params ?? {})).toBe(false);
    expect('text' in (built.params ?? {})).toBe(false);
  });

  it('validates fields, anchors, text and body', () => {
    expect(buildReviseParams(proposalCard, { ...validRevise, title: '' }).errors.join(' ')).toContain(
      'Title is required',
    );
    expect(buildReviseParams(proposalCard, { ...validRevise, owner: '-team' }).errors.join(' ')).toContain(
      'Owner must be',
    );
    expect(buildReviseParams(proposalCard, { ...validRevise, domain: 'Bad' }).errors.join(' ')).toContain(
      'Invalid domain',
    );
    expect(buildReviseParams(proposalCard, { ...validRevise, slug: 'Bad_Slug' }).errors.join(' ')).toContain(
      'Invalid page name',
    );
    expect(buildReviseParams(proposalCard, { ...validRevise, anchors: '--draft' }).errors.join(' ')).toContain(
      'Invalid anchor',
    );
    expect(buildReviseParams(proposalCard, { ...validRevise, anchors: '' }).errors.join(' ')).toContain(
      'at least one anchor',
    );
    expect(
      buildReviseParams(proposalCard, { ...validRevise, anchors: '', draft: true }).errors,
    ).toEqual([]);
    expect(buildReviseParams(proposalCard, { ...validRevise, body: '   ' }).errors.join(' ')).toContain(
      'Text is required',
    );
    expect(
      buildReviseParams(proposalCard, { ...validRevise, body: 'x'.repeat(1001) }).errors.join(' '),
    ).toContain('at most 1000');
    expect(
      buildReviseParams(proposalCard, { ...validRevise, body: 'line one\nline two' }).params?.text,
    ).toBe('line one line two');
    expect(buildReviseParams(pageCard, { ...validRevise, body: '  \n' }).errors.join(' ')).toContain(
      'Body is required',
    );
    const draftPage = buildReviseParams(pageCard, {
      ...validRevise,
      anchors: '',
      draft: true,
    });
    expect(draftPage.errors).toEqual([]);
    expect('anchors' in (draftPage.params ?? {})).toBe(false);
    expect(draftPage.params?.draft).toBe(true);
  });

  it('accepts both card kinds through the InboxCard union', () => {
    const cards: InboxCard[] = [proposalCard, pageCard];
    expect(cards.map((card) => initialReviseForm(card).slug)).toEqual(['90394b59a266', 'draft-notes']);
  });
});
