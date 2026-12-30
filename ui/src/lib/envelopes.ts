// Types and type guards for the versioned ontopunk JSON envelopes (docs/contracts.md).

export type StateName = 'fresh' | 'needs-review' | 'stale' | 'draft';
export type AnchorState = 'fresh' | 'changed' | 'missing' | 'draft';

export interface Counts {
  pages: number;
  fresh: number;
  needs_review: number;
  stale: number;
  draft: number;
}

export interface DomainSummary {
  name: string;
  steward: string | null;
  scope: string | null;
  counts: Counts;
}

export interface PageSummary {
  id: string;
  domain: string;
  slug: string;
  path: string;
  title: string | null;
  owner: string | null;
  status: string | null;
  state: StateName;
  reasons: string[];
}

export interface LintFinding {
  path: string;
  line: number;
  message: string;
}

export interface CheckInfo {
  page: string;
  rule: string;
  reasons: string[];
}

export interface PendingCandidates {
  notes: number;
  snippets: number;
  total: number;
}

export interface ReviewPayload {
  schema: 'ontopunk.review/1';
  counts: Counts;
  domains: DomainSummary[];
  by_state: {
    fresh: PageSummary[];
    needs_review: PageSummary[];
    stale: PageSummary[];
    draft: PageSummary[];
  };
  pending_candidates: PendingCandidates;
  lint: LintFinding[];
}

export interface DomainsPayload {
  schema: 'ontopunk.domains/1';
  counts: Counts;
  domains: DomainSummary[];
  lint: LintFinding[];
}

export interface DomainPayload {
  schema: 'ontopunk.domain/1';
  domain: DomainSummary;
  pages: PageSummary[];
  lint: LintFinding[];
}

export interface CheckPayload {
  schema: 'ontopunk.check/2';
  ok: boolean;
  lint: LintFinding[];
  info: CheckInfo[];
}

export interface InboxCounts {
  proposals: number;
  needs_review: number;
  new_pages: number;
  total: number;
}

export interface InboxDefaults {
  domain: string | null;
  slug: string;
  title: string | null;
  owner: string | null;
  anchors: string[];
  ready: boolean;
  missing: string[];
}

export interface InboxDiff {
  path: string;
  kind: 'diff' | 'commit' | 'none';
  text: string | null;
}

export interface InboxAnchor {
  text: string;
  path: string;
  symbol: string | null;
  state: AnchorState;
  exists: boolean;
  reasons: string[];
}

export interface ProposalCard {
  id: string;
  kind: 'note' | 'snippet';
  text: string;
  title: string;
  source: string;
  sources: string[];
  domain: string | null;
  page_hint: string | null;
  anchors: string[];
  files: string[];
  diff: InboxDiff[];
  state: 'fresh' | 'stale';
  reasons: string[];
  defaults: InboxDefaults;
}

export interface PageCard {
  id: string;
  kind: 'page';
  path: string;
  title: string | null;
  owner: string | null;
  status: string | null;
  state: StateName;
  reasons: string[];
  text: string;
  anchors: InboxAnchor[];
  files: string[];
  diff: InboxDiff[];
  defaults: InboxDefaults;
}

export type InboxCard = ProposalCard | PageCard;

export interface InboxPayload {
  schema: 'ontopunk.inbox/1';
  counts: InboxCounts;
  sections: {
    proposals: ProposalCard[];
    needs_review: PageCard[];
    new_pages: PageCard[];
  };
  lint: LintFinding[];
}

export type KnowledgeState = 'proposed' | 'justified' | 'contested' | 'refuted' | 'superseded';

export interface KnowledgeImpact {
  red: string[];
  yellow: string[];
}

export interface KnowledgeStatePayload {
  schema: 'ontopunk.knowledge_state/1';
  states: Record<string, KnowledgeState>;
  affected: string[];
  proofs: Record<string, string>;
  impact: Record<string, KnowledgeImpact>;
}

export interface KnowledgeInboxCounts {
  contested: number;
  refuted: number;
  affected: number;
  proposed: number;
  total: number;
}

export interface KnowledgeInboxPayload {
  schema: 'ontopunk.knowledge_inbox/1';
  counts: KnowledgeInboxCounts;
  sections: {
    contested: string[];
    refuted: string[];
    affected: string[];
    proposed: string[];
  };
}

export interface KnowledgeEventPayload {
  schema: 'ontopunk.knowledge_event/1';
  type: 'doubt' | 'resolution';
  event: string;
  created: boolean;
  target: string;
}

export type KnowledgeKind =
  | 'concept'
  | 'claim'
  | 'argument'
  | 'issue'
  | 'decision'
  | 'structure-note';

export type KnowledgeRelation =
  | 'about'
  | 'supports'
  | 'objects_to'
  | 'answers'
  | 'contradicts'
  | 'derived_from'
  | 'quotes'
  | 'broader'
  | 'part_of'
  | 'supersedes';

