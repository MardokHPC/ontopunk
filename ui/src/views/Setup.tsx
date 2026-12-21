import { useEffect, useRef, useState } from 'react';
import { useClient } from '../client';
import { CopyButton } from '../components/CopyButton';
import { InlineNotice } from '../components/ErrorPanel';
import type { PingResult, SettingsUpdate } from '../lib/bridge';
import { validateSetupForm } from '../lib/forms';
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
}: {
  ping: PingResult | null;
  onSave: (update: SettingsUpdate) => Promise<PingResult>;
}) {
  const [repo, setRepo] = useState(ping?.repo ?? '');
  const [ontoBin, setOntoBin] = useState(ping?.onto_bin ?? '');
  const [errors, setErrors] = useState<string[]>([]);
  const [pending, setPending] = useState(false);
  const [savedOk, setSavedOk] = useState(false);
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
          <a className="btn" href={routeHref({ name: 'dashboard' })}>
            Open dashboard
          </a>
        </div>
        {savedOk && (
          <InlineNotice tone="success" title="Saved">
            Settings saved. The CLI answered; open the dashboard to load memory.
          </InlineNotice>
        )}
        <p className="footer-note">
          Only the last repository path and the CLI path are saved, in the operating system app
          config directory — never in the repository.
        </p>
      </form>
    </div>
  );
}

export function SetupScreen() {
  const client = useClient();
  return <SetupPanel ping={client.ping} onSave={client.saveSettings} />;
}
