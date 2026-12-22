// Pure form validation and preview of the page a promotion would create.

import type { Candidate, InboxCard } from './envelopes';
import { parsePositiveInt, splitAnchors, suggestSlug } from './format';

const NAME_PATTERN = /^[a-z0-9][a-z0-9-]*$/;
const CONTROL_PATTERN = /[\u0000-\u001f\u007f]/;
const ROLE_PATTERN = /^[A-Za-z0-9][A-Za-z0-9 ._@/+-]*$/;
const IDENTIFIER_PATTERN = /^[A-Za-z_][A-Za-z0-9_]*$/;
const SEGMENT_PATTERN = /^[A-Za-z0-9._+@][A-Za-z0-9._+@-]*$/;

export const MAX_TASK_LENGTH = 2000;
export const MAX_QUERY_LENGTH = 500;
export const MAX_CHARS_LIMIT = 1_000_000;
export const SEARCH_LIMIT_MAX = 200;

export function isValidName(value: string): boolean {
  return NAME_PATTERN.test(value);
}

export function isValidPageId(value: string): boolean {
  const parts = value.split('/');
  return parts.length === 2 && isValidName(parts[0]) && isValidName(parts[1]);
}

export function hasControlCharacters(value: string): boolean {
  return CONTROL_PATTERN.test(value);
}

export function isSafeAnchor(value: string): boolean {
  if (value.length === 0 || value.length > 300) return false;
  if (value.includes(',') || hasControlCharacters(value)) return false;
  const parts = value.split('#');
  if (parts.length > 2) return false;
  const path = parts[0];
  const symbol = parts.length === 2 ? parts[1] : null;
  if (path.length === 0 || path.startsWith('/') || path.includes('\\') || path.includes(':')) {
    return false;
  }
  for (const segment of path.split('/')) {
    if (segment.length === 0 || segment === '.' || segment === '..') return false;
    if (!SEGMENT_PATTERN.test(segment)) return false;
  }
  if (symbol !== null) {
    if (symbol.length === 0) return false;
    const names = symbol.split('.');
    if (names.length > 2) return false;
    if (!names.every((name) => IDENTIFIER_PATTERN.test(name))) return false;
  }
  return true;
}

function validateText(value: string, field: string, max: number): string | null {
  const text = value.trim();
  if (text.length === 0) return `${field} is required.`;
  if (text.length > max) return `${field} must be at most ${max} characters.`;
  if (hasControlCharacters(text)) return `${field} must be a single line without control characters.`;
  if (text.startsWith('-')) return `${field} must not start with "-".`;
  return null;
}

// ---- Brief builder ----

export interface BriefFormValues {
  task: string;
  domain: string;
  maxChars: string;
}

export interface BriefParams {
  task?: string;
  domain?: string;
  max_chars?: number;
}

export function buildBriefParams(values: BriefFormValues): { params?: BriefParams; errors: string[] } {
  const errors: string[] = [];
  const params: BriefParams = {};

  const task = values.task.trim();
  if (task.length > 0) {
    const problem = validateText(task, 'Task', MAX_TASK_LENGTH);
    if (problem !== null) errors.push(problem);
    else params.task = task;
  }

  const domain = values.domain.trim();
  if (domain.length > 0) {
    if (!isValidName(domain)) errors.push(`Invalid domain name: ${domain}`);
    else params.domain = domain;
  }

  const maxChars = parsePositiveInt(values.maxChars);
  if (maxChars === null) {
    errors.push('Max chars must be a positive integer.');
  } else if (maxChars > MAX_CHARS_LIMIT) {
    errors.push(`Max chars must be at most ${MAX_CHARS_LIMIT}.`);
  } else {
    params.max_chars = maxChars;
  }

  return errors.length > 0 ? { errors } : { params, errors };
}

// ---- Search ----

export interface SearchFormValues {
  query: string;
  domain: string;
  status: string;
  kind: string;
  limit: string;
}

export interface SearchParams {
  query: string;
  domain?: string;
  status?: 'certified' | 'draft' | 'pending';
  kind?: 'page' | 'candidate';
  limit?: number;
}

export function buildSearchParams(values: SearchFormValues): { params?: SearchParams; errors: string[] } {
  const errors: string[] = [];
  const query = values.query.trim();
  const queryProblem = validateText(query, 'Query', MAX_QUERY_LENGTH);
  if (queryProblem !== null) errors.push(queryProblem);

  const params: SearchParams = { query };

  const domain = values.domain.trim();
  if (domain.length > 0) {
    if (!isValidName(domain)) errors.push(`Invalid domain name: ${domain}`);
    else params.domain = domain;
  }

  if (values.status.length > 0) {
    if (values.status === 'certified' || values.status === 'draft' || values.status === 'pending') {
      params.status = values.status;
    } else {
      errors.push(`Invalid status filter: ${values.status}`);
    }
  }

  if (values.kind.length > 0) {
    if (values.kind === 'page' || values.kind === 'candidate') {
      params.kind = values.kind;
    } else {
      errors.push(`Invalid kind filter: ${values.kind}`);
    }
  }

  const limit = parsePositiveInt(values.limit);
  if (limit === null) {
    errors.push('Limit must be a positive integer.');
  } else if (limit > SEARCH_LIMIT_MAX) {
    errors.push(`Limit must be at most ${SEARCH_LIMIT_MAX}.`);
  } else {
    params.limit = limit;
  }

  return errors.length > 0 ? { errors } : { params, errors };
}