export interface KnowledgeGraphNode {
  id: string;
  kind: KnowledgeKind;
  title: string;
  domain: string;
  local: string;
  state: KnowledgeState;
  affected: boolean;
  proof: string | null;
  evidence: string | null;
}

export interface KnowledgeGraphEdge {
  id: string;
  source: string;
  target: string;
  relation: KnowledgeRelation;
  note: string | null;
}

export interface KnowledgeGraphPayload {
  schema: 'ontopunk.knowledge_graph/1';
  nodes: KnowledgeGraphNode[];
  edges: KnowledgeGraphEdge[];
  impact: Record<string, KnowledgeImpact>;
}

export type KnowledgeKeyRole = 'recorder' | 'sealer' | 'vocab' | 'witness' | 'human';

export interface KnowledgeKey {
  role: KnowledgeKeyRole;
  label: string;
  fingerprint: string;
  public_key: string;
}

export interface KnowledgeKeysPayload {
  schema: 'ontopunk.knowledge_keys/1';
  keys: KnowledgeKey[];
}

export interface RevisePayload {
  schema: 'ontopunk.revise/1';
  action: 'revised';
  target: string;
  page: string;
  path: string;
  status: 'certified' | 'draft';
  state: 'fresh' | 'draft';
  candidate_id: string | null;
  certified_commit: string | null;
}

export interface InitPayload {
  schema: 'ontopunk.init/1';
  created: string[];
  existing: string[];
  gitignore: 'created' | 'updated' | 'unchanged';
  domain: string | null;
}

export type RepoState = 'ready' | 'missing' | 'uninitialized';

export interface RepoEntry {
  path: string;
  name: string;
  state: RepoState;
}

export interface ReposPayload {
  schema: 'ontopunk.repos/1';
  counts: {
    total: number;
    ready: number;
    missing: number;
    uninitialized: number;
  };
  repos: RepoEntry[];
  warning: string | null;
}

export interface LearnSnippet {
  id: string;
  kind: 'snippet';
  source_kind: 'doc' | 'comment' | 'commit';
  source_path: string;
  source_ref: string;
  source_sha256: string;
  source_time: number;
  text: string;
  term: string;
}

export interface LearnPayload {
  schema: 'ontopunk.learn/1';
  history: number;
  include: string[];
  exclude: string[];
  path: string;
  counts: {
    total: number;
    doc: number;
    comment: number;
    commit: number;
    suppressed: number;
  };
  snippets: LearnSnippet[];
}

export interface AnchorView {
  kind: 'diff' | 'commit' | 'none';
  text: string | null;
}

export interface PageAnchor {
  anchor: string;
  path: string;
  symbol: string | null;
  state: AnchorState;
  exists: boolean;
  reasons: string[];
  anchor_view: AnchorView;
}

export interface SectionLine {
  line: number;
  text: string;
}

export interface PageSection {
  name: string | null;
  heading: string | null;
  line: number;
  lines: SectionLine[];
}

export interface PageHeader {
  title: string | null;
  owner: string | null;
  status: string | null;
  anchors: string[];
  sources: string[];
  certified_anchors: string[];
  certified_body: string | null;
  certified_commit: string | null;
}

export interface PagePayload {
  schema: 'ontopunk.page/1';
  id: string;
  domain: string;
  slug: string;
  path: string;
  state: StateName;
  reasons: string[];
  header: PageHeader;
  sections: PageSection[];
  anchors: PageAnchor[];
  lint: LintFinding[];
}

export interface Candidate {
  id: string;
  kind: 'note' | 'snippet';
  status: 'pending' | 'promoted' | 'dismissed';
  state: 'fresh' | 'stale';
  reasons: string[];
  text: string;
  title: string;
  source: string;
  sources: string[];
  domain: string | null;
  page: string | null;
  promoted_page: string | null;
  anchors: string[];
  created_commit: string | null;
  term: string | null;
  source_kind: string | null;
  source_path: string | null;
  source_ref: string | null;
}

export interface CandidatesPayload {
  schema: 'ontopunk.candidates/1';
  status_filter: string | null;
  counts: {
    pending: number;
    promoted: number;
    dismissed: number;
    total: number;
  };
  candidates: Candidate[];
}

export interface DomainGraphNode {
  id: string;
  type: 'domain';
  label: string;
  name: string;
  steward: string | null;
  scope: string | null;
}

export interface PageGraphNode {
  id: string;
  type: 'page';
  label: string;
  page: string;
  domain: string;
  slug: string;
  path: string;
  title: string | null;
  status: string | null;
  state: StateName;
  reasons: string[];
}

export interface AnchorGraphNode {
  id: string;
  type: 'anchor';
  label: string;
  anchor: string;
  path: string;
  symbol: string | null;
  missing: boolean;
}

export type GraphNode = DomainGraphNode | PageGraphNode | AnchorGraphNode;

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  kind: 'domain-page' | 'page-anchor';
}

