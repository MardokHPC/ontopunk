// Mapping of the bridge result (exit code + envelope) to UI states.

import {
  isBriefPayload,
  isCheckPayload,
  isEnvelope,
  isErrorPayload,
  type BriefPayload,
  type CheckPayload,
  type Envelope,
  type ErrorPayload,
} from './envelopes';

export const METHOD_SCHEMAS = {
  review: 'ontopunk.review/1',
  inbox: 'ontopunk.inbox/1',
  page: 'ontopunk.page/1',
  candidates: 'ontopunk.candidates/1',
  graph: 'ontopunk.graph/1',
  domains: 'ontopunk.domains/1',
  domain: 'ontopunk.domain/1',
  brief_preview: 'ontopunk.brief/1',
  search: 'ontopunk.search/1',
  check: 'ontopunk.check/2',
  certify_candidate: 'ontopunk.certify/1',
  certify_page: 'ontopunk.certify/1',
  demote_page: 'ontopunk.certify/1',
  revise: 'ontopunk.revise/1',
  discard: 'ontopunk.discard/1',
  feedback: 'ontopunk.feedback/1',
  brief_mark_used: 'ontopunk.brief/1',
  init: 'ontopunk.init/1',
  repos: 'ontopunk.repos/1',
  learn: 'ontopunk.learn/1',
  knowledge_state: 'ontopunk.knowledge_state/1',
  knowledge_inbox: 'ontopunk.knowledge_inbox/1',
  knowledge_graph: 'ontopunk.knowledge_graph/1',
  knowledge_keys: 'ontopunk.knowledge_keys/1',
  knowledge_doubt: 'ontopunk.knowledge_event/1',
  knowledge_resolve: 'ontopunk.knowledge_event/1',
} as const;

export type OntoMethod = keyof typeof METHOD_SCHEMAS;
export type ExpectedSchema = (typeof METHOD_SCHEMAS)[OntoMethod];

// Exact shape of the result returned by the Tauri command onto_call.
export interface BridgeResult {
  ok: boolean;
  exit_code: number | null;
  schema: string | null;
  payload: unknown;
  stderr: string;
}

export const CHECK_CLI_HINT =
  'Check CLI: run `onto --version` in a terminal, or open Setup to set the CLI path.';

export type CallOutcome =
  | { kind: 'ok'; payload: Envelope }
  | {
      kind: 'violation';
      payload: ErrorPayload | CheckPayload | BriefPayload | null;
      message: string;
      stderr: string;
    }
  | {
      kind: 'blocked';
      title: string;
      message: string;
      stderr: string;
      hint: string | null;
      exitCode: number | null;
    };

export function firstLine(text: string): string | null {
  const lines = text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line.length > 0);
  return lines.length > 0 ? lines[0] : null;
}

function blocked(
  title: string,
  message: string,
  stderr: string,
  exitCode: number | null,
  hint: string | null,
): CallOutcome {
  return { kind: 'blocked', title, message, stderr, hint, exitCode };
}

function describeCheckViolation(payload: CheckPayload, stderr: string): string {
  const stderrLine = firstLine(stderr);
  if (payload.lint.length > 0) {
    const lint = payload.lint.length;
    return `Check failed: ${lint} lint error${lint === 1 ? '' : 's'}.`;
  }
  return stderrLine ?? 'The check reported structural lint findings.';
}

function describeBriefViolation(payload: BriefPayload, stderr: string): string {
  if (payload.lint_errors > 0) {
    return `Memory has ${payload.lint_errors} lint error${payload.lint_errors === 1 ? '' : 's'} (run onto check).`;
  }
  return firstLine(stderr) ?? 'The brief reported a validation problem.';
}

export function mapBridgeResult(result: BridgeResult): CallOutcome {
  const stderr = typeof result.stderr === 'string' ? result.stderr : '';
  const exitCode =
    typeof result.exit_code === 'number' && Number.isFinite(result.exit_code)
      ? result.exit_code
      : null;
  const payload = result.payload;

  if (result.ok && exitCode === 0) {
    if (isEnvelope(payload) && payload.schema !== 'ontopunk.error/1') {
      if (result.schema === null || result.schema === payload.schema) {
        return { kind: 'ok', payload };
      }
    }
    return blocked(
      'Unexpected CLI response',
      'The CLI answered with an envelope the app does not recognise.',
      stderr,
      0,
      CHECK_CLI_HINT,
    );
  }

  if (exitCode === 1) {
    if (isErrorPayload(payload) && payload.exit_code === 1) {
      return { kind: 'violation', payload, message: payload.message, stderr };
    }
    if (isCheckPayload(payload)) {
      return { kind: 'violation', payload, message: describeCheckViolation(payload, stderr), stderr };
    }
    if (isBriefPayload(payload)) {
      return { kind: 'violation', payload, message: describeBriefViolation(payload, stderr), stderr };
    }
    return blocked(
      'The CLI reported a violation without a usable payload',
      firstLine(stderr) ?? 'Exit code 1 did not include a JSON envelope the app can show.',
      stderr,
      1,
      CHECK_CLI_HINT,
    );
  }

  if (isErrorPayload(payload)) {
    return blocked(
      exitCode === 2 ? 'The onto CLI cannot judge this request (exit 2)' : 'The onto CLI reported an error',
      payload.message,
      stderr,
      exitCode,
      CHECK_CLI_HINT,
    );
  }

  if (exitCode === null) {
    return blocked(
      'The onto CLI could not be started',
      'The app could not run the onto CLI (spawn failure or timeout).',
      stderr,
      null,
      CHECK_CLI_HINT,
    );
  }

  if (exitCode === 2) {
    return blocked(
      'The onto CLI cannot judge this request (exit 2)',
      firstLine(stderr) ?? 'The CLI reported no details.',
      stderr,
      2,
      CHECK_CLI_HINT,
    );
  }

  if (exitCode === 0) {
    return blocked(
      'Unexpected CLI response',
      'The CLI answered with output the app does not recognise.',
      stderr,
      0,
      CHECK_CLI_HINT,
    );
  }

  return blocked(
    `The onto CLI exited with code ${exitCode}`,
    firstLine(stderr) ?? 'The CLI did not return a usable JSON envelope.',
    stderr,
    exitCode,
    CHECK_CLI_HINT,
  );
}
