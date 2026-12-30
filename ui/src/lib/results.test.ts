import { describe, expect, it } from 'vitest';
import benchBriefRaw from '../fixtures/bench-brief.json';
import benchCheckRaw from '../fixtures/bench-check.json';
import benchReviewRaw from '../fixtures/bench-review.json';
import errorExit1Raw from '../fixtures/error-exit1.json';
import errorExit2Raw from '../fixtures/error-exit2.json';
import { isBriefPayload, isCheckPayload, isErrorPayload, isReviewPayload } from './envelopes';
import {
  CHECK_CLI_HINT,
  firstLine,
  mapBridgeResult,
  METHOD_SCHEMAS,
  type BridgeResult,
} from './results';

function bridgeResult(overrides: Partial<BridgeResult>): BridgeResult {
  return {
    ok: false,
    exit_code: null,
    schema: null,
    payload: null,
    stderr: '',
    ...overrides,
  };
}

describe('method to expected schema map', () => {
  it('covers read and write methods', () => {
    expect(METHOD_SCHEMAS.review).toBe('ontopunk.review/1');
    expect(METHOD_SCHEMAS.inbox).toBe('ontopunk.inbox/1');
    expect(METHOD_SCHEMAS.page).toBe('ontopunk.page/1');
    expect(METHOD_SCHEMAS.candidates).toBe('ontopunk.candidates/1');
    expect(METHOD_SCHEMAS.graph).toBe('ontopunk.graph/1');
    expect(METHOD_SCHEMAS.domains).toBe('ontopunk.domains/1');
    expect(METHOD_SCHEMAS.domain).toBe('ontopunk.domain/1');
    expect(METHOD_SCHEMAS.brief_preview).toBe('ontopunk.brief/1');
    expect(METHOD_SCHEMAS.brief_mark_used).toBe('ontopunk.brief/1');
    expect(METHOD_SCHEMAS.search).toBe('ontopunk.search/1');
    expect(METHOD_SCHEMAS.check).toBe('ontopunk.check/2');
    expect(METHOD_SCHEMAS.certify_candidate).toBe('ontopunk.certify/1');
    expect(METHOD_SCHEMAS.certify_page).toBe('ontopunk.certify/1');
    expect(METHOD_SCHEMAS.demote_page).toBe('ontopunk.certify/1');
    expect(METHOD_SCHEMAS.revise).toBe('ontopunk.revise/1');
    expect(METHOD_SCHEMAS.discard).toBe('ontopunk.discard/1');
    expect(METHOD_SCHEMAS.feedback).toBe('ontopunk.feedback/1');
    expect(METHOD_SCHEMAS.init).toBe('ontopunk.init/1');
    expect(METHOD_SCHEMAS.repos).toBe('ontopunk.repos/1');
    expect(METHOD_SCHEMAS.learn).toBe('ontopunk.learn/1');
    expect(METHOD_SCHEMAS.knowledge_state).toBe('ontopunk.knowledge_state/1');
    expect(METHOD_SCHEMAS.knowledge_inbox).toBe('ontopunk.knowledge_inbox/1');
    expect(METHOD_SCHEMAS.knowledge_graph).toBe('ontopunk.knowledge_graph/1');
    expect(METHOD_SCHEMAS.knowledge_keys).toBe('ontopunk.knowledge_keys/1');
    expect(METHOD_SCHEMAS.knowledge_doubt).toBe('ontopunk.knowledge_event/1');
    expect(METHOD_SCHEMAS.knowledge_resolve).toBe('ontopunk.knowledge_event/1');
    expect(Object.keys(METHOD_SCHEMAS)).toHaveLength(26);
  });
});