export interface GraphPayload {
  schema: 'ontopunk.graph/1';
  domain_filter: string | null;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface Components {
  phrase: number;
  title: number;
  body: number;
  anchors: number;
  tokens: number;
  note_reference: number;
}

export interface BriefItem {
  id: string;
  kind: 'page' | 'candidate';
  status: string | null;
  tier: number;
  state: StateName;
  title: string;
  body: string;
  source: string;
  anchors: string[];
  reasons: string[];
  score: number;
  components: Components;
  citations: string[];
  unverified: boolean;
  truncated: boolean;
}

export interface OmittedItem {
  id: string;
  reason: string;
}

export interface BriefPayload {
  schema: 'ontopunk.brief/1';
  task: string | null;
  domain: string | null;
  max_chars: number;
  counts: {
    pages: number;
    certified: number;
    draft: number;
    needs_review: number;
    stale: number;
    candidates: number;
  };
  markdown: string;
  items: BriefItem[];
  omitted: OmittedItem[];
  warnings: string[];
  lint_errors: number;
}

export interface SearchResult {
  kind: 'page' | 'candidate';
  id: string;
  title: string;
  status: string | null;
  state: StateName;
  domain: string | null;
  path: string | null;
  source: string;
  score: number;
  components: Components;
  tier: number;
  freshness: number;
  helpful_net: number;
  included: number;
  reasons: string[];
  unverified: boolean;
}

export interface SearchPayload {
  schema: 'ontopunk.search/1';
  query: string;
  tokens: string[];
  domain: string | null;
  status: string | null;
  kind: string | null;
  limit: number;
  counts: {
    pages: number;
    candidates: number;
    total: number;
  };
  results: SearchResult[];
  warnings: string[];
}

export interface ErrorPayload {
  schema: 'ontopunk.error/1';
  category: 'violation' | 'cannot-judge';
  message: string;
  exit_code: number;
}

export interface CertifyPayload {
  schema: 'ontopunk.certify/1';
  action: 'created' | 'certified' | 'demoted';
  page: string;
  path: string;
  status: string;
  state: string;
  candidate_id: string | null;
  certified_commit: string | null;
}

export interface DiscardPayload {
  schema: 'ontopunk.discard/1';
  id: string;
  kind: string;
  newly_dismissed: boolean;
}

export interface FeedbackPayload {
  schema: 'ontopunk.feedback/1';
  target: string;
  target_kind: string;
  kind: 'helpful' | 'unhelpful';
  written: boolean;
  warning: string | null;
  counters: {
    included: number;
    helpful: number;
    unhelpful: number;
  };
}

export type Envelope =
  | ReviewPayload
  | DomainsPayload
  | DomainPayload
  | CheckPayload
  | InboxPayload
  | KnowledgeStatePayload
  | KnowledgeInboxPayload
  | KnowledgeEventPayload
  | KnowledgeGraphPayload
  | KnowledgeKeysPayload
  | RevisePayload
  | InitPayload
  | ReposPayload
  | LearnPayload
  | PagePayload
  | CandidatesPayload
  | GraphPayload
  | BriefPayload
  | SearchPayload
  | ErrorPayload
  | CertifyPayload
  | DiscardPayload
  | FeedbackPayload;

export type SchemaName = Envelope['schema'];

type Guard<T> = (value: unknown) => value is T;

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export const isString: Guard<string> = (value): value is string => typeof value === 'string';
export const isBoolean: Guard<boolean> = (value): value is boolean => typeof value === 'boolean';
export const isFiniteNumber: Guard<number> = (value): value is number =>
  typeof value === 'number' && Number.isFinite(value);
export const isStringOrNull: Guard<string | null> = (value): value is string | null =>
  value === null || typeof value === 'string';

function arrayOf<T>(guard: Guard<T>): Guard<T[]> {
  return (value): value is T[] => Array.isArray(value) && value.every((item) => guard(item));
}

function oneOf<T extends string>(values: readonly T[]): Guard<T> {
  return (value): value is T => typeof value === 'string' && (values as readonly string[]).includes(value);
}

export const STATE_NAMES: readonly StateName[] = ['fresh', 'needs-review', 'stale', 'draft'];
export const ANCHOR_STATES: readonly AnchorState[] = ['fresh', 'changed', 'missing', 'draft'];

export const isStateName = oneOf(STATE_NAMES);
export const isAnchorState = oneOf(ANCHOR_STATES);

const isStringArray = arrayOf(isString);

export function isCounts(value: unknown): value is Counts {
  return (
    isRecord(value) &&
    isFiniteNumber(value.pages) &&
    isFiniteNumber(value.fresh) &&
    isFiniteNumber(value.needs_review) &&
    isFiniteNumber(value.stale) &&
    isFiniteNumber(value.draft)
  );
}

export function isDomainSummary(value: unknown): value is DomainSummary {
  return (
    isRecord(value) &&
    isString(value.name) &&
    isStringOrNull(value.steward) &&
    isStringOrNull(value.scope) &&
    isCounts(value.counts)
  );
}

export function isPageSummary(value: unknown): value is PageSummary {
  return (
    isRecord(value) &&
    isString(value.id) &&
    isString(value.domain) &&
    isString(value.slug) &&
    isString(value.path) &&
    isStringOrNull(value.title) &&
    isStringOrNull(value.owner) &&
    isStringOrNull(value.status) &&
    isStateName(value.state) &&
    isStringArray(value.reasons)
  );
}

export function isLintFinding(value: unknown): value is LintFinding {
  return (
    isRecord(value) &&
    isString(value.path) &&
    isFiniteNumber(value.line) &&
    isString(value.message)
  );
}

export function isCheckInfo(value: unknown): value is CheckInfo {
  return (
    isRecord(value) &&
    isString(value.page) &&
    isString(value.rule) &&
    isStringArray(value.reasons)
  );
}

export function isPendingCandidates(value: unknown): value is PendingCandidates {
  return (
    isRecord(value) &&
    isFiniteNumber(value.notes) &&
    isFiniteNumber(value.snippets) &&
    isFiniteNumber(value.total)
  );
}

export function isReviewPayload(value: unknown): value is ReviewPayload {
  if (!isRecord(value) || value.schema !== 'ontopunk.review/1') return false;
  const byState = value.by_state;
  return (
    isCounts(value.counts) &&
    arrayOf(isDomainSummary)(value.domains) &&
    isRecord(byState) &&
    arrayOf(isPageSummary)(byState.fresh) &&
    arrayOf(isPageSummary)(byState.needs_review) &&
    arrayOf(isPageSummary)(byState.stale) &&
    arrayOf(isPageSummary)(byState.draft) &&
    isPendingCandidates(value.pending_candidates) &&
    arrayOf(isLintFinding)(value.lint)
  );
}

export function isDomainsPayload(value: unknown): value is DomainsPayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.domains/1' &&
    isCounts(value.counts) &&
    arrayOf(isDomainSummary)(value.domains) &&
    arrayOf(isLintFinding)(value.lint)
  );
}

