// Tauri invoke wrapper: the webview can call only onto_call and onto_ping.

import type { BridgeResult, OntoMethod } from './results';

export interface PingResult {
  ok: boolean;
  version: string | null;
  onto_bin: string | null;
  repo: string | null;
  source: string | null;
  resolved: string | null;
  stderr: string;
}

export interface SettingsUpdate {
  repo?: string | null;
  onto_bin?: string | null;
}

export interface OntoBridge {
  call(method: OntoMethod, params?: Record<string, unknown>, repo?: string): Promise<BridgeResult>;
  ping(options?: SettingsUpdate): Promise<PingResult>;
}

function failureResult(error: unknown): BridgeResult {
  const text = error instanceof Error ? error.message : String(error);
  return {
    ok: false,
    exit_code: null,
    schema: null,
    payload: null,
    stderr: `Tauri bridge unavailable: ${text}`,
  };
}

function failurePing(error: unknown): PingResult {
  const text = error instanceof Error ? error.message : String(error);
  return {
    ok: false,
    version: null,
    onto_bin: null,
    repo: null,
    source: null,
    resolved: null,
    stderr: `Tauri bridge unavailable: ${text}`,
  };
}

// Dynamic import: pure tests can import modules without loading the Tauri runtime.
export function createTauriBridge(): OntoBridge {
  return {
    async call(method, params = {}, repo = '') {
      try {
        const { invoke } = await import('@tauri-apps/api/core');
        const result = await invoke<BridgeResult>('onto_call', { method, params, repo });
        return result;
      } catch (error) {
        return failureResult(error);
      }
    },
    async ping(options) {
      try {
        const { invoke } = await import('@tauri-apps/api/core');
        const result = await invoke<PingResult>('onto_ping', { options: options ?? null });
        return result;
      } catch (error) {
        return failurePing(error);
      }
    },
  };
}
