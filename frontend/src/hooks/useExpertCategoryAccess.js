import { useCallback, useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/context/authContext/useAuth";
import { queryKeys } from "@/lib/queryKeys";
import { isGlobalExpert, STATUS_APPROVED } from "@/utils/commonUtils";
import { getFrameworkCategoryAccess } from "@/services/frameworkCategoryService";

const EMPTY_ACCESS_RESULT = {
  accessRecords: [],
  accessibleCategories: [],
};

async function fetchAllCategoryAccessPages() {
  const firstResponse = await getFrameworkCategoryAccess({
    page: 1,
    limit: 100,
  });

  if (!firstResponse?.success) {
    return EMPTY_ACCESS_RESULT;
  }

  let allAccess = [...(firstResponse.data || [])];
  let allApproved = (firstResponse.data || [])
    .filter((access) => access.status === STATUS_APPROVED)
    .map((access) => access.frameworkCategory);

  const totalPages = firstResponse.pagination?.totalPages || 1;
  if (totalPages > 1) {
    const pageRequests = [];
    for (let i = 2; i <= totalPages; i++) {
      pageRequests.push(getFrameworkCategoryAccess({ page: i, limit: 100 }));
    }
    const responses = await Promise.all(pageRequests);
    responses.forEach((response) => {
      if (response?.success) {
        allAccess = [...allAccess, ...(response.data || [])];
        const approved = (response.data || [])
          .filter((access) => access.status === STATUS_APPROVED)
          .map((access) => access.frameworkCategory);
        allApproved = [...allApproved, ...approved];
      }
    });
  }

  return {
    accessRecords: allAccess,
    accessibleCategories: allApproved,
  };
}

/**
 * useExpertCategoryAccess
 *
 * Fetches accessible categories for Global Expert via TanStack Query.
 */
export function useExpertCategoryAccess() {
  const { user, isAuthenticated } = useAuth();
  const isEnabled = Boolean(isAuthenticated && isGlobalExpert(user?.role));

  const {
    data = EMPTY_ACCESS_RESULT,
    isPending,
    isFetching,
    refetch,
  } = useQuery({
    queryKey: queryKeys.frameworkCategories.access({
      userId: user?.id,
      role: user?.role,
    }),
    enabled: isEnabled,
    queryFn: async () => {
      try {
        return await fetchAllCategoryAccessPages();
      } catch (err) {
        console.error("Error fetching accessible categories:", err);
        return EMPTY_ACCESS_RESULT;
      }
    },
  });

  const { accessRecords, accessibleCategories } = data;
  const loading = isEnabled && (isPending || isFetching);

  const fetchAccessibleCategories = useCallback(async () => {
    if (!isEnabled) return EMPTY_ACCESS_RESULT;
    const result = await refetch();
    return result.data || EMPTY_ACCESS_RESULT;
  }, [isEnabled, refetch]);

  const hasAccessToCategory = useCallback(
    (categoryId, categoryCode) => {
      if (!categoryId && !categoryCode) return false;
      return accessibleCategories.some(
        (cat) =>
          (categoryId && (cat.id === categoryId || cat._id === categoryId)) ||
          (categoryCode && cat.code === categoryCode)
      );
    },
    [accessibleCategories]
  );

  const getCategoryAccess = useCallback(
    (categoryId, categoryCode) => {
      if (!categoryId && !categoryCode) return { status: "none", record: null };
      const record = accessRecords.find((access) => {
        const cat = access.frameworkCategory;
        if (!cat) return false;
        return (
          (categoryId && (cat.id === categoryId || cat._id === categoryId)) ||
          (categoryCode && cat.code === categoryCode)
        );
      });
      return {
        status: record ? record.status : "none",
        record: record || null,
      };
    },
    [accessRecords]
  );

  const getAccessibleCategory = useCallback(
    (categoryId, categoryCode) => {
      if (!categoryId && !categoryCode) return null;
      return (
        accessibleCategories.find(
          (cat) =>
            (categoryId && (cat.id === categoryId || cat._id === categoryId)) ||
            (categoryCode && cat.code === categoryCode)
        ) || null
      );
    },
    [accessibleCategories]
  );

  return useMemo(
    () => ({
      accessibleCategories,
      accessRecords,
      loading,
      fetchAccessibleCategories,
      refreshAccess: fetchAccessibleCategories,
      hasAccessToCategory,
      getCategoryAccess,
      getAccessibleCategory,
    }),
    [
      accessibleCategories,
      accessRecords,
      loading,
      fetchAccessibleCategories,
      hasAccessToCategory,
      getCategoryAccess,
      getAccessibleCategory,
    ]
  );
}