export function isDomainPayload(value: unknown): value is DomainPayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.domain/1' &&
    isDomainSummary(value.domain) &&
    arrayOf(isPageSummary)(value.pages) &&
    arrayOf(isLintFinding)(value.lint)
  );
}

export function isCheckPayload(value: unknown): value is CheckPayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.check/2' &&
    isBoolean(value.ok) &&
    arrayOf(isLintFinding)(value.lint) &&
    arrayOf(isCheckInfo)(value.info)
  );
}

export function isInboxDefaults(value: unknown): value is InboxDefaults {
  return (
    isRecord(value) &&
    isStringOrNull(value.domain) &&
    isString(value.slug) &&
    isStringOrNull(value.title) &&
    isStringOrNull(value.owner) &&
    isStringArray(value.anchors) &&
    isBoolean(value.ready) &&
    isStringArray(value.missing)
  );
}

export function isInboxDiff(value: unknown): value is InboxDiff {
  return (
    isRecord(value) &&
    isString(value.path) &&
    oneOf(['diff', 'commit', 'none'] as const)(value.kind) &&
    isStringOrNull(value.text)
  );
}

export function isInboxAnchor(value: unknown): value is InboxAnchor {
  return (
    isRecord(value) &&
    isString(value.text) &&
    isString(value.path) &&
    isStringOrNull(value.symbol) &&
    isAnchorState(value.state) &&
    isBoolean(value.exists) &&
    isStringArray(value.reasons)
  );
}

export function isProposalCard(value: unknown): value is ProposalCard {
  return (
    isRecord(value) &&
    isString(value.id) &&
    oneOf(['note', 'snippet'] as const)(value.kind) &&
    isString(value.text) &&
    isString(value.title) &&
    isString(value.source) &&
    isStringArray(value.sources) &&
    isStringOrNull(value.domain) &&
    isStringOrNull(value.page_hint) &&
    isStringArray(value.anchors) &&
    isStringArray(value.files) &&
    arrayOf(isInboxDiff)(value.diff) &&
    oneOf(['fresh', 'stale'] as const)(value.state) &&
    isStringArray(value.reasons) &&
    isInboxDefaults(value.defaults)
  );
}

export function isPageCard(value: unknown): value is PageCard {
  return (
    isRecord(value) &&
    isString(value.id) &&
    value.kind === 'page' &&
    isString(value.path) &&
    isStringOrNull(value.title) &&
    isStringOrNull(value.owner) &&
    isStringOrNull(value.status) &&
    isStateName(value.state) &&
    isStringArray(value.reasons) &&
    isString(value.text) &&
    arrayOf(isInboxAnchor)(value.anchors) &&
    isStringArray(value.files) &&
    arrayOf(isInboxDiff)(value.diff) &&
    isInboxDefaults(value.defaults)
  );
}

