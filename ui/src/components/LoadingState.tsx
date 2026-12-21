// Accessible loading state: aria-busy plus explicit text.
export function LoadingState({ label = 'Running onto...' }: { label?: string }) {
  return (
    <p className="loading" role="status" aria-busy="true">
      {label}
    </p>
  );
}
