import { useState, useTransition } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  keepPreviousData,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { toast } from "sonner";
import Icon from "@/components/custom/icon/Icon";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import CustomPagination from "@/components/custom/CustomPagination";
import PageTitle from "@/components/custom/PageTitle";
import ConfirmModal from "@/components/custom/modal/ConfirmModal";
import TableRowActionDropdown from "@/components/custom/TableRowActionDropdown";
import SelectDropdown from "@/components/custom/SelectDropdown";
import SearchInput from "@/components/custom/SearchInput";
import { useNotification } from "@/context/notificationContext/useNotification";
import { queryKeys } from "@/lib/queryKeys";
import { getNotifications } from "@/services/notificationService";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";

const TIME_RANGE_OPTIONS = [
  { value: "all", label: "All Time" },
  { value: "today", label: "Today" },
  { value: "7d", label: "Last 7 Days" },
  { value: "30d", label: "Last 30 Days" },
];

export default function Notifications() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [, startTransition] = useTransition();
  const queryClient = useQueryClient();
  const { counts, markAsRead, markAllAsRead, removeNotification } =
    useNotification();

  const [activeFilter, setActiveFilter] = useState(() =>
    searchParams.get("filter") === "unread" ? "unread" : "all"
  );
  const [searchTerm, setSearchTerm] = useState("");
  const [timeRange, setTimeRange] = useState("all");
  const [currentPage, setCurrentPage] = useState(1);
  const [isMarkingAll, setIsMarkingAll] = useState(false);

  // Delete modal state
  const [deleteModalState, setDeleteModalState] = useState({
    isOpen: false,
    item: null,
  });

  const listParams = {
    page: currentPage,
    limit: 10,
    filter: activeFilter === "all" ? undefined : activeFilter,
    search: searchTerm.trim() || undefined,
    timeRange: timeRange === "all" ? undefined : timeRange,
  };
  const listQueryKey = queryKeys.notifications.list(listParams);

  const {
    data: queryResult,
    isPending,
    isFetching,
  } = useQuery({
    queryKey: listQueryKey,
    placeholderData: keepPreviousData,
    queryFn: async () => {
      try {
        const listRes = await getNotifications(listParams);
        const items = listRes?.data ?? [];
        const rawMeta = listRes?.pagination;
        const meta = {
          currentPage: rawMeta?.currentPage ?? currentPage,
          totalPages: rawMeta?.totalPages ?? Math.ceil(items.length / 10) ?? 1,
          totalItems: rawMeta?.totalItems ?? items.length,
          limit: rawMeta?.limit ?? rawMeta?.itemsPerPage ?? 10,
          itemsPerPage: rawMeta?.itemsPerPage ?? rawMeta?.limit ?? 10,
        };
        return { items, meta };
      } catch (err) {
        toast.error(err.message || "Failed to load notifications.");
        throw err;
      }
    },
  });

  const notifications = queryResult?.items ?? [];
  const paginationMeta = queryResult?.meta ?? null;
  const isLoading = isPending || isFetching;

  const handleFilterChange = (filterId) => {
    startTransition(() => {
      setActiveFilter(filterId);
      setCurrentPage(1);
    });
  };

  const handleSearch = (term) => {
    setSearchTerm(term);
    setCurrentPage(1);
  };

  const handleClearSearch = () => {
    setSearchTerm("");
    setCurrentPage(1);
  };

  const handleTimeRangeChange = (val) => {
    setTimeRange(val);
    setCurrentPage(1);
  };

  const handlePageChange = (newPage) => {
    setCurrentPage(newPage);
  };

  const markCachedNotificationRead = (notificationId) => {
    const now = new Date().toISOString();
    queryClient.setQueryData(listQueryKey, (old) => {
      if (!old) return old;
      return {
        ...old,
        items: (old.items || []).map((n) =>
          n.id === notificationId ? { ...n, readAt: now } : n
        ),
      };
    });
  };

  const handleNotificationClick = async (item) => {
    if (!item.readAt) {
      try {
        await markAsRead(item.id);
        markCachedNotificationRead(item.id);
      } catch (err) {
        toast.error(err.message || "Failed to mark as read.");
      }
    }

    if (item.targetPath?.startsWith("/") && !item.targetPath.startsWith("//")) {
      void navigate(item.targetPath);
    }
  };

  const handleMarkAsReadSingle = async (item, e) => {
    e?.stopPropagation?.();
    if (item.readAt) return;
    try {
      await markAsRead(item.id);
      markCachedNotificationRead(item.id);
      toast.success("Notification marked as read.");
    } catch (err) {
      toast.error(err.message || "Failed to mark as read.");
    }
  };

  const handleMarkAllAsRead = async () => {
    if (counts.unread === 0 || isMarkingAll) return;
    setIsMarkingAll(true);
    try {
      await markAllAsRead();
      const now = new Date().toISOString();
      queryClient.setQueryData(listQueryKey, (old) => {
        if (!old) return old;
        return {
          ...old,
          items: (old.items || []).map((n) =>
            n.readAt ? n : { ...n, readAt: now }
          ),
        };
      });
    } catch (err) {
      toast.error(err.message || "Failed to mark all as read.");
    } finally {
      setIsMarkingAll(false);
    }
  };

  const handleDeleteConfirm = async () => {
    const item = deleteModalState.item;
    if (!item) return;
    try {
      await removeNotification(item.id, !item.readAt);
      toast.success("Notification deleted.");
      setDeleteModalState({ isOpen: false, item: null });
      if (notifications.length === 1 && currentPage > 1) {
        setCurrentPage((p) => p - 1);
      } else {
        await queryClient.invalidateQueries({
          queryKey: queryKeys.notifications.all,
        });
      }
    } catch (err) {
      toast.error(err.message || "Failed to delete notification.");
    }
  };

  const getItemIcon = (eventType) => {
    if (!eventType) return "bell";
    if (eventType.startsWith("user.") || eventType.startsWith("org_user.")) {
      return "user";
    }
    return "bell";
  };

  const filterTabs = [
    { id: "all", label: `All (${counts.total})` },
    { id: "unread", label: `Unread (${counts.unread})` },
    { id: "read", label: `Read (${counts.read})` },
  ];

  let emptyStateDescription =
    "There are no notifications to display right now.";
  if (activeFilter === "unread") {
    emptyStateDescription = "You have caught up with all your notifications.";
  } else if (searchTerm) {
    emptyStateDescription = "No notifications matched your search query.";
  }

  const renderContent = () => {
    if (isLoading) {
      return (
        <div className="space-y-2 p-3">
          {[0, 1, 2, 3, 4].map((i) => (
            <div
              key={`notification-skeleton-${i}`}
              className="flex items-start gap-3 rounded border border-border/60 p-3 bg-card"
            >
              <Skeleton className="h-9 w-9 rounded shrink-0" />
              <div className="flex-1 space-y-1.5">
                <Skeleton className="h-3.5 w-1/4 rounded" />
                <Skeleton className="h-3 w-3/4 rounded" />
                <Skeleton className="h-2.5 w-1/5 rounded" />
              </div>
            </div>
          ))}
        </div>
      );
    }

    if (notifications.length === 0) {
      return (
        <div className="flex flex-col items-center justify-center py-16 text-center">
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded bg-primary/10 text-primary">
            <Icon name="bell" size="24px" />
          </div>
          <p className="text-sm font-semibold text-foreground">
            No notifications found
          </p>
          <p className="mt-1 text-xs text-muted-foreground max-w-sm">
            {emptyStateDescription}
          </p>
        </div>
      );
    }

    return (
      <div className="divide-y divide-border">
        {notifications.map((item) => {
          const isUnread = !item.readAt;
          const iconName = getItemIcon(item.eventType);

          const actions = [
            isUnread && {
              id: `read-${item.id}`,
              label: "Mark as read",
              icon: "check",
              onClick: () => handleMarkAsReadSingle(item),
            },
            item.targetPath && {
              id: `view-${item.id}`,
              label: "View details",
              icon: "eye",
              onClick: () => {
                if (!item.readAt) {
                  void markAsRead(item.id);
                }
                void navigate(item.targetPath);
              },
            },
            {
              id: `delete-${item.id}`,
              label: "Delete",
              icon: "delete",
              variant: "destructive",
              onClick: () => setDeleteModalState({ isOpen: true, item }),
            },
          ].filter(Boolean);

          return (
            <div
              key={item.id}
              className={`group relative flex w-full items-start gap-3.5 px-4 py-3 text-left transition-colors duration-150 ${
                isUnread
                  ? "border-l-4 border-l-teal-600 bg-teal-50/50 hover:bg-teal-50/80 dark:bg-teal-950/20 dark:hover:bg-teal-950/40"
                  : "border-l-4 border-l-transparent bg-card hover:bg-muted/40"
              }`}
            >
              {/* Clickable notification content */}
              <button
                type="button"
                onClick={() => handleNotificationClick(item)}
                className="flex flex-1 items-start gap-3.5 min-w-0 cursor-pointer text-left focus:outline-hidden"
              >
                {/* Icon Container */}
                <div
                  className={`mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded transition-colors ${
                    isUnread
                      ? "bg-teal-100 text-teal-700 dark:bg-teal-900/50 dark:text-teal-300"
                      : "bg-muted text-muted-foreground"
                  }`}
                >
                  <Icon name={iconName} size="16px" />
                </div>

                {/* Text content */}
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <h4
                      className={`text-sm leading-tight ${
                        isUnread
                          ? "font-semibold text-foreground"
                          : "font-medium text-foreground/85"
                      }`}
                    >
                      {item.title}
                    </h4>
                  </div>

                  <p className="mt-1 text-xs text-muted-foreground leading-relaxed">
                    {item.message}
                  </p>

                  <div className="mt-1.5 flex items-center gap-1.5 text-[11px] text-muted-foreground">
                    <Icon name="calendar-days" size="12px" />
                    <span>
                      {formatDateWithMonthNameAndTime(item.createdAt)}
                    </span>
                  </div>
                </div>
              </button>

              {/* Right indicators & actions */}
              <div className="flex items-center gap-2 self-center shrink-0">
                {isUnread && (
                  <span
                    className="h-2 w-2 rounded bg-teal-600"
                    title="Unread"
                  />
                )}
                <TableRowActionDropdown actions={actions} />
              </div>
            </div>
          );
        })}
      </div>
    );
  };

  return (
    <div className="flex flex-col gap-3 py-2 w-full">
      <PageTitle title="All Notifications" />

      {/* Top 3 Stat Cards */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {/* Total Notifications */}
        <button
          type="button"
          onClick={() => handleFilterChange("all")}
          className={`flex items-center justify-between rounded border p-3.5 bg-card shadow-xs cursor-pointer text-left transition-all hover:border-teal-500/40 hover:shadow-sm ${
            activeFilter === "all" ? "ring-1 ring-teal-500/30" : "border-border"
          }`}
        >
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded bg-teal-50 text-teal-700 dark:bg-teal-950/40 dark:text-teal-400">
              <Icon name="bell" size="22px" />
            </div>
            <div>
              <p className="text-xs font-medium text-muted-foreground">
                Total Notifications
              </p>
              <h3 className="text-xl font-bold text-foreground">
                {counts.total}
              </h3>
            </div>
          </div>
        </button>

        {/* Unread */}
        <button
          type="button"
          onClick={() => handleFilterChange("unread")}
          className={`flex items-center justify-between rounded border p-3.5 bg-card shadow-xs cursor-pointer text-left transition-all hover:border-blue-500/40 hover:shadow-sm ${
            activeFilter === "unread"
              ? "ring-1 ring-blue-500/30"
              : "border-border"
          }`}
        >
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400">
              <Icon name="mail" size="22px" />
            </div>
            <div>
              <p className="text-xs font-medium text-muted-foreground">
                Unread Notifications
              </p>
              <h3 className="text-xl font-bold text-blue-600 dark:text-blue-400">
                {counts.unread}
              </h3>
            </div>
          </div>
        </button>

        {/* Read */}
        <button
          type="button"
          onClick={() => handleFilterChange("read")}
          className={`flex items-center justify-between rounded border p-3.5 bg-card shadow-xs cursor-pointer text-left transition-all hover:border-emerald-500/40 hover:shadow-sm ${
            activeFilter === "read"
              ? "ring-1 ring-emerald-500/30"
              : "border-border"
          }`}
        >
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded bg-emerald-50 text-emerald-600 dark:bg-emerald-950/40 dark:text-emerald-400">
              <Icon name="check-circle" size="22px" />
            </div>
            <div>
              <p className="text-xs font-medium text-muted-foreground">
                Read Notifications
              </p>
              <h3 className="text-xl font-bold text-emerald-600 dark:text-emerald-400">
                {counts.read}
              </h3>
            </div>
          </div>
        </button>
      </div>

      {/* Main Notifications Card Container */}
      <div className="flex flex-col rounded border border-border bg-card shadow-xs overflow-hidden">
        {/* Header bar: Title, Subtitle, Filter Buttons, Mark all as read */}
        <div className="flex flex-col gap-3 px-3 py-2 border-b border-border sm:flex-row sm:items-center sm:justify-between bg-card">
          <div>
            <h2 className="text-lg font-bold text-foreground leading-tight">
              Notifications
            </h2>
            <p className="text-xs text-muted-foreground mt-0.5">
              View and manage all system and organization activity
              notifications.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Filter Pills */}
            <div className="flex items-center rounded border border-border bg-muted/30 p-1">
              {filterTabs.map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => handleFilterChange(tab.id)}
                  className={`rounded px-3 py-1 text-xs font-medium transition-all ${
                    activeFilter === tab.id
                      ? "bg-teal-600 text-white shadow-xs"
                      : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            {/* Mark all as read button */}
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleMarkAllAsRead}
              disabled={counts.unread === 0 || isMarkingAll}
              className="h-8 gap-1.5 px-3 text-xs font-medium border-border hover:bg-muted"
            >
              <Icon name="check-check" size="15px" />
              <span>{isMarkingAll ? "Marking..." : "Mark all as read"}</span>
            </Button>
          </div>
        </div>

        {/* Filter bar: Search + Time Range Dropdown */}
        <div className="flex flex-col gap-2.5 px-3 py-2 border-b border-border bg-muted/10 sm:flex-row sm:items-center">
          {/* Search box using shared SearchInput with built-in debounced mode */}
          <div className="flex-1">
            <SearchInput
              debounced
              searchTerm={searchTerm}
              onSearch={handleSearch}
              onClearSearch={handleClearSearch}
              loading={isLoading}
              debounceDelay={600}
              placeholder="Search notifications..."
              className="h-9 w-full"
            />
          </div>

          {/* Time range dropdown */}
          <div className="w-fit shrink-0">
            <SelectDropdown
              value={timeRange}
              options={TIME_RANGE_OPTIONS}
              onChange={handleTimeRangeChange}
              placeholder="Select range..."
              className="h-9 text-xs justify-between rounded"
              align="end"
            />
          </div>
        </div>

        {/* Scrollable Notifications list with fixed viewport height */}
        <div className="overflow-y-auto max-h-[calc(100vh-380px)] min-h-80">
          {renderContent()}
        </div>

        {/* Pagination Footer */}
        {paginationMeta && paginationMeta.totalItems > 0 && (
          <div className="border-t border-border bg-card">
            <CustomPagination
              pagination={paginationMeta}
              onPageChange={handlePageChange}
              loading={isLoading}
              entityName="notifications"
            />
          </div>
        )}
      </div>

      {/* Delete Confirmation Modal */}
      {deleteModalState.isOpen && (
        <ConfirmModal
          open={deleteModalState.isOpen}
          onCancel={() => setDeleteModalState({ isOpen: false, item: null })}
          onConfirm={handleDeleteConfirm}
          title="Delete Notification"
          description={`Are you sure you want to delete "${deleteModalState.item?.title}"? This action cannot be undone.`}
          actionLabel="Delete"
          actionVariant="destructive"
          actionIcon="delete"
        />
      )}
    </div>
  );
}