export function isInboxPayload(value: unknown): value is InboxPayload {
  if (!isRecord(value) || value.schema !== 'ontopunk.inbox/1') return false;
  const counts = value.counts;
  const sections = value.sections;
  return (
    isRecord(counts) &&
    isFiniteNumber(counts.proposals) &&
    isFiniteNumber(counts.needs_review) &&
    isFiniteNumber(counts.new_pages) &&
    isFiniteNumber(counts.total) &&
    isRecord(sections) &&
    arrayOf(isProposalCard)(sections.proposals) &&
    arrayOf(isPageCard)(sections.needs_review) &&
    arrayOf(isPageCard)(sections.new_pages) &&
    arrayOf(isLintFinding)(value.lint)
  );
}

export function isRevisePayload(value: unknown): value is RevisePayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.revise/1' &&
    value.action === 'revised' &&
    isString(value.target) &&
    isString(value.page) &&
    isString(value.path) &&
    oneOf(['certified', 'draft'] as const)(value.status) &&
    oneOf(['fresh', 'draft'] as const)(value.state) &&
    isStringOrNull(value.candidate_id) &&
    isStringOrNull(value.certified_commit)
  );
}

export function isInitPayload(value: unknown): value is InitPayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.init/1' &&
    isStringArray(value.created) &&
    isStringArray(value.existing) &&
    oneOf(['created', 'updated', 'unchanged'] as const)(value.gitignore) &&
    isStringOrNull(value.domain)
  );
}

export function isRepoEntry(value: unknown): value is RepoEntry {
  return (
    isRecord(value) &&
    isString(value.path) &&
    isString(value.name) &&
    oneOf(['ready', 'missing', 'uninitialized'] as const)(value.state)
  );
}

export function isReposPayload(value: unknown): value is ReposPayload {
  if (!isRecord(value) || value.schema !== 'ontopunk.repos/1') return false;
  const counts = value.counts;
  return (
    isRecord(counts) &&
    isFiniteNumber(counts.total) &&
    isFiniteNumber(counts.ready) &&
    isFiniteNumber(counts.missing) &&
    isFiniteNumber(counts.uninitialized) &&
    arrayOf(isRepoEntry)(value.repos) &&
    isStringOrNull(value.warning)
  );
}

export function isLearnSnippet(value: unknown): value is LearnSnippet {
  return (
    isRecord(value) &&
    isString(value.id) &&
    value.kind === 'snippet' &&
    oneOf(['doc', 'comment', 'commit'] as const)(value.source_kind) &&
    isString(value.source_path) &&
    isString(value.source_ref) &&
    isString(value.source_sha256) &&
    isFiniteNumber(value.source_time) &&
    isString(value.text) &&
    isString(value.term)
  );
}

export function isLearnPayload(value: unknown): value is LearnPayload {
  if (!isRecord(value) || value.schema !== 'ontopunk.learn/1') return false;
  const counts = value.counts;
  return (
    isFiniteNumber(value.history) &&
    isStringArray(value.include) &&
    isStringArray(value.exclude) &&
    isString(value.path) &&
    isRecord(counts) &&
    isFiniteNumber(counts.total) &&
    isFiniteNumber(counts.doc) &&
    isFiniteNumber(counts.comment) &&
    isFiniteNumber(counts.commit) &&
    isFiniteNumber(counts.suppressed) &&
    arrayOf(isLearnSnippet)(value.snippets)
  );
}

export function isAnchorView(value: unknown): value is AnchorView {
  return (
    isRecord(value) &&
    oneOf(['diff', 'commit', 'none'] as const)(value.kind) &&
    isStringOrNull(value.text)
  );
}

export function isPageAnchor(value: unknown): value is PageAnchor {
  return (
    isRecord(value) &&
    isString(value.anchor) &&
    isString(value.path) &&
    isStringOrNull(value.symbol) &&
    isAnchorState(value.state) &&
    isBoolean(value.exists) &&
    isStringArray(value.reasons) &&
    isAnchorView(value.anchor_view)
  );
}

export function isSectionLine(value: unknown): value is SectionLine {
  return isRecord(value) && isFiniteNumber(value.line) && isString(value.text);
}

export function isPageSection(value: unknown): value is PageSection {
  return (
    isRecord(value) &&
    isStringOrNull(value.name) &&
    isStringOrNull(value.heading) &&
    isFiniteNumber(value.line) &&
    arrayOf(isSectionLine)(value.lines)
  );
}

export function isPageHeader(value: unknown): value is PageHeader {
  return (
    isRecord(value) &&
    isStringOrNull(value.title) &&
    isStringOrNull(value.owner) &&
    isStringOrNull(value.status) &&
    isStringArray(value.anchors) &&
    isStringArray(value.sources) &&
    isStringArray(value.certified_anchors) &&
    isStringOrNull(value.certified_body) &&
    isStringOrNull(value.certified_commit)
  );
}

