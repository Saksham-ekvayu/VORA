import { apiRequest, buildQueryString } from "./apiService";

const TRACKING_BASE = "/framework-tracking";

export function getTrackedFrameworks({
  q = "",
  stage = "all",
  sub = "all",
} = {}) {
  const qs = buildQueryString({
    q,
    stage: stage === "all" ? "" : stage,
    sub: sub === "all" ? "" : sub,
  });
  return apiRequest(`${TRACKING_BASE}${qs}`, true);
}

export function getTrackedFrameworkById(trackingId) {
  return apiRequest(`${TRACKING_BASE}/${encodeURIComponent(trackingId)}`, true);
}