// ---- Promote candidate form ----

export interface PromoteFormValues {
  owner: string;
  domain: string;
  slug: string;
  title: string;
  anchors: string;
  mode: 'certified' | 'draft';
}

export interface PromoteParams {
  candidate_id: string;
  owner: string;
  domain: string;
  page: string;
  title: string;
  anchors?: string[];
  draft: boolean;
}

export function initialPromoteForm(candidate: Candidate): PromoteFormValues {
  let domain = candidate.domain ?? '';
  let slug = '';
  if (candidate.page !== null) {
    const parts = candidate.page.split('/');
    if (parts.length === 2) {
      if (domain.length === 0) domain = parts[0];
      slug = parts[1];
    } else if (slug.length === 0) {
      slug = candidate.page;
    }
  }
  // Default slug is the candidate id (12 hex), a valid page name.
  if (!isValidName(slug)) {
    slug = isValidName(candidate.id) ? candidate.id : suggestSlug(candidate.title);
  }
  return {
    owner: '',
    domain,
    slug,
    title: candidate.title,
    anchors: candidate.anchors.join(', '),
    mode: 'certified',
  };
}

export function resolvePromotionAnchors(candidate: Candidate, values: PromoteFormValues): string[] {
  const parsed = splitAnchors(values.anchors);
  return parsed.length > 0 ? parsed : candidate.anchors;
}

export function validatePromoteForm(values: PromoteFormValues): string[] {
  const errors: string[] = [];

  const owner = values.owner.trim();
  if (owner.length === 0) {
    errors.push('Owner is required.');
  } else if (owner.length > 80 || !ROLE_PATTERN.test(owner) || hasControlCharacters(owner)) {
    errors.push('Owner must be 1-80 characters: letters, digits, spaces or . _ @ + / -');
  }

  const domain = values.domain.trim();
  if (domain.length === 0) errors.push('Domain is required.');
  else if (!isValidName(domain)) errors.push(`Invalid domain name: ${domain}`);

  const slug = values.slug.trim();
  if (slug.length === 0) errors.push('Slug is required.');
  else if (!isValidName(slug)) errors.push(`Invalid page name: ${slug}`);

  const title = values.title.trim();
  if (title.length === 0) errors.push('Title is required.');
  else if (title.length > 200) errors.push('Title must be at most 200 characters.');
  else if (hasControlCharacters(title)) errors.push('Title must be a single line without control characters.');
  else if (title.startsWith('-')) errors.push('Title must not start with "-".');

  for (const anchor of splitAnchors(values.anchors)) {
    if (!isSafeAnchor(anchor)) errors.push(`Invalid anchor: ${anchor}`);
  }

  return errors;
}

export function buildPromoteParams(
  candidate: Candidate,
  values: PromoteFormValues,
): { params?: PromoteParams; errors: string[] } {
  const errors = validatePromoteForm(values);
  const anchors = resolvePromotionAnchors(candidate, values);
  if (values.mode === 'certified' && anchors.length === 0) {
    errors.push('A certified page requires at least one anchor.');
  }
  if (errors.length > 0) return { errors };
  const parsedAnchors = splitAnchors(values.anchors);
  const params: PromoteParams = {
    candidate_id: candidate.id,
    owner: values.owner.trim(),
    domain: values.domain.trim(),
    page: values.slug.trim(),
    title: values.title.trim(),
    draft: values.mode === 'draft',
  };
  if (parsedAnchors.length > 0) {
    params.anchors = parsedAnchors;
  }
  return { params, errors: [] };
}

export interface PromotionPreview {
  path: string;
  content: string;
  errors: string[];
}