export function isPagePayload(value: unknown): value is PagePayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.page/1' &&
    isString(value.id) &&
    isString(value.domain) &&
    isString(value.slug) &&
    isString(value.path) &&
    isStateName(value.state) &&
    isStringArray(value.reasons) &&
    isPageHeader(value.header) &&
    arrayOf(isPageSection)(value.sections) &&
    arrayOf(isPageAnchor)(value.anchors) &&
    arrayOf(isLintFinding)(value.lint)
  );
}

export function isCandidate(value: unknown): value is Candidate {
  return (
    isRecord(value) &&
    isString(value.id) &&
    oneOf(['note', 'snippet'] as const)(value.kind) &&
    oneOf(['pending', 'promoted', 'dismissed'] as const)(value.status) &&
    oneOf(['fresh', 'stale'] as const)(value.state) &&
    isStringArray(value.reasons) &&
    isString(value.text) &&
    isString(value.title) &&
    isString(value.source) &&
    isStringArray(value.sources) &&
    isStringOrNull(value.domain) &&
    isStringOrNull(value.page) &&
    isStringOrNull(value.promoted_page) &&
    isStringArray(value.anchors) &&
    isStringOrNull(value.created_commit) &&
    isStringOrNull(value.term) &&
    isStringOrNull(value.source_kind) &&
    isStringOrNull(value.source_path) &&
    isStringOrNull(value.source_ref)
  );
}

export function isCandidatesPayload(value: unknown): value is CandidatesPayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.candidates/1' &&
    isStringOrNull(value.status_filter) &&
    isRecord(value.counts) &&
    isFiniteNumber(value.counts.pending) &&
    isFiniteNumber(value.counts.promoted) &&
    isFiniteNumber(value.counts.dismissed) &&
    isFiniteNumber(value.counts.total) &&
    arrayOf(isCandidate)(value.candidates)
  );
}

export function isDomainGraphNode(value: unknown): value is DomainGraphNode {
  return (
    isRecord(value) &&
    value.type === 'domain' &&
    isString(value.id) &&
    isString(value.label) &&
    isString(value.name) &&
    isStringOrNull(value.steward) &&
    isStringOrNull(value.scope)
  );
}

export function isPageGraphNode(value: unknown): value is PageGraphNode {
  return (
    isRecord(value) &&
    value.type === 'page' &&
    isString(value.id) &&
    isString(value.label) &&
    isString(value.page) &&
    isString(value.domain) &&
    isString(value.slug) &&
    isString(value.path) &&
    isStringOrNull(value.title) &&
    isStringOrNull(value.status) &&
    isStateName(value.state) &&
    isStringArray(value.reasons)
  );
}

export function isAnchorGraphNode(value: unknown): value is AnchorGraphNode {
  return (
    isRecord(value) &&
    value.type === 'anchor' &&
    isString(value.id) &&
    isString(value.label) &&
    isString(value.anchor) &&
    isString(value.path) &&
    isStringOrNull(value.symbol) &&
    isBoolean(value.missing)
  );
}

export function isGraphNode(value: unknown): value is GraphNode {
  return isDomainGraphNode(value) || isPageGraphNode(value) || isAnchorGraphNode(value);
}

export function isGraphEdge(value: unknown): value is GraphEdge {
  return (
    isRecord(value) &&
    isString(value.id) &&
    isString(value.source) &&
    isString(value.target) &&
    oneOf(['domain-page', 'page-anchor'] as const)(value.kind)
  );
}

export function isGraphPayload(value: unknown): value is GraphPayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.graph/1' &&
    isStringOrNull(value.domain_filter) &&
    arrayOf(isGraphNode)(value.nodes) &&
    arrayOf(isGraphEdge)(value.edges)
  );
}

export function isComponents(value: unknown): value is Components {
  return (
    isRecord(value) &&
    isFiniteNumber(value.phrase) &&
    isFiniteNumber(value.title) &&
    isFiniteNumber(value.body) &&
    isFiniteNumber(value.anchors) &&
    isFiniteNumber(value.tokens) &&
    isFiniteNumber(value.note_reference)
  );
}

export function isBriefItem(value: unknown): value is BriefItem {
  return (
    isRecord(value) &&
    isString(value.id) &&
    oneOf(['page', 'candidate'] as const)(value.kind) &&
    isStringOrNull(value.status) &&
    isFiniteNumber(value.tier) &&
    isStateName(value.state) &&
    isString(value.title) &&
    isString(value.body) &&
    isString(value.source) &&
    isStringArray(value.anchors) &&
    isStringArray(value.reasons) &&
    isFiniteNumber(value.score) &&
    isComponents(value.components) &&
    isStringArray(value.citations) &&
    isBoolean(value.unverified) &&
    isBoolean(value.truncated)
  );
}