describe('exit 0 mapping', () => {
  it('renders the payload of a valid envelope', () => {
    const outcome = mapBridgeResult(
      bridgeResult({
        ok: true,
        exit_code: 0,
        schema: 'ontopunk.review/1',
        payload: benchReviewRaw,
        stderr: 'onto: warning: usage unreadable\n',
      }),
    );
    expect(outcome.kind).toBe('ok');
    if (outcome.kind === 'ok') {
      expect(isReviewPayload(outcome.payload)).toBe(true);
    }
  });

  it('renders the repos payload of a valid envelope', () => {
    const reposPayload = {
      schema: 'ontopunk.repos/1',
      counts: { total: 1, ready: 1, missing: 0, uninitialized: 0 },
      repos: [{ path: '/srv/alpha', name: 'alpha', state: 'ready' }],
      warning: null,
    };
    const outcome = mapBridgeResult(
      bridgeResult({
        ok: true,
        exit_code: 0,
        schema: 'ontopunk.repos/1',
        payload: reposPayload,
      }),
    );
    expect(outcome.kind).toBe('ok');
    if (outcome.kind === 'ok') {
      expect(outcome.payload.schema).toBe('ontopunk.repos/1');
    }
  });

  it('blocks when ok is true but the payload is missing or invalid', () => {
    const missing = mapBridgeResult(
      bridgeResult({ ok: true, exit_code: 0, schema: 'ontopunk.review/1', payload: null }),
    );
    expect(missing.kind).toBe('blocked');
    if (missing.kind === 'blocked') {
      expect(missing.title).toContain('Unexpected CLI response');
      expect(missing.hint).toBe(CHECK_CLI_HINT);
    }

    const invalid = mapBridgeResult(
      bridgeResult({
        ok: true,
        exit_code: 0,
        schema: 'ontopunk.review/1',
        payload: { schema: 'ontopunk.review/1', counts: {} },
      }),
    );
    expect(invalid.kind).toBe('blocked');
  });

  it('blocks when the bridge marked the call not ok at exit 0', () => {
    const outcome = mapBridgeResult(
      bridgeResult({
        ok: false,
        exit_code: 0,
        schema: 'ontopunk.review/1',
        payload: benchReviewRaw,
        stderr: 'onto bridge: stdout schema ontopunk.page/1 does not match expected ontopunk.review/1',
      }),
    );
    expect(outcome.kind).toBe('blocked');
    if (outcome.kind === 'blocked') {
      expect(outcome.stderr).toContain('does not match expected');
      expect(outcome.exitCode).toBe(0);
    }
  });

  it('blocks when schema and payload schema disagree', () => {
    const outcome = mapBridgeResult(
      bridgeResult({
        ok: true,
        exit_code: 0,
        schema: 'ontopunk.page/1',
        payload: benchReviewRaw,
      }),
    );
    expect(outcome.kind).toBe('blocked');
  });

  it('never accepts an error envelope as an ok payload', () => {
    const outcome = mapBridgeResult(
      bridgeResult({
        ok: true,
        exit_code: 0,
        schema: 'ontopunk.error/1',
        payload: errorExit1Raw,
      }),
    );
    expect(outcome.kind).toBe('blocked');
  });
});

describe('exit 1 mapping (validation and structural lint)', () => {
  it('maps a violation error envelope to an in-place violation', () => {
    const outcome = mapBridgeResult(
      bridgeResult({
        ok: false,
        exit_code: 1,
        schema: 'ontopunk.error/1',
        payload: errorExit1Raw,
        stderr: 'onto: validation failed: anchor-missing src/missing.py\n',
      }),
    );
    expect(outcome.kind).toBe('violation');
    if (outcome.kind === 'violation') {
      expect(isErrorPayload(outcome.payload)).toBe(true);
      expect(outcome.message).toBe('validation failed: anchor-missing src/missing.py');
    }
  });

  it('maps a failed check envelope to a violation with its payload kept', () => {
    const failedCheck = {
      ...(benchCheckRaw as Record<string, unknown>),
      ok: false,
      lint: [{ path: 'memory/a/b.md', line: 2, message: 'missing title key' }],
    };
    const outcome = mapBridgeResult(
      bridgeResult({
        ok: false,
        exit_code: 1,
        schema: 'ontopunk.check/2',
        payload: failedCheck,
        stderr: 'onto: check failed: 1 lint error(s)\n',
      }),
    );
    expect(outcome.kind).toBe('violation');
    if (outcome.kind === 'violation') {
      expect(isCheckPayload(outcome.payload)).toBe(true);
      expect(outcome.message).toBe('Check failed: 1 lint error.');
    }
  });

  it('accepts check/2 informational rows on exit 0', () => {
    const outcome = mapBridgeResult(
      bridgeResult({
        ok: true,
        exit_code: 0,
        schema: 'ontopunk.check/2',
        payload: benchCheckRaw,
      }),
    );
    expect(outcome.kind).toBe('ok');
    if (outcome.kind === 'ok') {
      expect(isCheckPayload(outcome.payload)).toBe(true);
    }
  });

  it('maps a brief with lint errors to a violation naming the lint count', () => {
    const withLint = { ...(benchBriefRaw as Record<string, unknown>), lint_errors: 2 };
    const outcome = mapBridgeResult(
      bridgeResult({
        ok: false,
        exit_code: 1,
        schema: 'ontopunk.brief/1',
        payload: withLint,
        stderr: 'onto: brief: 2 lint error(s) in memory (run onto check)\n',
      }),
    );
    expect(outcome.kind).toBe('violation');
    if (outcome.kind === 'violation') {
      expect(isBriefPayload(outcome.payload)).toBe(true);
      expect(outcome.message).toContain('2 lint errors');
    }
  });

  it('blocks when exit 1 carries no usable payload', () => {
    const outcome = mapBridgeResult(
      bridgeResult({
        ok: false,
        exit_code: 1,
        stderr: 'onto: mysterious failure\n',
      }),
    );
    expect(outcome.kind).toBe('blocked');
    if (outcome.kind === 'blocked') {
      expect(outcome.message).toBe('onto: mysterious failure');
      expect(outcome.hint).toBe(CHECK_CLI_HINT);
      expect(outcome.exitCode).toBe(1);
    }
  });

  it('ignores an error envelope whose exit_code field disagrees', () => {
    const wrong = { ...(errorExit1Raw as Record<string, unknown>), exit_code: 2 };
    const outcome = mapBridgeResult(
      bridgeResult({
        ok: false,
        exit_code: 1,
        schema: 'ontopunk.error/1',
        payload: wrong,
      }),
    );
    expect(outcome.kind).toBe('blocked');
  });
});

