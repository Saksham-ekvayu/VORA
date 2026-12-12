import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useHeaderTitle } from "@/hooks/useHeaderTitle";
import { queryKeys } from "@/lib/queryKeys";
import { ROUTES } from "@/routes/constants/route.constant";
import { getTrackedFrameworkById } from "@/services/frameworkTrackingService";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import PageTitle from "@/components/custom/PageTitle";
import CardWrapper from "@/components/custom/CardWrapper";
import CustomBadge from "@/components/custom/CustomBadge";
import Icon from "@/components/custom/icon/Icon";
import UserMiniCard from "@/components/custom/UserMiniCard";
import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";
import DashboardError from "../dashboard-management/components/DashboardError";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  ASSIGNMENT_LIFECYCLE_STAGES,
  COLOR_BLUE,
  COLOR_EMERALD,
  COLOR_GRAY,
  COLOR_RED,
  FRAMEWORK_SCOPE_OFFICIAL,
  FRAMEWORK_TRACKING_DETAIL_TABS,
  OFFICIAL_LIFECYCLE_STAGES,
  STATUS_EXPIRED,
  STATUS_REVOKED,
} from "@/utils/commonUtils";

function EmptyState({ children }) {
  return (
    <p className="text-xs text-muted-foreground py-6 text-center">{children}</p>
  );
}

