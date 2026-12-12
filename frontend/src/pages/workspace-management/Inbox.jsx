/* eslint-disable react/prop-types */
import { lazy, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { useAuth } from "@/context/authContext/useAuth";
import { useHeaderTitle } from "@/hooks/useHeaderTitle";
import { useInbox } from "@/hooks/useInbox";
import { ROUTES } from "@/routes/constants/route.constant";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import PageTitle from "@/components/custom/PageTitle";
import CardWrapper from "@/components/custom/CardWrapper";
import CustomBadge from "@/components/custom/CustomBadge";
import SearchInput from "@/components/custom/SearchInput";
import SelectDropdown from "@/components/custom/SelectDropdown";
import StatCard from "@/components/custom/StatCard";
import Icon from "@/components/custom/icon/Icon";
import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";
import DashboardError from "../dashboard-management/components/DashboardError";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import LazyBoundary from "@/components/custom/LazyBoundary";

const InboxItemDetailModal = lazy(
  () => import("./components/InboxItemDetailModal")
);
import {
  COLOR_BLUE,
  COLOR_GRAY,
  FRAMEWORK_SCOPE_OFFICIAL,
  getInboxDirectionFilterLabel,
  getInboxPriorityFilterLabel,
  getInboxStatusFilterLabel,
  getRoleLabel,
  HIGH,
  INBOX_DIRECTION_INCOMING,
  INBOX_DIRECTION_OUTGOING,
  INBOX_ITEM_TYPE_ACTIVITY,
  INBOX_PRIORITY_BADGE_COLORS,
  INBOX_STATUS_BADGE_COLORS,
  INBOX_TABS,
  LABELS,
  LOW,
  MEDIUM,
  STATUS_BLOCKED,
  STATUS_CANCELLED,
  STATUS_COMPLETED,
  STATUS_IN_PROGRESS,
  STATUS_PENDING,
} from "@/utils/commonUtils";

function InboxItemCard({ item, onOpenAction, onStartTask, onViewDetail }) {
  const statusColor = INBOX_STATUS_BADGE_COLORS[item.status] || COLOR_GRAY;
  const priorityColor =
    INBOX_PRIORITY_BADGE_COLORS[item.priority] || COLOR_GRAY;
  const isBlocked =
    item.status === STATUS_BLOCKED || item.status === STATUS_CANCELLED;

  return (
    <div className="rounded border border-border p-4 transition-colors bg-card hover:border-border/80">
      <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-3">
        <div className="space-y-1.5 min-w-0 flex-1">
          <div className="flex items-center gap-2 flex-wrap">
            <CustomBadge
              label={LABELS[item.itemType] || "Item"}
              color={COLOR_BLUE}
              size="sm"
            />
            <CustomBadge
              label={LABELS[item.status] || item.status.replace("_", " ")}
              color={statusColor}
              size="sm"
            />
            <CustomBadge
              label={`${LABELS[item.priority] || item.priority} priority`}
              color={priorityColor}
              size="sm"
            />
            {item.direction && (
              <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-muted text-muted-foreground">
                {LABELS[item.direction] || item.direction}
              </span>
            )}
          </div>

          <h3 className="text-sm font-semibold text-foreground leading-snug">
            {item.title}
          </h3>
          <p className="text-xs text-muted-foreground leading-relaxed">
            {item.description}
          </p>
        </div>

        <div className="flex items-center gap-2 shrink-0 flex-wrap lg:flex-nowrap">
          <Button
            variant="outline"
            size="sm"
            onClick={() => onViewDetail(item)}
            className="h-8 text-xs"
          >
            Details
          </Button>

          {item.status === STATUS_PENDING &&
            item.itemType !== INBOX_ITEM_TYPE_ACTIVITY && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => onStartTask(item.id)}
                className="h-8 text-xs"
              >
                Acknowledge
              </Button>
            )}

          <Button
            size="sm"
            variant={isBlocked ? "outline" : "default"}
            onClick={() => onOpenAction(item)}
            className="h-8 text-xs"
          >
            {item.actionLabel}
          </Button>
        </div>
      </div>

      {item.blockedReason && (
        <div className="flex items-center gap-1.5 text-[11px] text-red-600 dark:text-red-400 bg-red-500/10 border border-red-500/20 rounded px-2.5 py-1.5 mt-2">
          <Icon name="warning" size="14px" className="shrink-0" />
          <span>{item.blockedReason}</span>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-2 text-[11px] text-muted-foreground w-full">
        <span>
          <strong className="text-foreground/80">Framework:</strong>{" "}
          {item.frameworkName}
          {item.frameworkVersion ? ` (${item.frameworkVersion})` : ""}
        </span>
        <span>
          <strong className="text-foreground/80">
            {item.scope === FRAMEWORK_SCOPE_OFFICIAL ? "Scope:" : "Org:"}
          </strong>{" "}
          {item.organizationName}
        </span>
        <span>
          <strong className="text-foreground/80">Owner:</strong>{" "}
          {item.currentOwner}
        </span>
        <span>
          <strong className="text-foreground/80">Created:</strong>{" "}
          {formatDateWithMonthNameAndTime(item.createdAt)}
        </span>
      </div>
    </div>
  );
}

export default function Inbox() {
  useHeaderTitle("Inbox", "My Workspace");
  const navigate = useNavigate();
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();

  const activeTab = INBOX_TABS.some((t) => t.key === searchParams.get("tab"))
    ? searchParams.get("tab")
    : "all";
  const activeRole = user?.role?.toLowerCase() || "";
  const searchTerm = searchParams.get("q") || "";
  const statusFilter = searchParams.get("status") || "all";
  const priorityFilter = searchParams.get("priority") || "all";
  const directionFilter = searchParams.get("direction") || "all";
  const currentPage = Math.max(
    1,
    Number.parseInt(searchParams.get("page") || "1", 10) || 1
  );
  const [selectedItem, setSelectedItem] = useState(null);
  const pageSize = 6;
  const { summary, items, meta, loading, error, refresh, acknowledgeTask } =
    useInbox({
      tab: activeTab,
      status: statusFilter,
      priority: priorityFilter,
      direction: directionFilter,
      q: searchTerm,
      page: currentPage,
      limit: pageSize,
      enabled: true,
    });

  const updateFilterParams = (updates) => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        Object.entries(updates).forEach(([key, value]) => {
          const isDefault =
            value === undefined ||
            value === null ||
            value === "" ||
            value === "all" ||
            (key === "page" && Number(value) <= 1);
          if (isDefault) {
            next.delete(key);
          } else {
            next.set(key, String(value));
          }
        });
        return next;
      },
      { replace: true }
    );
  };

  const summaryCounts = summary || {
    actionRequired: 0,
    incomingRequests: 0,
    unreadUpdates: 0,
    trackedFrameworks: 0,
  };
  const paginatedItems = items || [];
  const totalItems = meta?.total ?? paginatedItems.length;
  const totalPages = Math.max(1, meta?.totalPages || 1);

  const handleTabChange = (tabKey) => {
    updateFilterParams({ tab: tabKey, page: 1 });
  };

  const handleStartTask = async (id) => {
    try {
      await acknowledgeTask(id);
      toast.success("Task acknowledged and marked In Progress");
    } catch (err) {
      toast.error(err?.message || "Could not acknowledge task");
    }
  };

  const renderInboxContent = () => {
    if (loading && !items) {
      return <LoadingSpinner className="py-12" />;
    }
    if (error) {
      return <DashboardError error={error} onRetry={() => void refresh()} />;
    }
    if (paginatedItems.length === 0) {
      return (
        <div className="py-12 text-center space-y-2">
          <Icon
            name="mail"
            size="32px"
            className="mx-auto text-muted-foreground/50"
          />
          <p className="text-sm font-medium text-foreground">
            No inbox items match your current filters
          </p>
          <p className="text-xs text-muted-foreground">
            Try clearing your search or switching tabs.
          </p>
        </div>
      );
    }
    return (
      <div className="space-y-3">
        {paginatedItems.map((item) => (
          <InboxItemCard
            key={item.id}
            item={item}
            onOpenAction={(target) => void navigate(target.actionPath)}
            onStartTask={handleStartTask}
            onViewDetail={setSelectedItem}
          />
        ))}
      </div>
    );
  };

  return (
    <div className="space-y-2 my-2">
      <PageTitle title="Workspace Inbox" />

      {/* Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <StatCard
          title="Action Required"
          icon="clock"
          iconColor="text-amber-600 dark:text-amber-400"
          iconBg="bg-amber-500/10"
          borderColor="border-amber-500/30"
          onClick={() => handleTabChange("action-required")}
        >
          <p className="text-2xl font-bold text-foreground">
            {summaryCounts.actionRequired}
          </p>
        </StatCard>
        <StatCard
          title="Incoming Requests"
          icon="mail"
          iconColor="text-blue-600 dark:text-blue-400"
          iconBg="bg-blue-500/10"
          borderColor="border-blue-500/30"
          onClick={() => handleTabChange("requests")}
        >
          <p className="text-2xl font-bold text-foreground">
            {summaryCounts.incomingRequests}
          </p>
        </StatCard>
        <StatCard
          title="Unread Notifications"
          icon="bell"
          iconColor="text-primary"
          iconBg="bg-primary/10"
          borderColor="border-primary/40"
          onClick={() => void navigate(`${ROUTES.notifications}?filter=unread`)}
        >
          <p className="text-2xl font-bold text-foreground">
            {summaryCounts.unreadUpdates}
          </p>
        </StatCard>
        <StatCard
          title="Tracked Frameworks"
          icon="security"
          iconColor="text-emerald-600 dark:text-emerald-400"
          iconBg="bg-emerald-500/10"
          borderColor="border-emerald-500/30"
          navigation={ROUTES.frameworkTracking}
        >
          <p className="text-2xl font-bold text-foreground">
            {summaryCounts.trackedFrameworks ?? 0}
          </p>
        </StatCard>
      </div>

      {/* Main Inbox Card */}
      <CardWrapper
        left={
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded bg-primary/10 flex items-center justify-center">
              <Icon name="mail" size="20px" className="text-primary" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-sm font-semibold text-foreground">
                  Workspace Inbox
                </h1>
                {activeRole && (
                  <CustomBadge
                    label={getRoleLabel(activeRole)}
                    color={COLOR_BLUE}
                    size="sm"
                  />
                )}
              </div>
              <p className="text-xs text-muted-foreground">
                Actionable tasks, workflow requests, and lifecycle updates
              </p>
            </div>
          </div>
        }
        right={
          <div className="flex items-center gap-2 flex-wrap">
            <Button
              variant="outline"
              size="sm"
              onClick={() => void navigate(ROUTES.frameworkTracking)}
              className="h-8 text-xs gap-1.5"
            >
              <Icon name="activity" size="14px" />
              Framework Tracking
            </Button>
          </div>
        }
      >
        {/* Tabs + Filters */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 pb-3 mb-3 border-b border-border">
          <Tabs value={activeTab} onValueChange={handleTabChange}>
            <TabsList className="h-8">
              {INBOX_TABS.map((tab) => (
                <TabsTrigger
                  key={tab.key}
                  value={tab.key}
                  className="text-xs px-3 py-1"
                >
                  {tab.label}
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>

          <div className="flex items-center gap-2 flex-wrap">
            <SearchInput
              value={searchTerm}
              onChange={(val) => updateFilterParams({ q: val, page: 1 })}
              onClear={() => updateFilterParams({ q: "", page: 1 })}
              placeholder="Search tasks, frameworks, orgs..."
              className="w-80 h-8 text-xs"
            />
            <SelectDropdown
              value={statusFilter}
              allOptionValue="all"
              allOptionLabel={getInboxStatusFilterLabel("")}
              options={[
                { value: "all", label: getInboxStatusFilterLabel("") },
                { value: STATUS_PENDING, label: LABELS[STATUS_PENDING] },
                {
                  value: STATUS_IN_PROGRESS,
                  label: LABELS[STATUS_IN_PROGRESS],
                },
                { value: STATUS_BLOCKED, label: LABELS[STATUS_BLOCKED] },
                { value: STATUS_COMPLETED, label: LABELS[STATUS_COMPLETED] },
                { value: STATUS_CANCELLED, label: LABELS[STATUS_CANCELLED] },
              ]}
              onChange={(val) => updateFilterParams({ status: val, page: 1 })}
              className="h-8 text-xs w-32"
            />
            <SelectDropdown
              value={priorityFilter}
              allOptionValue="all"
              allOptionLabel={getInboxPriorityFilterLabel("")}
              options={[
                { value: "all", label: getInboxPriorityFilterLabel("") },
                { value: HIGH, label: LABELS[HIGH] },
                { value: MEDIUM, label: LABELS[MEDIUM] },
                { value: LOW, label: LABELS[LOW] },
              ]}
              onChange={(val) => updateFilterParams({ priority: val, page: 1 })}
              className="h-8 text-xs w-32"
            />
            {activeTab === "requests" && (
              <SelectDropdown
                value={directionFilter}
                allOptionValue="all"
                allOptionLabel={getInboxDirectionFilterLabel("")}
                options={[
                  { value: "all", label: getInboxDirectionFilterLabel("") },
                  {
                    value: INBOX_DIRECTION_INCOMING,
                    label: LABELS[INBOX_DIRECTION_INCOMING],
                  },
                  {
                    value: INBOX_DIRECTION_OUTGOING,
                    label: LABELS[INBOX_DIRECTION_OUTGOING],
                  },
                ]}
                onChange={(val) =>
                  updateFilterParams({ direction: val, page: 1 })
                }
                className="h-8 text-xs w-36"
              />
            )}
          </div>
        </div>

        {/* Item List */}
        {renderInboxContent()}

        {/* Pagination */}
        {totalItems > pageSize && (
          <div className="flex items-center justify-between pt-4 mt-4 border-t border-border text-xs text-muted-foreground">
            <span>
              Showing {(currentPage - 1) * pageSize + 1}–
              {Math.min(currentPage * pageSize, totalItems)} of {totalItems}{" "}
              items
            </span>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={currentPage <= 1}
                onClick={() =>
                  updateFilterParams({ page: Math.max(1, currentPage - 1) })
                }
                className="h-7 text-xs"
              >
                Previous
              </Button>
              <span>
                Page {currentPage} of {totalPages}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={currentPage >= totalPages}
                onClick={() =>
                  updateFilterParams({
                    page: Math.min(totalPages, currentPage + 1),
                  })
                }
                className="h-7 text-xs"
              >
                Next
              </Button>
            </div>
          </div>
        )}
      </CardWrapper>

      {selectedItem && (
        <LazyBoundary fallback={null}>
          <InboxItemDetailModal
            item={selectedItem}
            onClose={() => setSelectedItem(null)}
            onAction={(item) => {
              setSelectedItem(null);
              void navigate(item.actionPath);
            }}
          />
        </LazyBoundary>
      )}
    </div>
  );
}
