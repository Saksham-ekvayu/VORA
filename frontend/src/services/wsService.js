import { authStorage } from "./storageService";

/**
 * Common WebSocket Service
 * Handles base URL conversion and standard WS connection
 */

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;
const WS_BASE_URL = API_BASE_URL.replace(/^http/, "ws") + "/api";

export function createWebSocketClient(
  endpoint,
  { authenticateWithMessage = false } = {}
) {
  const token = authStorage.get("token");
  const tenantId = authStorage.get("tenantId");
  let urlStr = `${WS_BASE_URL}${endpoint}`;

  const params = new URLSearchParams();
  if (!authenticateWithMessage) {
    if (token) params.append("token", token);
    if (tenantId) params.append("tenantId", tenantId);
  }

  const qs = params.toString();
  if (qs) {
    urlStr += urlStr.includes("?") ? `&${qs}` : `?${qs}`;
  }
  const url = urlStr;

  return {
    connect: (onMessage, onError, onClose) => {
      const ws = new WebSocket(url);

      if (authenticateWithMessage) {
        ws.onopen = () => {
          ws.send(JSON.stringify({ type: "authenticate", token, tenantId }));
        };
      }

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (onMessage) onMessage(data);
        } catch (err) {
          console.error("WebSocket message parsing error:", err);
          if (onError) onError(err);
        }
      };

      if (onError) ws.onerror = onError;
      if (onClose) ws.onclose = onClose;

      return ws;
    },
  };
}
