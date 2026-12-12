import { useState, useCallback, useMemo } from "react";
import { useLocation, useSearchParams } from "react-router-dom";
import {
  keepPreviousData,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";

/**
 * Custom hook for managing table data with URL-based state management
 * backed by TanStack React Query.
 *
 * @param {Function} fetchFunction - API function to fetch data
 * @param {Object} options - Configuration options
 * @param {number} options.defaultLimit - Default items per page (default: 10)
 * @param {string} options.defaultSortBy - Default sort field (default: "createdAt")
 * @param {string} options.defaultSortOrder - Default sort order (default: "desc")
 * @param {string} options.emptyMessage - Default empty message
 * @param {Function} options.onError - Custom error handler
 * @param {Array} options.additionalDeps - Additional dependencies for fetch
 * @param {string} options.prefix - URL query param prefix
 * @param {string} options.queryKey - Optional explicit cache key scope
 * @param {boolean} options.enabled - Whether the query is enabled (default: true)
 *
 * @returns {Object} - Table state and handlers
 */
export function useTableData(fetchFunction, options = {}) {
  const {
    defaultLimit = 10,
    defaultSortBy = "createdAt",
    defaultSortOrder = "desc",
    emptyMessage: defaultEmptyMessage = "No data found",
    onError,
    additionalDeps = [],
    prefix = "",
    queryKey: explicitQueryKey,
    enabled = true,
  } = options;

  const { pathname } = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();
  const queryClient = useQueryClient();
  const [manualLoading, setManualLoading] = useState(false);

  const page = Number.parseInt(searchParams.get(`${prefix}page`), 10) || 1;
  const searchTerm = searchParams.get(`${prefix}search`) || "";
  const sortBy = searchParams.get(`${prefix}sortBy`) || defaultSortBy;
  const sortOrder = searchParams.get(`${prefix}sortOrder`) || defaultSortOrder;
  const limit =
    Number.parseInt(searchParams.get(`${prefix}limit`), 10) || defaultLimit;

  const sortConfig = useMemo(
    () => ({ sortBy, sortOrder }),
    [sortBy, sortOrder]
  );

  const queryParamsObj = useMemo(() => {
    const params = { page, limit, search: searchTerm, sortBy, sortOrder };

    for (const [key, value] of searchParams.entries()) {
      if (prefix && key.startsWith(prefix)) {
        const strippedKey = key.slice(prefix.length);
        if (
          !["page", "search", "sortBy", "sortOrder", "limit"].includes(
            strippedKey
          )
        ) {
          params[strippedKey] = value;
        }
      } else if (
        !prefix &&
        !["page", "search", "sortBy", "sortOrder", "limit"].includes(key)
      ) {
        params[key] = value;
      }
    }
    return params;
  }, [searchParams, prefix, page, limit, searchTerm, sortBy, sortOrder]);

  const queryParamsString = JSON.stringify(queryParamsObj);
  const stableParams = useMemo(
    () => JSON.parse(queryParamsString),
    [queryParamsString]
  );

  const tableScopeKey =
    explicitQueryKey || `${pathname}:${prefix || "default"}`;
  const fullQueryKey = useMemo(
    () =>
      queryKeys.table.list(tableScopeKey, {
        ...stableParams,
        deps: additionalDeps,
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [tableScopeKey, queryParamsString, ...additionalDeps]
  );

  const {
    data: queryResult,
    isPending,
    isFetching,
    error: queryError,
    refetch: queryRefetch,
  } = useQuery({
    queryKey: fullQueryKey,
    enabled,
    placeholderData: keepPreviousData,
    queryFn: async () => {
      try {
        return await fetchFunction(stableParams);
      } catch (err) {
        if (onError) {
          onError(err);
        }
        throw err;
      }
    },
  });

  const data = useMemo(() => queryResult?.data || [], [queryResult]);
  const loading = manualLoading || (enabled && (isPending || isFetching));
  const error = queryError ? queryError.message || "Failed to load data" : null;

  const emptyMessage = useMemo(() => {
    if (error) return error;
    if (queryResult?.message && data.length === 0) return queryResult.message;
    if (stableParams.search && data.length === 0) {
      return `No results found for "${stableParams.search}"`;
    }
    return defaultEmptyMessage;
  }, [
    error,
    queryResult?.message,
    data.length,
    stableParams.search,
    defaultEmptyMessage,
  ]);

  const pagination = useMemo(() => {
    const totalPages = queryResult?.pagination?.totalPages || 1;
    const totalItems = queryResult?.pagination?.totalItems || 0;
    return {
      currentPage: page,
      limit,
      totalPages,
      totalItems,
      hasPrevPage: page > 1,
      hasNextPage: page < totalPages,
    };
  }, [page, limit, queryResult?.pagination]);

  /* ---------------- HANDLERS ---------------- */
  const handlePageChange = useCallback(
    (nextPage) => {
      const p = new URLSearchParams(searchParams);
      p.set(`${prefix}page`, nextPage);
      setSearchParams(p);
    },
    [searchParams, setSearchParams, prefix]
  );

  const handleSearch = useCallback(
    (term) => {
      const p = new URLSearchParams(searchParams);
      term ? p.set(`${prefix}search`, term) : p.delete(`${prefix}search`);
      p.set(`${prefix}page`, "1");
      setSearchParams(p);
    },
    [searchParams, setSearchParams, prefix]
  );

  const handleSort = useCallback(
    (key) => {
      const order =
        sortConfig.sortBy === key && sortConfig.sortOrder === "asc"
          ? "desc"
          : "asc";

      const p = new URLSearchParams(searchParams);
      p.set(`${prefix}sortBy`, key);
      p.set(`${prefix}sortOrder`, order);
      p.set(`${prefix}page`, "1");
      setSearchParams(p);
    },
    [sortConfig, searchParams, setSearchParams, prefix]
  );

  const handleFilterChange = useCallback(
    (filterKey, filterValue) => {
      const p = new URLSearchParams(searchParams);
      filterValue
        ? p.set(`${prefix}${filterKey}`, filterValue)
        : p.delete(`${prefix}${filterKey}`);
      p.set(`${prefix}page`, "1");
      setSearchParams(p);
    },
    [searchParams, setSearchParams, prefix]
  );

  const handleLimitChange = useCallback(
    (newLimit) => {
      const p = new URLSearchParams(searchParams);
      p.set(`${prefix}limit`, newLimit);
      p.set(`${prefix}page`, "1");
      setSearchParams(p);
    },
    [searchParams, setSearchParams, prefix]
  );

  const refetch = useCallback(async () => {
    const result = await queryRefetch();
    return result.data?.data || [];
  }, [queryRefetch]);

  const setData = useCallback(
    (updater) => {
      queryClient.setQueryData(fullQueryKey, (old) => {
        const prevRows = old?.data || [];
        const nextRows =
          typeof updater === "function" ? updater(prevRows) : updater;
        return {
          ...old,
          data: Array.isArray(nextRows) ? nextRows : [],
        };
      });
    },
    [queryClient, fullQueryKey]
  );

  const paginationConfig = useMemo(
    () => ({
      ...pagination,
      onPageChange: handlePageChange,
      onLimitChange: handleLimitChange,
    }),
    [pagination, handlePageChange, handleLimitChange]
  );

  const tableProps = useMemo(
    () => ({
      data,
      loading,
      error,
      emptyMessage,
      pagination: paginationConfig,
      searchTerm,
      sortConfig,
      onSearch: handleSearch,
      onSort: handleSort,
    }),
    [
      data,
      loading,
      error,
      emptyMessage,
      paginationConfig,
      searchTerm,
      sortConfig,
      handleSearch,
      handleSort,
    ]
  );

  return {
    data,
    rawData: queryResult,
    loading,
    error,
    emptyMessage,
    pagination: paginationConfig,
    searchTerm,
    sortConfig,
    onSearch: handleSearch,
    onSort: handleSort,
    tableProps,
    onFilterChange: handleFilterChange,
    refetch,
    setData,
    setLoading: setManualLoading,
  };
}
