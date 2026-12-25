// The loading message and the error message.

export function Loading({ text }) {
  return (
    <div className="status" role="status">
      <span className="spinner" aria-hidden="true" />
      {text}
    </div>
  );
}

export function ErrorMessage({ error, onRetry }) {
  return (
    <div className="status status-error" role="alert">
      <div>
        <strong>The data could not be loaded.</strong>
        <p>{error.message}</p>
      </div>
      {onRetry && (
        <button type="button" className="button" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}