// Preview of the file certify_candidate would write (same rules as core/service.py).
export function buildPromotionPreview(candidate: Candidate, values: PromoteFormValues): PromotionPreview {
  const errors = validatePromoteForm(values);
  const domain = values.domain.trim() || '<domain>';
  const slug = values.slug.trim() || '<slug>';
  const title = values.title.trim() || candidate.title;
  const owner = values.owner.trim() || '<owner>';
  const anchors = resolvePromotionAnchors(candidate, values);
  const draft = values.mode === 'draft';
  if (!draft && anchors.length === 0) {
    errors.push('A certified page requires at least one anchor.');
  }
  const lines = ['---', `title: ${title}`, `owner: ${owner}`, `status: ${draft ? 'draft' : 'certified'}`];
  lines.push(`anchors: ${anchors.join(', ')}`);
  if (candidate.sources.length > 0) {
    lines.push(`sources: ${candidate.sources.join(', ')}`);
  }
  if (!draft) {
    lines.push('certified_anchors: (computed by onto certify)');
    lines.push('certified_body: (computed by onto certify)');
    lines.push('certified_commit: (current HEAD, if any)');
  }
  lines.push('---');
  lines.push('## Facts');
  lines.push(`- ${candidate.text} (${candidate.source})`);
  lines.push('## Decisions');
  lines.push('None.');
  lines.push('## Invariants and traps');
  lines.push('None.');
  lines.push('## Open questions');
  lines.push('None.');
  return {
    path: `memory/${domain}/${slug}.md`,
    content: `${lines.join('\n')}\n`,
    errors,
  };
}

// ---- Edit and certify (onto revise) ----

export interface ReviseFormValues {
  title: string;
  owner: string;
  domain: string;
  slug: string;
  anchors: string;
  body: string;
  draft: boolean;
}

export interface ReviseParams {
  target: string;
  owner: string;
  title: string;
  draft: boolean;
  anchors?: string[];
  domain?: string;
  page?: string;
  text?: string;
  body?: string;
}

export function initialReviseForm(card: InboxCard): ReviseFormValues {
  const defaults = card.defaults;
  return {
    title: defaults.title ?? card.title ?? '',
    owner: defaults.owner ?? '',
    domain: defaults.domain ?? '',
    slug: defaults.slug,
    anchors: defaults.anchors.join(', '),
    body: card.text,
    draft: false,
  };
}

function normalizeSingleLine(value: string): string {
  return value.replace(/\s+/g, ' ').trim();
}

export function buildReviseParams(
  card: InboxCard,
  values: ReviseFormValues,
): { params?: ReviseParams; errors: string[] } {
  const errors: string[] = [];
  const proposal = card.kind !== 'page';

  const owner = values.owner.trim();
  if (owner.length === 0) errors.push('Owner is required.');
  else if (owner.length > 80 || !ROLE_PATTERN.test(owner) || hasControlCharacters(owner)) {
    errors.push('Owner must be 1-80 characters: letters, digits, spaces or . _ @ + / -');
  }

  const title = values.title.trim();
  if (title.length === 0) errors.push('Title is required.');
  else if (title.length > 200) errors.push('Title must be at most 200 characters.');
  else if (hasControlCharacters(title)) errors.push('Title must be a single line without control characters.');
  else if (title.startsWith('-')) errors.push('Title must not start with "-".');

  let domain = '';
  let slug = '';
  if (proposal) {
    domain = values.domain.trim();
    if (domain.length === 0) errors.push('Domain is required.');
    else if (!isValidName(domain)) errors.push(`Invalid domain name: ${domain}`);
    slug = values.slug.trim();
    if (slug.length === 0) errors.push('Slug is required.');
    else if (!isValidName(slug)) errors.push(`Invalid page name: ${slug}`);
  }

  const anchors = splitAnchors(values.anchors);
  for (const anchor of anchors) {
    if (!isSafeAnchor(anchor)) errors.push(`Invalid anchor: ${anchor}`);
  }
  if (!values.draft && anchors.length === 0) {
    errors.push('A certified page requires at least one anchor.');
  }

  if (proposal) {
    const normalized = normalizeSingleLine(values.body);
    if (normalized.length === 0) errors.push('Text is required.');
    else if (normalized.length > 1000) errors.push('Text must be at most 1000 characters.');
    else if (/[\u0000-\u001f\u007f]/.test(normalized)) {
      errors.push('Text must not contain control characters.');
    } else if (normalized.startsWith('-')) errors.push('Text must not start with "-".');
  } else {
    const body = values.body.trim();
    if (body.length === 0) errors.push('Body is required.');
    else if (values.body.includes('\u0000')) errors.push('Body must not contain control characters.');
  }

  if (errors.length > 0) return { errors };

  const params: ReviseParams = {
    target: card.id,
    owner,
    title,
    draft: values.draft,
  };
  if (proposal) {
    params.domain = domain;
    params.page = slug;
    params.text = normalizeSingleLine(values.body);
  } else {
    params.body = values.body;
  }
  if (anchors.length > 0) params.anchors = anchors;
  return { params, errors: [] };
}

// ---- Setup / settings ----

export interface SetupFormValues {
  repo: string;
  ontoBin: string;
}

export function validateSetupForm(values: SetupFormValues): string[] {
  const errors: string[] = [];
  const repo = values.repo.trim();
  if (repo.length === 0) errors.push('Repository path is required.');
  const bin = values.ontoBin.trim();
  if (bin.length > 1000) errors.push('CLI path must be at most 1000 characters.');
  else if (hasControlCharacters(bin)) errors.push('CLI path must not contain control characters.');
  return errors;
}
