import { useCallback, useEffect } from "react";
import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import {
  dismissInboxTask,
  getInboxItems,
  getInboxSummary,
  startInboxTask,
} from "@/services/inboxService";

/**
 * Fetches Inbox summary counts and paginated items from /api/inbox/*.
 * Automatically refetches on window focus and invalidates on vora:inbox-refresh.
 */
export function useInbox({
  tab = "all",
  status = "all",
  priority = "all",
  direction = "all",
  q = "",
  page = 1,
  limit = 6,
  enabled = true,
} = {}) {
  const queryClient = useQueryClient();
  const itemParams = { tab, status, priority, direction, q, page, limit };

  const summaryQuery = useQuery({
    queryKey: queryKeys.inbox.summary(),
    enabled,
    refetchOnWindowFocus: true,
    queryFn: async () => {
      const res = await getInboxSummary();
      return res?.success && res.data ? res.data : null;
    },
  });

  const itemsQuery = useQuery({
    queryKey: queryKeys.inbox.items(itemParams),
    enabled,
    refetchOnWindowFocus: true,
    placeholderData: keepPreviousData,
    queryFn: async () => {
      const res = await getInboxItems(itemParams);
      return {
        items: res?.success && Array.isArray(res.data) ? res.data : null,
        meta: res?.meta || null,
      };
    },
  });

  useEffect(() => {
    if (!enabled) return undefined;
    const handleRefresh = () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.inbox.all });
    };
    window.addEventListener("vora:inbox-refresh", handleRefresh);
    return () => {
      window.removeEventListener("vora:inbox-refresh", handleRefresh);
    };
  }, [enabled, queryClient]);

  const refresh = useCallback(async () => {
    if (!enabled) return;
    await Promise.all([summaryQuery.refetch(), itemsQuery.refetch()]);
  }, [enabled, summaryQuery, itemsQuery]);

  const acknowledgeMutation = useMutation({
    mutationFn: (taskId) => startInboxTask(taskId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: queryKeys.inbox.all });
    },
  });

  const dismissMutation = useMutation({
    mutationFn: (taskId) => dismissInboxTask(taskId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: queryKeys.inbox.all });
    },
  });

  const rawError = summaryQuery.error || itemsQuery.error;
  const loading =
    enabled &&
    (summaryQuery.isPending ||
      itemsQuery.isPending ||
      summaryQuery.isFetching ||
      itemsQuery.isFetching);

  return {
    summary: summaryQuery.data ?? null,
    items: itemsQuery.data?.items ?? null,
    meta: itemsQuery.data?.meta ?? null,
    loading,
    error: rawError ? rawError.message || "Failed to load inbox." : null,
    refresh,
    acknowledgeTask: acknowledgeMutation.mutateAsync,
    dismissTask: dismissMutation.mutateAsync,
  };
}
