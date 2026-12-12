/**
 * Common API Service
 * Handles base URL, headers, auth token & error handling
 */

import { authStorage } from "./storageService.js";
import { PUBLIC_AUTH_ENDPOINTS } from "../routes/constants/route.constant.js";
import { invalidateQueriesForMutation } from "../lib/queryInvalidation.js";
export { buildQueryString } from "../utils/queryUtils.js";

const API_BASE_URL = `${import.meta.env?.VITE_API_BASE_URL || ""}/api`;
const PUBLIC_AUTH_ENDPOINT_SET = new Set(PUBLIC_AUTH_ENDPOINTS);

export function normalizeEndpointPath(endpoint) {
  if (typeof endpoint !== "string" || !endpoint.trim()) {
    return "";
  }
  let path = endpoint.trim();
  if (path.startsWith("http://") || path.startsWith("https://")) {
    try {
      path = new URL(path).pathname;
    } catch {
      return "";
    }
  }
  const queryIndex = path.indexOf("?");
  if (queryIndex !== -1) {
    path = path.slice(0, queryIndex);
  }
  const hashIndex = path.indexOf("#");
  if (hashIndex !== -1) {
    path = path.slice(0, hashIndex);
  }
  if (path.startsWith("/api/")) {
    path = path.slice(4);
  }
  if (path.length > 1 && path.endsWith("/")) {
    path = path.slice(0, -1);
  }
  return path;
}

export function isPublicAuthEndpoint(endpoint) {
  return PUBLIC_AUTH_ENDPOINT_SET.has(normalizeEndpointPath(endpoint));
}

// Global flag to prevent multiple 401 events
let unauthorizedEventDispatched = false;
let unauthorizedEventTimer = null;

/**
 * Get auth token from storage (matches AuthContext)
 */
function getAuthToken() {
  return authStorage.get("token");
}

function getTenantId() {
  return authStorage.get("tenantId") || null;
}

/**
 * Dispatch unauthorized event only once
 */
function dispatchUnauthorizedEvent(message) {
  // If already dispatched, ignore
  if (unauthorizedEventDispatched) {
    return;
  }

  // Mark as dispatched
  unauthorizedEventDispatched = true;

  // Dispatch event
  globalThis.dispatchEvent(
    new CustomEvent("unauthorized-response", {
      detail: {
        status: 401,
        message: message || "Your session has expired. Please log in again.",
      },
    })
  );

  // Reset flag after 5 seconds to allow future 401s (in case user logs in again)
  if (unauthorizedEventTimer) {
    clearTimeout(unauthorizedEventTimer);
  }

  unauthorizedEventTimer = setTimeout(() => {
    unauthorizedEventDispatched = false;
  }, 5000);
}

/**
 * Reset unauthorized event flag (call this on successful login)
 */
export function resetUnauthorizedFlag() {
  unauthorizedEventDispatched = false;
  if (unauthorizedEventTimer) {
    clearTimeout(unauthorizedEventTimer);
    unauthorizedEventTimer = null;
  }
}

/**
 * Generic API request helper
 * Supports:
 * 1. GET without options
 * 2. POST/PUT/DELETE with options + auth
 */

async function handleBlobResponse(response) {
  if (!response.ok) {
    const res = await response.json();
    const error = new Error(res.message || "Download failed");
    error.status = res.status;
    throw error;
  }
  return response.blob();
}

async function parseResponse(response) {
  const contentType = response.headers.get("content-type");
  if (contentType?.includes("application/json")) {
    return response.json();
  }
  return null;
}

function buildRequestOptions(optionsOrAuth, maybeAuth) {
  let options = { method: "GET" };
  let requireAuth = false;

  if (typeof optionsOrAuth === "boolean") {
    requireAuth = optionsOrAuth;
  } else if (typeof optionsOrAuth === "object" && optionsOrAuth !== null) {
    options = { method: "GET", ...optionsOrAuth };
    requireAuth = maybeAuth || false;
  }

  const token = getAuthToken();
  const tenantId = getTenantId();
  const headers = {
    ...(requireAuth && token && { Authorization: `Bearer ${token}` }),
    ...(tenantId && { "X-TENANT-ID": tenantId }),
    ...options.headers,
  };

  if (!(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }

  if (Object.keys(headers).length) options.headers = headers;
  return options;
}

function buildApiError(response, data, endpoint) {
  if (response.status === 401 && !isPublicAuthEndpoint(endpoint)) {
    dispatchUnauthorizedEvent(
      data?.message || "Token has been invalidated. Please login again."
    );
  }

  const error = new Error(data?.message || "Something went wrong");
  error.status = response.status;
  error.data = data;

  const retryAfterRaw = response.headers?.get?.("Retry-After");
  if (retryAfterRaw) {
    const parsedRetry = Number.parseInt(retryAfterRaw, 10);
    if (!Number.isNaN(parsedRetry) && parsedRetry > 0) {
      error.retryAfter = parsedRetry;
    }
  }
  return error;
}

export async function apiRequest(endpoint, optionsOrAuth, maybeAuth) {
  const url = `${API_BASE_URL}${endpoint}`;
  const options = buildRequestOptions(optionsOrAuth, maybeAuth);

  try {
    const response = await fetch(url, options);

    if (options.responseType === "blob") {
      return handleBlobResponse(response);
    }

    const data = await parseResponse(response);

    if (!response.ok) {
      throw buildApiError(response, data, endpoint);
    }

    invalidateQueriesForMutation(
      options.method,
      normalizeEndpointPath(endpoint)
    );

    return data;
  } catch (error) {
    if (error?.status) throw error;
    const wrappedError = new Error(error?.message || "Network error");
    wrappedError.status = 500;
    wrappedError.data = null;
    throw wrappedError;
  }
}
