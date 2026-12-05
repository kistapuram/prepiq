// Fetch wrapper: CSRF header, JSON parsing and a consistent error shape.

const csrfToken = () => document.querySelector('meta[name="csrf-token"]')?.content || "";

export class ApiError extends Error {
  constructor(message, status, fields = {}, data = {}) {
    super(message);
    this.status = status;
    this.fields = fields;
    this.data = data;
  }
}

/**
 * @param {string} url
 * @param {{method?: string, body?: object, form?: FormData}} [options]
 * @returns {Promise<object>} the parsed JSON payload of a successful response
 */
export async function api(url, { method = "GET", body, form } = {}) {
  const headers = { Accept: "application/json", "X-CSRFToken": csrfToken() };
  const init = { method, headers, credentials: "same-origin" };
  if (form) {
    init.body = form;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(url, init);
  } catch {
    throw new ApiError("Network error. Check your connection and try again.", 0);
  }

  let data = {};
  try {
    data = await response.json();
  } catch {
    /* non-JSON response (e.g. proxy error page) */
  }

  if (!response.ok || data.ok === false) {
    if (response.status === 401) {
      window.location.assign(`/login?next=${encodeURIComponent(window.location.pathname)}`);
    }
    const fallback = response.status === 413 ? "That file is too large." : "Something went wrong. Please try again.";
    throw new ApiError(data.error || fallback, response.status, data.fields || {}, data);
  }
  return data;
}