function LifecycleStepper({ stages, currentStageIdx }) {
  return (
    <div className="mb-5 rounded border border-border bg-muted/20 p-3 overflow-x-auto">
      <div className="flex items-center justify-between min-w-160 gap-2">
        {stages.map((stage, idx) => {
          const reached = currentStageIdx >= idx;
          const stageClass = reached
            ? "bg-primary text-primary-foreground"
            : "bg-muted text-muted-foreground";
          const labelClass = reached
            ? "font-semibold text-foreground"
            : "text-muted-foreground";
          return (
            <div
              key={stage.key}
              className="flex items-center gap-2 flex-1 min-w-0"
            >
              <div
                className={`w-6 h-6 rounded-full flex items-center justify-center text-[11px] font-bold shrink-0 ${stageClass}`}
              >
                {idx + 1}
              </div>
              <span className={`text-xs truncate ${labelClass}`}>
                {stage.label}
              </span>
              {idx < stages.length - 1 && (
                <div
                  className={`h-0.5 flex-1 ${currentStageIdx > idx ? "bg-primary" : "bg-border"}`}
                />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function FrameworkMetadata({ framework, isOfficial }) {
  if (isOfficial) {
    return (
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-5">
        <div className="rounded border border-border p-3 text-xs">
          <span className="text-muted-foreground block">Catalog Scope</span>
          <span className="font-semibold text-foreground">
            VORA Official Catalog
          </span>
          {framework.categoryName && (
            <span className="text-[11px] text-muted-foreground block">
              {framework.categoryName}
            </span>
          )}
        </div>
        <div className="rounded border border-border p-3 text-xs">
          <span className="text-muted-foreground block">
            Global Expert (Author)
          </span>
          <span className="font-semibold text-foreground">
            {framework.assignedExpert?.name}
          </span>
          <span className="text-[11px] text-muted-foreground block">
            {framework.assignedExpert?.email}
          </span>
        </div>
        <div className="rounded border border-border p-3 text-xs">
          <span className="text-muted-foreground block">Governance Status</span>
          <span className="font-semibold text-foreground">
            {framework.currentStage}
          </span>
          <span className="text-[11px] text-muted-foreground block">
            {framework.pendingOwner}
          </span>
        </div>
      </div>
    );
  }

  return null;
}

function TimelinePanel({ items }) {
  if (!items.length)
    return <EmptyState>No lifecycle events recorded.</EmptyState>;
  return (
    <div className="space-y-3">
      {items.map((ev) => (
        <div
          key={ev.id}
          className="flex gap-3 rounded border border-border p-3 bg-card text-xs"
        >
          <div className="w-2.5 h-2.5 rounded-full bg-primary mt-1 shrink-0" />
          <div className="flex-1 space-y-1">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-foreground">
                  {ev.title}
                </span>
                <CustomBadge label={ev.stage} color={COLOR_BLUE} size="sm" />
                {ev.version && ev.version !== "—" && (
                  <span className="px-1.5 py-0.5 rounded bg-muted text-[11px] font-mono">
                    {ev.version}
                  </span>
                )}
              </div>
              <span className="text-[11px] text-muted-foreground">
                {formatDateWithMonthNameAndTime(ev.at)}
              </span>
            </div>
            <p className="text-muted-foreground">{ev.remarks}</p>
            <p className="text-[11px] text-muted-foreground">
              Actor: <strong className="text-foreground">{ev.actor}</strong> (
              {ev.role})
            </p>
          </div>
        </div>
      ))}
    </div>
  );
}

function VersionsPanel({ items }) {
  if (!items.length)
    return <EmptyState>No deployment package versions recorded.</EmptyState>;
  return (
    <div className="space-y-3">
      {items.map((ver) => (
        <div
          key={ver.version}
          className="rounded border border-border p-3 text-xs space-y-1"
        >
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="font-mono font-bold text-foreground">
                {ver.version}
              </span>
              <CustomBadge
                label={`${ver.bumpType} Version`}
                color={COLOR_GRAY}
                size="sm"
              />
              <CustomBadge
                status={ver.decision?.toLowerCase()}
                label={ver.decision}
                size="sm"
              />
            </div>
            {ver.submittedAt && (
              <span className="text-[11px] text-muted-foreground">
                {formatDateWithMonthNameAndTime(ver.submittedAt)}
              </span>
            )}
          </div>
          <p className="text-muted-foreground">{ver.remarks}</p>
          <p className="text-[11px] text-muted-foreground">
            Submitted by {ver.submittedBy} • Reviewer: {ver.reviewer}
          </p>
        </div>
      ))}
    </div>
  );
}

function HistoryColumn({ title, items, emptyMessage, renderItem }) {
  return (
    <div className="space-y-2">
      <h3 className="font-semibold text-foreground">{title}</h3>
      {items.length ? (
        items.map(renderItem)
      ) : (
        <p className="text-muted-foreground">{emptyMessage}</p>
      )}
    </div>
  );
}

function MembershipHistory({ items }) {
  return (
    <HistoryColumn
      title="Role & Delegation History"
      items={items}
      emptyMessage="No role changes or delegations recorded."
      renderItem={(item, idx) => (
        <div
          key={`${item.action}-${idx}`}
          className="rounded border border-border p-3 space-y-2"
        >
          <div className="flex items-center justify-between gap-2">
            <span className="font-semibold text-foreground">{item.action}</span>
            {item.at && (
              <span className="text-[11px] text-muted-foreground">
                {formatDateWithMonthNameAndTime(item.at)}
              </span>
            )}
          </div>
          {(item.targetUser || item.user) && (
            <UserMiniCard
              name={item.targetUser?.name || item.user}
              email={item.targetUser?.email}
              avatar={item.targetUser?.avatar}
              size="sm"
            />
          )}
          {item.note && <p className="text-muted-foreground">{item.note}</p>}
          <div className="flex items-center gap-2 pt-1 border-t border-border/60 text-[11px] text-muted-foreground">
            <span className="shrink-0">By:</span>
            <UserMiniCard
              name={item.actorUser?.name || item.by || "System"}
              email={item.actorUser?.email}
              avatar={item.actorUser?.avatar}
              size="xs"
            />
          </div>
        </div>
      )}
    />
  );
}

function SubscriptionHistory({ items }) {
  return (
    <HistoryColumn
      title="Subscription Term History"
      items={items}
      emptyMessage="No subscription terms recorded."
      renderItem={(item, idx) => (
        <div
          key={`${item.event}-${idx}`}
          className="rounded border border-border p-3 space-y-2"
        >
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="font-semibold text-foreground">
                {item.event}
              </span>
              {item.status && <CustomBadge status={item.status} size="xs" />}
            </div>
            {item.at && (
              <span className="text-[11px] text-muted-foreground">
                {formatDateWithMonthNameAndTime(item.at)}
              </span>
            )}
          </div>
          <p className="text-muted-foreground">
            {item.startsAt
              ? formatDateWithMonthNameAndTime(item.startsAt)
              : "—"}
            {" — "}
            {item.endsAt ? formatDateWithMonthNameAndTime(item.endsAt) : "—"}
          </p>
          {item.reason && (
            <p className="text-muted-foreground">{item.reason}</p>
          )}
          <div className="flex items-center gap-2 pt-1 border-t border-border/60 text-[11px] text-muted-foreground">
            <span className="shrink-0">By:</span>
            <UserMiniCard
              name={item.actorUser?.name || item.by || "—"}
              email={item.actorUser?.email}
              avatar={item.actorUser?.avatar}
              size="xs"
            />
          </div>
        </div>
      )}
    />
  );
}

function TrackingTabContent({ activeTab, framework }) {
  if (activeTab === "timeline")
    return <TimelinePanel items={framework.timeline || []} />;
  if (activeTab === "versions")
    return <VersionsPanel items={framework.packageVersions || []} />;
  if (activeTab === "history") {
    return (
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
        <MembershipHistory items={framework.membershipHistory || []} />
        <SubscriptionHistory items={framework.subscriptionHistory || []} />
      </div>
    );
  }
  return null;
}

export default function FrameworkTrackingDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const rawTab = searchParams.get("tab");

  const handleTabChange = (tabKey) => {
    setSearchParams(tabKey === "timeline" ? {} : { tab: tabKey }, {
      replace: true,
    });
  };

  const {
    data: framework = null,
    isPending,
    isFetching,
    error: queryError,
    refetch: loadDetail,
  } = useQuery({
    queryKey: queryKeys.frameworkTracking.detail(id),
    enabled: Boolean(id),
    queryFn: async () => {
      const res = await getTrackedFrameworkById(id);
      return res?.success && res.data ? res.data : null;
    },
  });

  const loading = Boolean(id) && (isPending || isFetching);
  const error = queryError
    ? queryError.message || "Failed to load framework lifecycle."
    : null;

  const headerLabel = framework?.frameworkName || "Framework Lifecycle";
  useHeaderTitle(id, headerLabel);
  useHeaderTitle(id ? encodeURIComponent(id) : "", headerLabel);

  if (loading) {
    return <LoadingSpinner className="min-h-[calc(100vh-140px)]" />;
  }

  if (error) {
    return <DashboardError error={error} onRetry={() => void loadDetail()} />;
  }

  if (!framework) {
    return (
      <div className="py-12 text-center space-y-3">
        <p className="text-sm font-medium text-foreground">
          Tracked framework not found.
        </p>
        <Button
          size="sm"
          onClick={() => void navigate(ROUTES.frameworkTracking)}
        >
          Back to Framework Tracking
        </Button>
      </div>
    );
  }

  const isOfficial = framework.scope === FRAMEWORK_SCOPE_OFFICIAL;
  const lifecycleStages = isOfficial
    ? OFFICIAL_LIFECYCLE_STAGES
    : ASSIGNMENT_LIFECYCLE_STAGES;
  const visibleTabs = isOfficial
    ? FRAMEWORK_TRACKING_DETAIL_TABS.filter((t) => t.key === "timeline")
    : FRAMEWORK_TRACKING_DETAIL_TABS;
  const activeTab = visibleTabs.some((t) => t.key === rawTab)
    ? rawTab
    : "timeline";

  const currentStageIdx = lifecycleStages.findIndex(
    (s) => s.key === framework.stageKey
  );
  const isLocked =
    !isOfficial &&
    (framework.subscriptionStatus === STATUS_EXPIRED ||
      framework.subscriptionStatus === STATUS_REVOKED);
  const officialLabel = framework.categoryName
    ? `Official Catalog • ${framework.categoryName}`
    : "Official Catalog";
  const scopeSubtitle = isOfficial ? officialLabel : framework.organizationName;

  return (
    <div className="space-y-2 my-2">
      <PageTitle title={`${framework.frameworkName} — Lifecycle`} />

      <CardWrapper
        left={
          <div className="space-y-1">
            <div className="flex items-center gap-2 flex-wrap">
              <h1 className="text-base font-bold text-foreground">
                {framework.frameworkName}
              </h1>
              <span className="text-xs text-muted-foreground">
                ({framework.frameworkVersion})
              </span>
              <CustomBadge
                label={framework.currentStage}
                color={isLocked ? COLOR_RED : COLOR_BLUE}
                size="sm"
              />
              {!isOfficial &&
                framework.subscriptionStartsAt &&
                ![STATUS_EXPIRED, STATUS_REVOKED].includes(
                  framework.subscriptionStatus
                ) && (
                  <CustomBadge
                    label={`Subscription: ${framework.subscriptionStatus}`}
                    color={isLocked ? COLOR_RED : COLOR_EMERALD}
                    size="sm"
                  />
                )}
            </div>
            <p className="text-xs text-muted-foreground">
              {scopeSubtitle} • Pending Owner:{" "}
              <strong className="text-foreground">
                {framework.pendingOwner}
              </strong>
            </p>
          </div>
        }
        right={
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => void navigate(ROUTES.frameworkTracking)}
              className="h-8 text-xs"
            >
              <Icon name="chevron-left" size="14px" className="mr-1" />
              Back
            </Button>
          </div>
        }
      >
        {isLocked && (
          <div className="mb-4 flex items-center justify-between gap-2 px-4 py-3 rounded border bg-red-500/10 border-red-500/30 text-xs">
            <div className="flex items-center gap-2">
              <Icon
                name="warning"
                size="16px"
                className="text-red-600 dark:text-red-400 shrink-0"
              />
              <div>
                <span className="font-bold text-red-700 dark:text-red-400 block">
                  {framework.subscriptionStatus === "revoked"
                    ? "Assignment Revoked — Read-Only History"
                    : "Subscription Expired — Operations Locked"}
                </span>
                <span className="text-[11px] text-muted-foreground">
                  Operational writes, Evidence Collector paths, and package
                  deployments are disabled. Historical records remain readable.
                </span>
              </div>
            </div>
          </div>
        )}

        <LifecycleStepper
          stages={lifecycleStages}
          currentStageIdx={currentStageIdx}
        />

        <FrameworkMetadata framework={framework} isOfficial={isOfficial} />

        {/* Tabs */}
        <div className="border-b border-border pb-3 mb-4">
          <Tabs value={activeTab} onValueChange={handleTabChange}>
            <TabsList className="h-8">
              {visibleTabs.map((tab) => (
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
        </div>

        <TrackingTabContent activeTab={activeTab} framework={framework} />
      </CardWrapper>
    </div>
  );
}