export function isBriefPayload(value: unknown): value is BriefPayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.brief/1' &&
    isStringOrNull(value.task) &&
    isStringOrNull(value.domain) &&
    isFiniteNumber(value.max_chars) &&
    isRecord(value.counts) &&
    isFiniteNumber(value.counts.pages) &&
    isFiniteNumber(value.counts.certified) &&
    isFiniteNumber(value.counts.draft) &&
    isFiniteNumber(value.counts.needs_review) &&
    isFiniteNumber(value.counts.stale) &&
    isFiniteNumber(value.counts.candidates) &&
    isString(value.markdown) &&
    arrayOf(isBriefItem)(value.items) &&
    arrayOf(
      (item): item is OmittedItem =>
        isRecord(item) && isString(item.id) && isString(item.reason),
    )(value.omitted) &&
    isStringArray(value.warnings) &&
    isFiniteNumber(value.lint_errors)
  );
}

export function isSearchResult(value: unknown): value is SearchResult {
  return (
    isRecord(value) &&
    oneOf(['page', 'candidate'] as const)(value.kind) &&
    isString(value.id) &&
    isString(value.title) &&
    isStringOrNull(value.status) &&
    isStateName(value.state) &&
    isStringOrNull(value.domain) &&
    isStringOrNull(value.path) &&
    isString(value.source) &&
    isFiniteNumber(value.score) &&
    isComponents(value.components) &&
    isFiniteNumber(value.tier) &&
    isFiniteNumber(value.freshness) &&
    isFiniteNumber(value.helpful_net) &&
    isFiniteNumber(value.included) &&
    isStringArray(value.reasons) &&
    isBoolean(value.unverified)
  );
}

export function isSearchPayload(value: unknown): value is SearchPayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.search/1' &&
    isString(value.query) &&
    isStringArray(value.tokens) &&
    isStringOrNull(value.domain) &&
    isStringOrNull(value.status) &&
    isStringOrNull(value.kind) &&
    isFiniteNumber(value.limit) &&
    isRecord(value.counts) &&
    isFiniteNumber(value.counts.pages) &&
    isFiniteNumber(value.counts.candidates) &&
    isFiniteNumber(value.counts.total) &&
    arrayOf(isSearchResult)(value.results) &&
    isStringArray(value.warnings)
  );
}

export function isErrorPayload(value: unknown): value is ErrorPayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.error/1' &&
    oneOf(['violation', 'cannot-judge'] as const)(value.category) &&
    isString(value.message) &&
    isFiniteNumber(value.exit_code)
  );
}

export function isCertifyPayload(value: unknown): value is CertifyPayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.certify/1' &&
    oneOf(['created', 'certified', 'demoted'] as const)(value.action) &&
    isString(value.page) &&
    isString(value.path) &&
    isString(value.status) &&
    isString(value.state) &&
    isStringOrNull(value.candidate_id) &&
    isStringOrNull(value.certified_commit)
  );
}

export function isDiscardPayload(value: unknown): value is DiscardPayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.discard/1' &&
    isString(value.id) &&
    isString(value.kind) &&
    isBoolean(value.newly_dismissed)
  );
}

export function isFeedbackPayload(value: unknown): value is FeedbackPayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.feedback/1' &&
    isString(value.target) &&
    isString(value.target_kind) &&
    oneOf(['helpful', 'unhelpful'] as const)(value.kind) &&
    isBoolean(value.written) &&
    isStringOrNull(value.warning) &&
    isRecord(value.counters) &&
    isFiniteNumber(value.counters.included) &&
    isFiniteNumber(value.counters.helpful) &&
    isFiniteNumber(value.counters.unhelpful)
  );
}

export const KNOWLEDGE_STATES: readonly KnowledgeState[] = [
  'proposed',
  'justified',
  'contested',
  'refuted',
  'superseded',
];

export const KNOWLEDGE_KINDS: readonly KnowledgeKind[] = [
  'concept',
  'claim',
  'argument',
  'issue',
  'decision',
  'structure-note',
];

export const KNOWLEDGE_RELATIONS: readonly KnowledgeRelation[] = [
  'about',
  'supports',
  'objects_to',
  'answers',
  'contradicts',
  'derived_from',
  'quotes',
  'broader',
  'part_of',
  'supersedes',
];

export const KNOWLEDGE_KEY_ROLES: readonly KnowledgeKeyRole[] = [
  'recorder',
  'sealer',
  'vocab',
  'witness',
  'human',
];

export const isKnowledgeState = oneOf(KNOWLEDGE_STATES);

export function isKnowledgeImpact(value: unknown): value is KnowledgeImpact {
  return isRecord(value) && isStringArray(value.red) && isStringArray(value.yellow);
}

export function isKnowledgeGraphNode(value: unknown): value is KnowledgeGraphNode {
  return (
    isRecord(value) &&
    isString(value.id) &&
    oneOf(KNOWLEDGE_KINDS)(value.kind) &&
    isString(value.title) &&
    isString(value.domain) &&
    isString(value.local) &&
    isKnowledgeState(value.state) &&
    isBoolean(value.affected) &&
    isStringOrNull(value.proof) &&
    isStringOrNull(value.evidence)
  );
}

