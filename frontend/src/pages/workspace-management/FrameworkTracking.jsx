import { useMemo } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useAuth } from "@/context/authContext/useAuth";
import { useHeaderTitle } from "@/hooks/useHeaderTitle";
import { queryKeys } from "@/lib/queryKeys";
import { ROUTES } from "@/routes/constants/route.constant";
import { getTrackedFrameworks } from "@/services/frameworkTrackingService";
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
import {
  COLOR_GRAY,
  FRAMEWORK_SCOPE_OFFICIAL,
  getSubscriptionStatusFilterLabel,
  getTrackingStageFilterLabel,
  LABELS,
  ROLE_GLOBAL_EXPERT,
  STATUS_ACTIVE,
  STATUS_EXPIRED,
  STATUS_IN_PROGRESS,
  STATUS_IN_REVIEW,
  STATUS_LIVE,
  STATUS_REVOKED,
  TRACKING_STAGE_BADGE_COLORS,
  TRACKING_SUBSCRIPTION_BADGE_COLORS,
} from "@/utils/commonUtils";

export default function FrameworkTracking() {
  useHeaderTitle("Framework Tracking", "My Workspace");
  const navigate = useNavigate();
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();

  const activeRole = user?.role?.toLowerCase() || "";
  const isGlobalExpert = activeRole === ROLE_GLOBAL_EXPERT;
  const searchTerm = searchParams.get("q") || "";
  const stageFilter = searchParams.get("stage") || "all";
  const subFilter = searchParams.get("sub") || "all";
  const trackingParams = {
    q: searchTerm,
    stage: stageFilter,
    sub: isGlobalExpert ? "all" : subFilter,
  };

  const {
    data: trackedList = [],
    isPending,
    isFetching,
    error: queryError,
    refetch: loadTracking,
  } = useQuery({
    queryKey: queryKeys.frameworkTracking.list(trackingParams),
    placeholderData: keepPreviousData,
    queryFn: async () => {
      const res = await getTrackedFrameworks(trackingParams);
      return res?.success && Array.isArray(res.data) ? res.data : [];
    },
  });

  const loading = isPending || isFetching;
  const error = queryError
    ? queryError.message || "Failed to load framework tracking."
    : null;

  const updateFilterParams = (updates) => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        Object.entries(updates).forEach(([key, value]) => {
          if (!value || value === "all") {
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

  const summary = useMemo(() => {
    const live = trackedList.filter(
      (f) => f.stageStatus === STATUS_LIVE
    ).length;
    const inFlight = trackedList.filter(
      (f) =>
        f.stageStatus === STATUS_IN_REVIEW ||
        f.stageStatus === STATUS_IN_PROGRESS
    ).length;
    const locked = trackedList.filter(
      (f) =>
        f.subscriptionStatus === STATUS_EXPIRED ||
        f.subscriptionStatus === STATUS_REVOKED
    ).length;
    return { total: trackedList.length, live, inFlight, locked };
  }, [trackedList]);

  const filteredFrameworks = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    return trackedList.filter((fw) => {
      if (stageFilter !== "all" && fw.stageStatus !== stageFilter) return false;
      if (
        !isGlobalExpert &&
        subFilter !== "all" &&
        fw.subscriptionStatus !== subFilter
      ) {
        return false;
      }
      if (!q) return true;
      return (
        fw.frameworkName.toLowerCase().includes(q) ||
        fw.frameworkCode.toLowerCase().includes(q) ||
        fw.organizationName.toLowerCase().includes(q) ||
        fw.pendingOwner.toLowerCase().includes(q)
      );
    });
  }, [trackedList, searchTerm, stageFilter, subFilter, isGlobalExpert]);

  const renderTrackingList = () => {
    if (loading && trackedList.length === 0) {
      return <LoadingSpinner className="py-12" />;
    }
    if (error) {
      return (
        <DashboardError error={error} onRetry={() => void loadTracking()} />
      );
    }
    if (filteredFrameworks.length === 0) {
      return (
        <div className="py-12 text-center text-xs text-muted-foreground">
          No frameworks match your current filters.
        </div>
      );
    }
    return (
      <div className="space-y-3">
        {filteredFrameworks.map((fw) => {
          const isOfficial = fw.scope === FRAMEWORK_SCOPE_OFFICIAL;
          return (
            <div
              key={fw.id}
              className="rounded border border-border bg-card p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4 hover:border-primary/40 transition-colors"
            >
              <div className="space-y-1.5 min-w-0 flex-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-sm font-semibold text-foreground">
                    {fw.frameworkName}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    ({fw.frameworkVersion})
                  </span>
                  <CustomBadge
                    label={fw.currentStage}
                    color={
                      TRACKING_STAGE_BADGE_COLORS[fw.stageStatus] || COLOR_GRAY
                    }
                    size="sm"
                  />
                  {!isOfficial &&
                    fw.subscriptionStatus &&
                    ![STATUS_EXPIRED, STATUS_REVOKED].includes(
                      fw.subscriptionStatus
                    ) && (
                      <CustomBadge
                        label={`Sub: ${fw.subscriptionStatus}`}
                        color={
                          TRACKING_SUBSCRIPTION_BADGE_COLORS[
                            fw.subscriptionStatus
                          ] || COLOR_GRAY
                        }
                        size="sm"
                      />
                    )}
                </div>

                <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                  {isOfficial ? (
                    <>
                      <span>
                        <strong className="text-foreground/80">Scope:</strong>{" "}
                        Official Catalog
                      </span>
                      {fw.categoryName && (
                        <span>
                          <strong className="text-foreground/80">
                            Category:
                          </strong>{" "}
                          {fw.categoryName}
                        </span>
                      )}
                      <span>
                        <strong className="text-foreground/80">
                          Global Expert:
                        </strong>{" "}
                        {fw.assignedExpert?.name}
                      </span>
                    </>
                  ) : (
                    <>
                      <span>
                        <strong className="text-foreground/80">Org:</strong>{" "}
                        {fw.organizationName}
                      </span>
                      {fw.assignedAuditor?.name && (
                        <span>
                          <strong className="text-foreground/80">
                            Auditor:
                          </strong>{" "}
                          {fw.assignedAuditor.name}
                        </span>
                      )}
                      <span>
                        <strong className="text-foreground/80">Expert:</strong>{" "}
                        {fw.assignedExpert?.name}
                      </span>
                      {fw.assignedItAdmin?.name && (
                        <span>
                          <strong className="text-foreground/80">
                            Org IT Admin:
                          </strong>{" "}
                          {fw.assignedItAdmin.name}
                        </span>
                      )}
                      {fw.assignedFrameworkSpecialist?.name && (
                        <span>
                          <strong className="text-foreground/80">
                            Framework Specialist:
                          </strong>{" "}
                          {fw.assignedFrameworkSpecialist.name}
                        </span>
                      )}
                      {(fw.assignedItAdmin ||
                        fw.assignedFrameworkSpecialist) && (
                        <span>
                          <strong className="text-foreground/80">
                            Evidence Collector:
                          </strong>{" "}
                          {(
                            fw.evidenceCollectorSetupStatus || "not_started"
                          ).replaceAll("_", " ")}
                        </span>
                      )}
                    </>
                  )}
                  <span>
                    <strong className="text-foreground/80">
                      Pending Owner:
                    </strong>{" "}
                    {fw.pendingOwner}
                  </span>
                  <span>
                    <strong className="text-foreground/80">
                      Last Activity:
                    </strong>{" "}
                    {formatDateWithMonthNameAndTime(fw.lastActivityAt)}
                  </span>
                </div>
              </div>

              <Button
                size="sm"
                onClick={() =>
                  void navigate(ROUTES.frameworkTrackingDetails(fw.id))
                }
                className="h-8 text-xs shrink-0"
              >
                View Lifecycle
              </Button>
            </div>
          );
        })}
      </div>
    );
  };

  return (
    <div className="space-y-2 my-2">
      <PageTitle title="Framework Tracking" />

      {/* Summary Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <StatCard
          title="Total Tracked Frameworks"
          icon="security"
          iconColor="text-primary"
          iconBg="bg-primary/10"
          borderColor="border-primary/40"
        >
          <p className="text-2xl font-bold text-foreground">{summary.total}</p>
        </StatCard>
        <StatCard
          title={isGlobalExpert ? "Finalized in Catalog" : "LIVE Deployed"}
          icon="check-circle"
          iconColor="text-emerald-600 dark:text-emerald-400"
          iconBg="bg-emerald-500/10"
          borderColor="border-emerald-500/30"
        >
          <p className="text-2xl font-bold text-emerald-600 dark:text-emerald-400">
            {summary.live}
          </p>
        </StatCard>
        <StatCard
          title={
            isGlobalExpert
              ? "In Governance / Review"
              : "In Review / Preparation"
          }
          icon="clock"
          iconColor="text-blue-600 dark:text-blue-400"
          iconBg="bg-blue-500/10"
          borderColor="border-blue-500/30"
        >
          <p className="text-2xl font-bold text-blue-600 dark:text-blue-400">
            {summary.inFlight}
          </p>
        </StatCard>
        {!isGlobalExpert && (
          <StatCard
            title="Expired / Revoked (Read-Only)"
            icon="warning"
            iconColor="text-red-600 dark:text-red-400"
            iconBg="bg-red-500/10"
            borderColor="border-red-500/30"
          >
            <p className="text-2xl font-bold text-red-600 dark:text-red-400">
              {summary.locked}
            </p>
          </StatCard>
        )}
      </div>

      <CardWrapper
        left={
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded bg-primary/10 flex items-center justify-center">
              <Icon name="activity" size="20px" className="text-primary" />
            </div>
            <div>
              <h1 className="text-sm font-semibold text-foreground">
                Framework Lifecycle Tracking
              </h1>
              <p className="text-xs text-muted-foreground">
                End-to-end visibility from assignment and assessment to LIVE
                deployment
              </p>
            </div>
          </div>
        }
        right={
          <div className="flex items-center gap-2 flex-wrap">
            <Button
              variant="outline"
              size="sm"
              onClick={() => void navigate(ROUTES.inbox)}
              className="h-8 text-xs gap-1.5"
            >
              <Icon name="mail" size="14px" />
              Back to Inbox
            </Button>
          </div>
        }
      >
        {/* Filter Bar */}
        <div className="flex flex-wrap items-center justify-between gap-2 pb-2 mb-2 border-b border-border">
          <SearchInput
            value={searchTerm}
            onChange={(val) => updateFilterParams({ q: val })}
            onClear={() => updateFilterParams({ q: "" })}
            placeholder={
              isGlobalExpert
                ? "Search official framework, category, or owner..."
                : "Search framework, org, or pending owner..."
            }
            className="w-100 h-8 text-xs"
          />
          <div className="flex items-center gap-2">
            <SelectDropdown
              value={stageFilter}
              allOptionValue="all"
              allOptionLabel={getTrackingStageFilterLabel("", isGlobalExpert)}
              options={
                isGlobalExpert
                  ? [
                      {
                        value: "all",
                        label: getTrackingStageFilterLabel("", true),
                      },
                      {
                        value: STATUS_LIVE,
                        label: getTrackingStageFilterLabel(STATUS_LIVE, true),
                      },
                      {
                        value: STATUS_IN_PROGRESS,
                        label: getTrackingStageFilterLabel(
                          STATUS_IN_PROGRESS,
                          true
                        ),
                      },
                    ]
                  : [
                      { value: "all", label: getTrackingStageFilterLabel("") },
                      {
                        value: STATUS_LIVE,
                        label: getTrackingStageFilterLabel(STATUS_LIVE),
                      },
                      {
                        value: STATUS_IN_REVIEW,
                        label: LABELS[STATUS_IN_REVIEW],
                      },
                      {
                        value: STATUS_IN_PROGRESS,
                        label: getTrackingStageFilterLabel(STATUS_IN_PROGRESS),
                      },
                      { value: STATUS_EXPIRED, label: LABELS[STATUS_EXPIRED] },
                      { value: STATUS_REVOKED, label: LABELS[STATUS_REVOKED] },
                    ]
              }
              onChange={(val) => updateFilterParams({ stage: val })}
              className="h-8 text-xs w-40"
            />
            {!isGlobalExpert && (
              <SelectDropdown
                value={subFilter}
                allOptionValue="all"
                allOptionLabel={getSubscriptionStatusFilterLabel("")}
                options={[
                  { value: "all", label: getSubscriptionStatusFilterLabel("") },
                  { value: STATUS_ACTIVE, label: LABELS[STATUS_ACTIVE] },
                  { value: STATUS_EXPIRED, label: LABELS[STATUS_EXPIRED] },
                  { value: STATUS_REVOKED, label: LABELS[STATUS_REVOKED] },
                ]}
                onChange={(val) => updateFilterParams({ sub: val })}
                className="h-8 text-xs w-36"
              />
            )}
          </div>
        </div>

        {/* List */}
        {renderTrackingList()}
      </CardWrapper>
    </div>
  );
}
