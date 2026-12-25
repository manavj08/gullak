// Normalizes anything an API/axios failure can throw into a single display string.
//
// Why this exists: DRF returns errors in several shapes — {"detail": "..."},
// {"amount": ["..."]}, {"exact_shares": {"3": "..."}} — and several pages used to
// pass those straight into a <Banner>. Handing React a plain object throws
// "Objects are not valid as a React child" and blanks the whole screen, which is
// the worst possible failure during a live demo. Everything funnels through here.

function firstString(value, depth = 0) {
  if (value == null || depth > 4) return null;
  if (typeof value === 'string') return value.trim() || null;
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  if (Array.isArray(value)) {
    for (const item of value) {
      const found = firstString(item, depth + 1);
      if (found) return found;
    }
    return null;
  }
  if (typeof value === 'object') {
    // Prefer an explicit detail/message key, then fall back to the first usable value.
    for (const key of ['detail', 'message', 'error', 'non_field_errors']) {
      if (key in value) {
        const found = firstString(value[key], depth + 1);
        if (found) return found;
      }
    }
    for (const item of Object.values(value)) {
      const found = firstString(item, depth + 1);
      if (found) return found;
    }
  }
  return null;
}

export function getApiError(err, fallback = 'Something went wrong. Please try again.') {
  if (!err) return fallback;

  const response = err.response;
  if (response) {
    const fromBody = firstString(response.data);
    if (fromBody) return fromBody;
    if (response.status === 401) return 'Your session expired. Please sign in again.';
    if (response.status === 403) return "You don't have permission to do that.";
    if (response.status === 404) return "We couldn't find that — it may have been removed.";
    if (response.status >= 500) return 'The server had a problem. Please try again in a moment.';
    return fallback;
  }

  // No response at all: server down, CORS, or the laptop dropped off the network.
  if (err.code === 'ECONNABORTED') return 'That request timed out. Please try again.';
  if (err.message === 'Network Error') {
    return "Can't reach the server. Check that the backend is running and try again.";
  }
  return firstString(err.message) || fallback;
}

export default getApiError;