export function isKnowledgeGraphEdge(value: unknown): value is KnowledgeGraphEdge {
  return (
    isRecord(value) &&
    isString(value.id) &&
    isString(value.source) &&
    isString(value.target) &&
    oneOf(KNOWLEDGE_RELATIONS)(value.relation) &&
    isStringOrNull(value.note)
  );
}

export function isKnowledgeGraphPayload(value: unknown): value is KnowledgeGraphPayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.knowledge_graph/1' &&
    arrayOf(isKnowledgeGraphNode)(value.nodes) &&
    arrayOf(isKnowledgeGraphEdge)(value.edges) &&
    isRecord(value.impact) &&
    Object.values(value.impact).every(isKnowledgeImpact)
  );
}

export function isKnowledgeKey(value: unknown): value is KnowledgeKey {
  return (
    isRecord(value) &&
    oneOf(KNOWLEDGE_KEY_ROLES)(value.role) &&
    isString(value.label) &&
    isString(value.fingerprint) &&
    isString(value.public_key)
  );
}

export function isKnowledgeKeysPayload(value: unknown): value is KnowledgeKeysPayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.knowledge_keys/1' &&
    arrayOf(isKnowledgeKey)(value.keys)
  );
}

export function isKnowledgeStatePayload(value: unknown): value is KnowledgeStatePayload {
  if (!isRecord(value) || value.schema !== 'ontopunk.knowledge_state/1') return false;
  if (!isRecord(value.states) || !Object.values(value.states).every(isKnowledgeState)) return false;
  if (!isRecord(value.proofs) || !Object.values(value.proofs).every(isString)) return false;
  if (!isStringArray(value.affected)) return false;
  return isRecord(value.impact) && Object.values(value.impact).every(isKnowledgeImpact);
}

export function isKnowledgeInboxPayload(value: unknown): value is KnowledgeInboxPayload {
  if (!isRecord(value) || value.schema !== 'ontopunk.knowledge_inbox/1') return false;
  const counts = value.counts;
  const sections = value.sections;
  return (
    isRecord(counts) &&
    isFiniteNumber(counts.contested) &&
    isFiniteNumber(counts.refuted) &&
    isFiniteNumber(counts.affected) &&
    isFiniteNumber(counts.proposed) &&
    isFiniteNumber(counts.total) &&
    isRecord(sections) &&
    isStringArray(sections.contested) &&
    isStringArray(sections.refuted) &&
    isStringArray(sections.affected) &&
    isStringArray(sections.proposed)
  );
}

export function isKnowledgeEventPayload(value: unknown): value is KnowledgeEventPayload {
  return (
    isRecord(value) &&
    value.schema === 'ontopunk.knowledge_event/1' &&
    oneOf(['doubt', 'resolution'] as const)(value.type) &&
    isString(value.event) &&
    isBoolean(value.created) &&
    isString(value.target)
  );
}

export const SCHEMA_GUARDS: Record<SchemaName, Guard<Envelope>> = {
  'ontopunk.review/1': isReviewPayload,
  'ontopunk.domains/1': isDomainsPayload,
  'ontopunk.domain/1': isDomainPayload,
  'ontopunk.check/2': isCheckPayload,
  'ontopunk.inbox/1': isInboxPayload,
  'ontopunk.knowledge_state/1': isKnowledgeStatePayload,
  'ontopunk.knowledge_inbox/1': isKnowledgeInboxPayload,
  'ontopunk.knowledge_event/1': isKnowledgeEventPayload,
  'ontopunk.knowledge_graph/1': isKnowledgeGraphPayload,
  'ontopunk.knowledge_keys/1': isKnowledgeKeysPayload,
  'ontopunk.revise/1': isRevisePayload,
  'ontopunk.init/1': isInitPayload,
  'ontopunk.repos/1': isReposPayload,
  'ontopunk.learn/1': isLearnPayload,
  'ontopunk.page/1': isPagePayload,
  'ontopunk.candidates/1': isCandidatesPayload,
  'ontopunk.graph/1': isGraphPayload,
  'ontopunk.brief/1': isBriefPayload,
  'ontopunk.search/1': isSearchPayload,
  'ontopunk.error/1': isErrorPayload,
  'ontopunk.certify/1': isCertifyPayload,
  'ontopunk.discard/1': isDiscardPayload,
  'ontopunk.feedback/1': isFeedbackPayload,
};

export function isSchemaName(value: unknown): value is SchemaName {
  return typeof value === 'string' && Object.prototype.hasOwnProperty.call(SCHEMA_GUARDS, value);
}

export function guardForSchema(schema: string): Guard<Envelope> | null {
  return isSchemaName(schema) ? SCHEMA_GUARDS[schema] : null;
}

export function payloadSchema(value: unknown): string | null {
  if (!isRecord(value) || typeof value.schema !== 'string') return null;
  return value.schema;
}

export function isEnvelope(value: unknown): value is Envelope {
  const schema = payloadSchema(value);
  const guard = schema === null ? null : guardForSchema(schema);
  return guard !== null && guard(value);
}
