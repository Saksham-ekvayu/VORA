import { useCallback, useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/context/authContext/useAuth";
import { queryKeys } from "@/lib/queryKeys";
import { getAssignmentFrameworks } from "@/services/frameworkAssignmentService";

const EMPTY_FRAMEWORKS = [];

/**
 * useAssignedFrameworks
 *
 * Fetches assigned frameworks for the authenticated user via TanStack Query.
 */
export function useAssignedFrameworks() {
  const { user, isAuthenticated } = useAuth();
  const isEnabled = Boolean(isAuthenticated && user);

  const {
    data: assignedFrameworks = EMPTY_FRAMEWORKS,
    isPending,
    isFetching,
    refetch,
  } = useQuery({
    queryKey: queryKeys.assignedFrameworks.list({
      page: 1,
      limit: 1000,
      userId: user?.id,
      role: user?.role,
    }),
    enabled: isEnabled,
    queryFn: async () => {
      try {
        const response = await getAssignmentFrameworks({
          page: 1,
          limit: 1000,
        });
        return response?.success ? response.data || [] : [];
      } catch (err) {
        console.error("Error fetching assigned frameworks:", err);
        return [];
      }
    },
  });

  const loading = isEnabled && (isPending || isFetching);

  const fetchAssignedFrameworks = useCallback(async () => {
    if (!isEnabled) return [];
    const result = await refetch();
    return result.data || [];
  }, [isEnabled, refetch]);

  const hasAccessToFramework = useCallback(
    (frameworkId) => {
      if (!frameworkId) return false;
      return assignedFrameworks.some(
        (fw) =>
          fw.frameworkId === frameworkId ||
          fw.frameworkId?._id === frameworkId ||
          fw.frameworkId?.id === frameworkId
      );
    },
    [assignedFrameworks]
  );

  const getAssignedFramework = useCallback(
    (frameworkId) => {
      if (!frameworkId) return null;
      return (
        assignedFrameworks.find(
          (fw) =>
            fw.frameworkId === frameworkId ||
            fw.frameworkId?._id === frameworkId ||
            fw.frameworkId?.id === frameworkId
        ) || null
      );
    },
    [assignedFrameworks]
  );

  return useMemo(
    () => ({
      assignedFrameworks,
      loading,
      fetchAssignedFrameworks,
      refreshAssignedFrameworks: fetchAssignedFrameworks,
      hasAccessToFramework,
      getAssignedFramework,
    }),
    [
      assignedFrameworks,
      loading,
      fetchAssignedFrameworks,
      hasAccessToFramework,
      getAssignedFramework,
    ]
  );
}
