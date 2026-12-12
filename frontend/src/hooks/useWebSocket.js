import { useState, useEffect, useRef } from "react";

/**
 * A custom hook to manage WebSocket connections.
 *
 * @param {Function} wsClientFn - The service function returning a wsClient (e.g., getEvidenceCollectorStatusWS)
 * @param {Object} options - Configuration options
 * @param {boolean} options.enabled - Whether the connection should be active
 * @param {Function} options.onMessage - Callback when a message is received
 * @returns {Object} { data, error, isConnected }
 */
export function useWebSocket(wsClientFn, options = {}) {
  const { enabled = true, onMessage } = options;

  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [isConnected, setIsConnected] = useState(false);

  // Store latest onMessage callback to avoid reconnecting on every render
  const onMessageRef = useRef(onMessage);
  useEffect(() => {
    onMessageRef.current = onMessage;
  }, [onMessage]);

  useEffect(() => {
    if (!enabled || typeof wsClientFn !== "function") return;

    let ws = null;
    let isCancelled = false;

    // Add a tiny delay to avoid React Strict Mode immediately connecting
    // and closing the WebSocket (which causes console warnings).
    const timer = setTimeout(() => {
      if (isCancelled) return;
      const wsClient = wsClientFn();

      ws = wsClient.connect(
        (receivedData) => {
          if (isCancelled) return;
          setData(receivedData);
          setIsConnected(true);
          if (onMessageRef.current) {
            onMessageRef.current(receivedData);
          }
        },
        (err) => {
          if (isCancelled) return;
          console.error("WebSocket Error:", err);
          setError(err);
          setIsConnected(false);
        },
        () => {
          if (isCancelled) return;
          setIsConnected(false);
        }
      );
    }, 50);

    return () => {
      isCancelled = true;
      clearTimeout(timer);
      if (ws) {
        ws.close();
        ws = null;
      }
    };
  }, [wsClientFn, enabled]);

  return { data, error, isConnected };
}
