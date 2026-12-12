import { QueryClient } from "@tanstack/react-query";

const NO_RETRY_STATUSES = new Set([400, 401, 403, 404, 409, 422]);
const MS_PER_SECOND = 1000;
const DEFAULT_STALE_TIME_SECONDS = 30;
const DEFAULT_GC_TIME_SECONDS = 300;
const DEFAULT_RETRY_COUNT = 1;
const DEFAULT_REFETCH_ON_WINDOW_FOCUS = false;

export function parseNonNegativeIntEnv(rawValue, fallback) {
  if (rawValue === undefined || rawValue === null || rawValue === "") {
    return fallback;
  }
  const parsed = Number.parseInt(String(rawValue).trim(), 10);
  if (Number.isNaN(parsed) || parsed < 0) {
    return fallback;
  }
  return parsed;
}

export function parseBooleanEnv(rawValue, fallback) {
  if (rawValue === undefined || rawValue === null || rawValue === "") {
    return fallback;
  }
  const normalized = String(rawValue).trim().toLowerCase();
  if (normalized === "true") return true;
  if (normalized === "false") return false;
  return fallback;
}

const env = import.meta.env || {};

const staleTimeSeconds = parseNonNegativeIntEnv(
  env.VITE_REACT_QUERY_STALE_TIME_SECONDS,
  DEFAULT_STALE_TIME_SECONDS
);
const gcTimeSeconds = parseNonNegativeIntEnv(
  env.VITE_REACT_QUERY_GC_TIME_SECONDS,
  DEFAULT_GC_TIME_SECONDS
);

export const REACT_QUERY_CONFIG = Object.freeze({
  staleTimeSeconds,
  gcTimeSeconds,
  staleTimeMs: staleTimeSeconds * MS_PER_SECOND,
  gcTimeMs: gcTimeSeconds * MS_PER_SECOND,
  retryCount: parseNonNegativeIntEnv(
    env.VITE_REACT_QUERY_RETRY_COUNT,
    DEFAULT_RETRY_COUNT
  ),
  refetchOnWindowFocus: parseBooleanEnv(
    env.VITE_REACT_QUERY_REFETCH_ON_WINDOW_FOCUS,
    DEFAULT_REFETCH_ON_WINDOW_FOCUS
  ),
});

export function shouldRetryQuery(failureCount, error) {
  const status = error?.status ?? error?.response?.status;
  if (status && NO_RETRY_STATUSES.has(status)) {
    return false;
  }
  return failureCount < REACT_QUERY_CONFIG.retryCount;
}

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: REACT_QUERY_CONFIG.staleTimeMs,
      gcTime: REACT_QUERY_CONFIG.gcTimeMs,
      retry: shouldRetryQuery,
      refetchOnWindowFocus: REACT_QUERY_CONFIG.refetchOnWindowFocus,
    },
    mutations: {
      retry: false,
    },
  },
});
