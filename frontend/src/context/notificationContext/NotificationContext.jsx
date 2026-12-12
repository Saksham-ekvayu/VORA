import { createContext, useState, useCallback, useMemo } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/context/authContext/useAuth";
import { useWebSocket } from "@/hooks/useWebSocket";
import { queryKeys } from "@/lib/queryKeys";
import {
  getNotificationSummaryCounts,
  getNotificationWebSocket,
  markAllNotificationsRead,
  markNotificationRead,
  deleteNotification,
} from "@/services/notificationService";

const DEFAULT_COUNTS = { total: 0, unread: 0, read: 0 };
const NotificationContext = createContext(null);

export function NotificationProvider({ children }) {
  const { isAuthenticated } = useAuth();
  const queryClient = useQueryClient();
  const [lastEvent, setLastEvent] = useState(null);
  const [syncVersion, setSyncVersion] = useState(0);

  const countsQuery = useQuery({
    queryKey: queryKeys.notifications.counts(),
    enabled: Boolean(isAuthenticated),
    refetchOnWindowFocus: true,
    queryFn: async () => {
      const res = await getNotificationSummaryCounts();
      if (res?.data) {
        return {
          total: res.data.total ?? 0,
          unread: res.data.unread ?? 0,
          read: res.data.read ?? 0,
        };
      }
      return DEFAULT_COUNTS;
    },
  });

  const counts = isAuthenticated
    ? (countsQuery.data ?? DEFAULT_COUNTS)
    : DEFAULT_COUNTS;
  const loadingCounts =
    Boolean(isAuthenticated) &&
    (countsQuery.isPending || countsQuery.isFetching);

  const refreshCounts = useCallback(async () => {
    if (!isAuthenticated) return;
    await countsQuery.refetch();
  }, [isAuthenticated, countsQuery]);

  const getWebSocketClient = useCallback(() => getNotificationWebSocket(), []);
  useWebSocket(getWebSocketClient, {
    onMessage: (event) => {
      if (
        event?.type !== "notification.created" &&
        event?.type !== "notification.sync"
      ) {
        return;
      }
      setLastEvent(event);
      setSyncVersion((v) => v + 1);
      void queryClient.invalidateQueries({
        queryKey: queryKeys.notifications.all,
      });
      void queryClient.invalidateQueries({ queryKey: queryKeys.inbox.all });
      void queryClient.invalidateQueries({
        queryKey: queryKeys.frameworkTracking.all,
      });
      globalThis.dispatchEvent(new CustomEvent("vora:inbox-refresh"));
    },
  });

  const markReadMutation = useMutation({
    mutationFn: (notificationId) => markNotificationRead(notificationId),
    onSuccess: () => {
      queryClient.setQueryData(queryKeys.notifications.counts(), (prev) => {
        const current = prev || DEFAULT_COUNTS;
        return {
          ...current,
          unread: Math.max(0, current.unread - 1),
          read: current.read + 1,
        };
      });
      setSyncVersion((v) => v + 1);
      void queryClient.invalidateQueries({
        queryKey: queryKeys.notifications.list(),
      });
    },
  });

  const markAllReadMutation = useMutation({
    mutationFn: () => markAllNotificationsRead(),
    onSuccess: () => {
      queryClient.setQueryData(queryKeys.notifications.counts(), (prev) => {
        const current = prev || DEFAULT_COUNTS;
        return {
          ...current,
          read: current.total,
          unread: 0,
        };
      });
      setSyncVersion((v) => v + 1);
      void queryClient.invalidateQueries({
        queryKey: queryKeys.notifications.list(),
      });
    },
  });

  const removeMutation = useMutation({
    mutationFn: ({ notificationId }) => deleteNotification(notificationId),
    onSuccess: (_res, { wasUnread }) => {
      queryClient.setQueryData(queryKeys.notifications.counts(), (prev) => {
        const current = prev || DEFAULT_COUNTS;
        return {
          total: Math.max(0, current.total - 1),
          unread: wasUnread ? Math.max(0, current.unread - 1) : current.unread,
          read: wasUnread ? current.read : Math.max(0, current.read - 1),
        };
      });
      setSyncVersion((v) => v + 1);
      void queryClient.invalidateQueries({
        queryKey: queryKeys.notifications.list(),
      });
    },
  });

  const markAsRead = useCallback(
    (notificationId) => markReadMutation.mutateAsync(notificationId),
    [markReadMutation]
  );

  const markAllAsRead = useCallback(
    () => markAllReadMutation.mutateAsync(),
    [markAllReadMutation]
  );

  const removeNotification = useCallback(
    (notificationId, wasUnread = false) =>
      removeMutation.mutateAsync({ notificationId, wasUnread }),
    [removeMutation]
  );

  const value = useMemo(
    () => ({
      counts,
      unreadCount: counts.unread,
      loadingCounts,
      lastEvent,
      syncVersion,
      refreshCounts,
      markAsRead,
      markAllAsRead,
      removeNotification,
    }),
    [
      counts,
      loadingCounts,
      lastEvent,
      syncVersion,
      refreshCounts,
      markAsRead,
      markAllAsRead,
      removeNotification,
    ]
  );

  return (
    <NotificationContext.Provider value={value}>
      {children}
    </NotificationContext.Provider>
  );
}

export { NotificationContext };
