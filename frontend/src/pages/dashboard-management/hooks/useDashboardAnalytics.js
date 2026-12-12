import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";

export function useDashboardAnalytics(
  scope,
  fetcher,
  params = {},
  options = {}
) {
  const { enabled = true, fallbackMessage = "Failed to load dashboard data" } =
    options;

  const {
    data: dashboardData = null,
    isPending,
    error: queryError,
    refetch,
  } = useQuery({
    queryKey: queryKeys.dashboards.summary(scope, params),
    enabled,
    placeholderData: keepPreviousData,
    queryFn: async () => {
      const response = await fetcher(params);
      if (response?.success === false) {
        throw new Error(response.message || fallbackMessage);
      }
      if (response?.data !== undefined) {
        return response.data;
      }
      if (response?.message) {
        throw new Error(response.message);
      }
      return response ?? null;
    },
  });

  return {
    dashboardData,
    loading: enabled && isPending,
    error: queryError ? queryError.message || fallbackMessage : null,
    refetch,
  };
}
