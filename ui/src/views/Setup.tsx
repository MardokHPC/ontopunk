import { useEffect, useRef, useState } from 'react';
import { useClient } from '../client';
import { CopyButton } from '../components/CopyButton';
import { InlineNotice } from '../components/ErrorPanel';
import { RepoList } from '../components/RepoList';
import type { PingResult, SettingsUpdate } from '../lib/bridge';
import { isInitPayload, type ReposPayload } from '../lib/envelopes';
import { validateSetupForm } from '../lib/forms';
import { sortRepoEntries } from '../lib/repos';
import type { CallOutcome } from '../lib/results';
import { routeHref } from '../routes';

export const INSTALL_COMMANDS = [
  'cd <ontopunk checkout>',
  'python -m pip install -e .',
  'onto --version',
];

export const RESOLUTION_ORDER = 'onto_bin → ONTO_BIN → onto on PATH → python -m ontopunk';

// Setup panel: CLI status, install commands, repo and CLI path fields.
export function SetupPanel({
  ping,
  onSave,
  onInit,
  repos = null,
  reposLoading = false,
  reposError = null,
  currentRepo = null,
  onOpenRepo,
  onReloadRepos,
}: {
  ping: PingResult | null;
  onSave: (update: SettingsUpdate) => Promise<PingResult>;
  onInit?: () => Promise<CallOutcome>;
  repos?: ReposPayload | null;
  reposLoading?: boolean;
  reposError?: string | null;
  currentRepo?: string | null;
  onOpenRepo?: (path: string) => Promise<PingResult>;
  onReloadRepos?: () => void;
}) {
  const [repo, setRepo] = useState(ping?.repo ?? '');
  const [ontoBin, setOntoBin] = useState(ping?.onto_bin ?? '');
  const [errors, setErrors] = useState<string[]>([]);
  const [pending, setPending] = useState(false);
  const [savedOk, setSavedOk] = useState(false);
  const [initPending, setInitPending] = useState(false);
  const [initOutcome, setInitOutcome] = useState<CallOutcome | null>(null);
  const [openError, setOpenError] = useState<string | null>(null);
  const [openingPath, setOpeningPath] = useState<string | null>(null);
  const summaryRef = useRef<HTMLUListElement>(null);

  useEffect(() => {
    if (errors.length > 0) summaryRef.current?.focus();
  }, [errors]);

  const submit = async () => {
    const values = { repo, ontoBin };
    const problems = validateSetupForm(values);
    if (problems.length > 0) {
      setErrors(problems);
      return;
    }
    setErrors([]);
    setPending(true);
    const result = await onSave({
      repo: values.repo.trim(),
      onto_bin: values.ontoBin.trim() === '' ? '' : values.ontoBin.trim(),
    });
    setPending(false);
    setSavedOk(result.ok);
  };

  const runInit = async () => {
    if (!onInit) return;
    setInitPending(true);
    setInitOutcome(null);
    const result = await onInit();
    setInitPending(false);
    setInitOutcome(result);
  };

  const openRepo = async (path: string) => {
    if (!onOpenRepo) return;
    setOpeningPath(path);
    setOpenError(null);
    const result = await onOpenRepo(path);
    setOpeningPath(null);
    if (!result.ok) {
      setOpenError(result.stderr || 'Could not open repository');
    }
  };

  const repoEntries = repos === null ? [] : sortRepoEntries(repos.repos);
  const current = currentRepo ?? ping?.repo ?? null;

  return (
    <div className="setup-panel">
      <div className="view-header">
        <div>
          <p className="eyebrow">Setup</p>
          <h1 className="view-title" tabIndex={-1}>
            Connect ontopunk
          </h1>
          <p className="view-header__subtitle">
            The app runs an installed onto CLI with --json. It does not bundle Python, install
            packages or download anything.
          </p>
        </div>
      </div>

      <section className="panel" aria-label="CLI status">
        <div className="panel__head">
          <div>
            <p className="eyebrow">CLI status</p>
            <h2>Installed CLI</h2>
          </div>
        </div>
        {ping === null ? (
          <p className="loading" role="status" aria-busy="true">
            Probing onto CLI...
          </p>
        ) : ping.ok ? (
          <InlineNotice tone="success" title="Connected">
            <p>
              <code>{ping.version}</code> via <code>{ping.resolved ?? 'onto'}</code> (source:{' '}
              {ping.source ?? 'unknown'}).
            </p>
            {ping.repo !== null && (
              <p>
                Last repository: <code>{ping.repo}</code>
              </p>
            )}
          </InlineNotice>
        ) : (
          <InlineNotice tone="error" title="No onto CLI answered --version">
            <p>Resolution order: {RESOLUTION_ORDER}</p>
            <pre className="terminal terminal--nowrap terminal--scroll">{ping.stderr}</pre>
          </InlineNotice>
        )}
      </section>

      <section className="panel stack" aria-label="Installed repositories">
        <div className="panel__head">
          <div>
            <p className="eyebrow">Repositories</p>
            <h2>Installed repositories</h2>
          </div>
          <button
            type="button"
            className="btn btn--small"
            disabled={!onReloadRepos || reposLoading}
            onClick={() => onReloadRepos?.()}
          >
            Refresh list
          </button>
        </div>
        <p className="field__hint">
          Repositories initialized with <code>onto init</code>; choose one to open it.
        </p>
        {reposLoading && repos === null && (
          <p className="loading" role="status" aria-busy="true">
            Loading repositories...
          </p>
        )}
        {reposError !== null && (
          <InlineNotice tone="error" title="Could not list repositories">
            <p>{reposError}</p>
          </InlineNotice>
        )}
        {repos !== null && repos.warning !== null && (
          <InlineNotice tone="warning" title="Repository list warning">
            <p>{repos.warning}</p>
          </InlineNotice>
        )}
        {repoEntries.length > 0 ? (
          <RepoList
            repos={repoEntries}
            current={current}
            busy={openingPath !== null}
            onPick={(path) => {
              void openRepo(path);
            }}
          />
        ) : repos !== null && reposError === null ? (
          <p className="field__hint">
            No repositories registered yet. Run onto init in a repository, or type its
            path below.
          </p>
        ) : null}
        {openError !== null && (
          <InlineNotice tone="error" title="Could not open repository">
            <p>{openError}</p>
          </InlineNotice>
        )}
      </section>

      <section className="panel" aria-label="Install commands">
        <div className="panel__head">
          <div>
            <p className="eyebrow">Install</p>
            <h2>Install the CLI</h2>
          </div>
          <CopyButton
            text={INSTALL_COMMANDS.join('\n')}
            label="Copy commands"
            copiedLabel="Copied"
          />
        </div>
        <p>From the ontopunk checkout, with Python 3.8+:</p>
        <pre className="terminal terminal--nowrap">{INSTALL_COMMANDS.join('\n')}</pre>
        <p className="field__hint">
          Resolution order: {RESOLUTION_ORDER}. Without installing, put the checkout root on
          PYTHONPATH so python -m ontopunk --version answers. The app never runs installers or
          downloads.
        </p>
      </section>

      <section className="panel stack" aria-label="Initialize repository">
        <div className="panel__head">
          <div>
            <p className="eyebrow">Scaffold</p>
            <h2>Initialize repository</h2>
          </div>
          <button
            type="button"
            className="btn btn--small"
            disabled={initPending || !onInit}
            onClick={() => {
              void runInit();
            }}
          >
            {initPending ? 'Initializing...' : 'Initialize repository'}
          </button>
        </div>
        <p className="field__hint">
          Calls <code>onto init --json</code>: creates memory/, memory/README.md, .onto/ and the
          .gitignore entry when missing. Existing files are left unchanged.
        </p>
        {initOutcome !== null && initOutcome.kind === 'ok' && isInitPayload(initOutcome.payload) && (
          <InlineNotice tone="success" title="Repository initialized">
            <p>
              Created: {initOutcome.payload.created.length > 0 ? initOutcome.payload.created.join(', ') : 'none'} · Existing:{' '}
              {initOutcome.payload.existing.length > 0 ? initOutcome.payload.existing.join(', ') : 'none'} · gitignore:{' '}
              {initOutcome.payload.gitignore}.
            </p>
          </InlineNotice>
        )}
        {initOutcome !== null && initOutcome.kind !== 'ok' && (
          <InlineNotice tone="error" title="Initialize failed">
            <p>
              {initOutcome.kind === 'violation'
                ? initOutcome.message
                : `${initOutcome.title}: ${initOutcome.message}`}
            </p>
          </InlineNotice>
        )}
      </section>

      <form
        className="panel stack"
        aria-label="Repository and CLI settings"
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          void submit();
        }}
      >
        <div className="panel__head">
          <div>
            <p className="eyebrow">Local settings</p>
            <h2>Repository and CLI path</h2>
          </div>
        </div>
        <div className="field">
          <label className="field__label" htmlFor="setup-repo">
            Repository path
          </label>
          <input
            id="setup-repo"
            className="input"
            type="text"
            value={repo}
            onChange={(event) => setRepo(event.target.value)}
            placeholder="path to a repository with memory/"
            aria-describedby="setup-repo-hint"
            aria-invalid={errors.length > 0 ? true : undefined}
          />
          {errors.length > 0 && (
            <span className="field__error" id="setup-repo-error">
              {errors[0]}
            </span>
          )}
          <span className="field__hint" id="setup-repo-hint">
            The directory that contains memory/; CLI commands run with this as working directory.
          </span>
        </div>
        <div className="field">
          <label className="field__label" htmlFor="setup-onto-bin">
            CLI path (onto_bin, optional)
          </label>
          <input
            id="setup-onto-bin"
            className="input"
            type="text"
            value={ontoBin}
            onChange={(event) => setOntoBin(event.target.value)}
            placeholder="leave empty to auto-detect"
            aria-describedby="setup-onto-bin-hint"
          />
          <span className="field__hint" id="setup-onto-bin-hint">
            Path to the onto executable (or a .py script run with Python). Empty uses ONTO_BIN, then
            onto on PATH, then python -m ontopunk.
          </span>
        </div>

        {errors.length > 0 && (
          <ul className="form-errors" role="alert" tabIndex={-1} ref={summaryRef}>
            {errors.map((error) => (
              <li key={error}>{error}</li>
            ))}
          </ul>
        )}

        <div className="row">
          <button type="submit" className="btn btn--primary" disabled={pending}>
            {pending ? 'Testing CLI...' : 'Save & test CLI'}
          </button>
          <a className="btn" href={routeHref({ name: 'inbox' })}>
            Open inbox
          </a>
        </div>
        {savedOk && (
          <InlineNotice tone="success" title="Saved">
            Settings saved. The CLI answered; open the dashboard to load memory.
          </InlineNotice>
        )}
        <p className="footer-note">
          The app saves only the last repository path and the CLI path in the operating
          system app config directory; the installed-repositories list lives in{' '}
          <code>repos.json</code> in the same directory and is written by the CLI (
          <code>onto init</code>, <code>onto repos add</code>) — never in the repository.
        </p>
      </form>
    </div>
  );
}

export function SetupScreen() {
  const client = useClient();
  return (
    <SetupPanel
      ping={client.ping}
      onSave={client.saveSettings}
      onInit={async () => {
        const result = await client.call('init', {});
        client.reloadRepos();
        return result;
      }}
      repos={client.repos}
      reposLoading={client.reposLoading}
      reposError={client.reposError}
      currentRepo={client.repo === '' ? null : client.repo}
      onOpenRepo={client.openRepo}
      onReloadRepos={client.reloadRepos}
    />
  );
}