describe('exit 2, non-JSON and spawn failure mapping (blocking error panel)', () => {
  it('shows the error envelope message for exit 2', () => {
    const outcome = mapBridgeResult(
      bridgeResult({
        ok: false,
        exit_code: 2,
        schema: 'ontopunk.error/1',
        payload: errorExit2Raw,
        stderr: 'onto: unknown page: billing/missing\n',
      }),
    );
    expect(outcome.kind).toBe('blocked');
    if (outcome.kind === 'blocked') {
      expect(outcome.message).toBe('unknown page: billing/missing');
      expect(outcome.title).toContain('exit 2');
      expect(outcome.stderr).toContain('unknown page');
      expect(outcome.hint).toBe(CHECK_CLI_HINT);
      expect(outcome.exitCode).toBe(2);
    }
  });

  it('uses the first stderr line when exit 2 has no envelope', () => {
    const outcome = mapBridgeResult(
      bridgeResult({
        ok: false,
        exit_code: 2,
        stderr: 'onto: usage: unrecognized arguments\nsecond line\n',
      }),
    );
    expect(outcome.kind).toBe('blocked');
    if (outcome.kind === 'blocked') {
      expect(outcome.message).toBe('onto: usage: unrecognized arguments');
      expect(outcome.hint).toBe(CHECK_CLI_HINT);
    }
  });

  it('blocks non-JSON stdout reported by the bridge', () => {
    const outcome = mapBridgeResult(
      bridgeResult({
        ok: false,
        exit_code: 0,
        stderr: 'stub noisy stderr\nonto bridge: CLI stdout is not a single JSON object',
      }),
    );
    expect(outcome.kind).toBe('blocked');
    if (outcome.kind === 'blocked') {
      expect(outcome.stderr).toContain('not a single JSON object');
      expect(outcome.exitCode).toBe(0);
      expect(outcome.message).toContain('does not recognise');
    }
  });

  it('blocks spawn failures and timeouts (exit_code null)', () => {
    const outcome = mapBridgeResult(
      bridgeResult({
        ok: false,
        exit_code: null,
        stderr: 'no onto CLI candidate answered --version\n  tried: cannot start python: not found',
      }),
    );
    expect(outcome.kind).toBe('blocked');
    if (outcome.kind === 'blocked') {
      expect(outcome.title).toContain('could not be started');
      expect(outcome.stderr).toContain('no onto CLI candidate answered');
      expect(outcome.hint).toBe(CHECK_CLI_HINT);
      expect(outcome.exitCode).toBeNull();
    }
  });

  it('blocks unexpected exit codes', () => {
    const outcome = mapBridgeResult(
      bridgeResult({ ok: false, exit_code: 3, stderr: 'onto: boom\n' }),
    );
    expect(outcome.kind).toBe('blocked');
    if (outcome.kind === 'blocked') {
      expect(outcome.title).toContain('exited with code 3');
      expect(outcome.message).toBe('onto: boom');
    }
  });

  it('tolerates malformed bridge results', () => {
    const outcome = mapBridgeResult({
      ok: false,
      exit_code: null,
      schema: null,
      payload: undefined,
      stderr: undefined as unknown as string,
    });
    expect(outcome.kind).toBe('blocked');
    if (outcome.kind === 'blocked') {
      expect(outcome.stderr).toBe('');
    }
  });
});

describe('firstLine helper', () => {
  it('returns the first non-empty trimmed line or null', () => {
    expect(firstLine('  \n  first  \nsecond')).toBe('first');
    expect(firstLine('\n\n')).toBeNull();
    expect(firstLine('only')).toBe('only');
  });
});
