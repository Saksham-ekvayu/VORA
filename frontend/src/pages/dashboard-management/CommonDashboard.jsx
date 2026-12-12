import { useDashboardAnalytics } from "./hooks/useDashboardAnalytics";

import { CardContent, CardTitle } from "@/components/ui/card";
import CustomBadge from "@/components/custom/CustomBadge";
import { Button } from "@/components/ui/button";
import CardWrapper from "../../components/custom/CardWrapper";
import DashboardHeaderCard from "./components/DashboardHeaderCard";
import {
  COLOR_AMBER,
  COLOR_BLUE,
  COLOR_EMERALD,
  ROLE_ORG_EXPERT,
  STATUS_APPROVED,
  STATUS_FINALIZED,
  STATUS_REJECTED,
  STATUS_RETURNED,
} from "@/utils/commonUtils";
import { useAuth } from "@/context/authContext/useAuth";
import { useDateFilter } from "./hooks/useDateFilter";
import { Link } from "react-router-dom";
import useDeploymentFrameworkRoutes from "@/hooks/useDeploymentFrameworkRoutes";
import { ROUTES } from "@/routes/constants/route.constant";
import Icon from "@/components/custom/icon/Icon";
import FrameworkMiniCard from "@/components/custom/FrameworkMiniCard";
import UserMiniCard from "@/components/custom/UserMiniCard";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";

import DashboardError from "./components/DashboardError";
import { Skeleton } from "@/components/ui/skeleton";
import { getInternalExpertDashboardAnalytics } from "@/services/dashboardService";
import {
  Table,
  TableHeader,
  TableBody,
  TableHead,
  TableRow,
  TableCell,
} from "@/components/ui/table";
import StatCard from "../../components/custom/StatCard";
import PageTitle from "@/components/custom/PageTitle";

const ASSESSMENT_STAGE_BADGE = {
  pending_expert_approval: {
    label: "Pending Finalisation",
    color: COLOR_AMBER,
  },
  finalized: {
    label: "Finalized",
    color: COLOR_EMERALD,
  },
  in_assessment: {
    label: "In Assessment",
    color: COLOR_BLUE,
  },
};

const WORKFLOW_STEPS = [
  [
    "user-check",
    "1. Assigned as Expert",
    "Org Admin assigns you as primary Expert on a framework assignment.",
    "bg-primary/10 text-primary",
  ],
  [
    "checklist",
    "2. Assessment Finalisation",
    "Review Auditor's control applicability & custom controls, then finalize.",
    "bg-amber-50 text-amber-600",
  ],
  [
    "search",
    "3. Package Review Request",
    "Auditor prepares deployment package and explicitly submits for review.",
    "bg-secondary/10 text-secondary",
  ],
  [
    "analytics",
    "4. Analysis & Remarks",
    "Inspect deployment points, comparison, gap analysis & add remarks.",
    "bg-orange-50 text-orange-600",
  ],
  [
    "rocket",
    "5. Approve / Return",
    "Approve package for LIVE deployment or return with remarks.",
    "bg-primary/10 text-primary",
  ],
];

function renderSkeletonRows(keyPrefix, columnCount = 6) {
  return Array.from({ length: 3 }).map((_, i) => (
    <TableRow
      key={`${keyPrefix}-skeleton-${i}`}
      className="border-b border-border/50"
    >
      {Array.from({ length: columnCount }).map((__, colIdx) => (
        <TableCell key={`${keyPrefix}-col-${colIdx}`} className="px-4 py-4">
          <Skeleton className="h-8 w-full" />
        </TableCell>
      ))}
    </TableRow>
  ));
}

export default function CommonDashboard() {
  const { user } = useAuth();
  const deploymentFrameworkRoutes = useDeploymentFrameworkRoutes();
  const { datePreset, startDate, endDate, handleDateChange } = useDateFilter();

  const {
    dashboardData,
    loading: isLoading,
    error,
    refetch: fetchDashboardData,
  } = useDashboardAnalytics(
    ROLE_ORG_EXPERT,
    getInternalExpertDashboardAnalytics,
    { startDate, endDate },
    { fallbackMessage: "Failed to load dashboard data" }
  );

  const renderAssignmentRows = () => {
    if (isLoading || !dashboardData) {
      return renderSkeletonRows("org-expert-asgn", 6);
    }

    const assignedList = dashboardData?.assignedFrameworks || [];
    if (assignedList.length === 0) {
      return (
        <TableRow>
          <TableCell
            colSpan={6}
            className="text-center py-8 text-muted-foreground"
          >
            No framework assignments found for the selected period.
          </TableCell>
        </TableRow>
      );
    }

    return assignedList.map((item) => {
      const isPendingApproval =
        item.assessmentStage === "pending_expert_approval";
      const stageBadge =
        ASSESSMENT_STAGE_BADGE[item.assessmentStage] ||
        ASSESSMENT_STAGE_BADGE.in_assessment;

      return (
        <TableRow
          key={item.id}
          className="border-b border-border/50 last:border-0 hover:bg-muted/30"
        >
          <TableCell className="px-5 py-3">
            <FrameworkMiniCard
              name={item.frameworkName}
              description={item.frameworkCode || item.frameworkVersion}
              link={ROUTES.assignedFrameworks.details(item.id)}
            />
          </TableCell>
          <TableCell className="px-4 py-3">
            <CustomBadge
              label={stageBadge.label}
              color={stageBadge.color}
              size="sm"
            />
          </TableCell>
          <TableCell className="px-4 py-3">
            <CustomBadge status={item.subscriptionStatus} size="sm" />
          </TableCell>
          <TableCell className="px-4 py-3">
            {item.assignedAuditor ? (
              <UserMiniCard
                name={item.assignedAuditor.name}
                email={item.assignedAuditor.email}
                avatar={item.assignedAuditor.avatar}
              />
            ) : (
              <span className="text-xs text-muted-foreground">Unassigned</span>
            )}
          </TableCell>
          <TableCell className="px-4 py-3">
            <div className="font-medium">
              {item.assignedAt
                ? formatDateWithMonthNameAndTime(item.assignedAt)
                : "—"}
            </div>
          </TableCell>
          <TableCell className="px-5 py-3 text-right">
            <Button
              size="xs"
              variant={isPendingApproval ? "default" : "outline"}
            >
              <Link
                to={ROUTES.assignedFrameworks.details(item.id)}
                className="flex items-center gap-1"
              >
                {isPendingApproval ? "Review & Finalize" : "View"}
                <Icon name="chevron-right" size="16px" />
              </Link>
            </Button>
          </TableCell>
        </TableRow>
      );
    });
  };

  const renderTableBody = () => {
    if (isLoading || !dashboardData) {
      return renderSkeletonRows("org-expert-pkg", 7);
    }

    if (dashboardData?.reviewRequests?.length === 0) {
      return (
        <TableRow>
          <TableCell
            colSpan={7}
            className="text-center py-8 text-muted-foreground"
          >
            No package review requests found for the selected period.
          </TableCell>
        </TableRow>
      );
    }

    return dashboardData?.reviewRequests?.map((item) => {
      const reviewStatus = item.reviewStatus?.toLowerCase();
      const isReviewComplete = [
        STATUS_APPROVED,
        STATUS_REJECTED,
        STATUS_RETURNED,
      ].includes(reviewStatus);

      return (
        <TableRow
          key={`${item.id}-${item.frameworkVersion}-${item.packageVersion}`}
          className="border-b border-border/50 last:border-0 hover:bg-muted/30"
        >
          <TableCell className="px-5 py-3">
            <FrameworkMiniCard
              name={item.frameworkName}
              description={item.frameworkVersion}
              link={deploymentFrameworkRoutes.details(item.id)}
            />
          </TableCell>
          <TableCell className="px-4 py-3">
            <div className="font-medium">{item.packageVersion}</div>
          </TableCell>
          <TableCell className="px-4 py-3">
            <CustomBadge status={item.reviewStatus} size="sm" />
          </TableCell>
          <TableCell className="px-4 py-3">
            <div className="text-lg font-semibold text-foreground">
              {item.health}%
            </div>
          </TableCell>
          <TableCell className="px-4 py-3">
            <UserMiniCard
              name={item.requestedBy.name}
              email={item.requestedBy.email}
              avatar={item.requestedBy.avatar}
            />
          </TableCell>
          <TableCell className="px-4 py-3">
            <div className="font-medium">
              {formatDateWithMonthNameAndTime(item.requestedAt)}
            </div>
          </TableCell>
          <TableCell className="px-5 py-3 text-right">
            <Button
              size="xs"
              variant={isReviewComplete ? "outline" : "default"}
            >
              <Link
                to={deploymentFrameworkRoutes.packageAnalysis(item.id, {
                  "package-version": item.packageVersion,
                })}
                className="flex items-center gap-1"
              >
                {isReviewComplete ? "View" : "Review Now"}
                <Icon name="chevron-right" size="16px" />
              </Link>
            </Button>
          </TableCell>
        </TableRow>
      );
    });
  };

  return (
    <div className="space-y-3 my-2">
      <PageTitle title="Org Expert Dashboard" />

      {error ? (
        <DashboardError
          error={error}
          onRetry={() => fetchDashboardData({ startDate, endDate })}
        />
      ) : (
        <>
          {/* Metrics */}
          <DashboardHeaderCard
            user={user}
            datePreset={datePreset}
            startDate={startDate}
            endDate={endDate}
            onDateChange={handleDateChange}
          >
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <StatCard
                icon="layers"
                iconColor="text-blue-500"
                iconBg="bg-blue-500/10"
                borderColor="border-blue-500/40"
                title="Assigned Frameworks"
                navigation={ROUTES.assignedFrameworks.list}
              >
                {isLoading || !dashboardData ? (
                  <Skeleton className="h-10 w-16 mt-1" />
                ) : (
                  <p className="text-4xl font-bold text-blue-500 group-hover:opacity-80 transition-opacity">
                    {dashboardData?.metrics?.assigned || 0}
                  </p>
                )}
              </StatCard>
              <StatCard
                icon="checklist"
                iconColor="text-amber-500"
                iconBg="bg-amber-500/10"
                borderColor="border-amber-500/40"
                title="Pending Finalisation"
                navigation={ROUTES.assignedFrameworks.list}
              >
                {isLoading || !dashboardData ? (
                  <Skeleton className="h-10 w-16 mt-1" />
                ) : (
                  <p className="text-4xl font-bold text-amber-500 group-hover:opacity-80 transition-opacity">
                    {dashboardData?.metrics?.pendingFinalization || 0}
                  </p>
                )}
              </StatCard>
              <StatCard
                icon="document"
                iconColor="text-primary"
                iconBg="bg-primary/10"
                borderColor="border-primary/40"
                title="Requested Packages"
                navigation={deploymentFrameworkRoutes.list}
              >
                {isLoading || !dashboardData ? (
                  <Skeleton className="h-10 w-16 mt-1" />
                ) : (
                  <p className="text-4xl font-bold text-primary group-hover:opacity-80 transition-opacity">
                    {dashboardData?.metrics?.requested || 0}
                  </p>
                )}
              </StatCard>
              <StatCard
                icon="verified"
                iconColor="text-green-500"
                iconBg="bg-green-500/10"
                borderColor="border-green-500/40"
                title="Approved Packages"
                navigation={ROUTES.requestedDeploymentFrameworks.byReviewStatus(
                  STATUS_APPROVED
                )}
              >
                {isLoading || !dashboardData ? (
                  <Skeleton className="h-10 w-16 mt-1" />
                ) : (
                  <p className="text-4xl font-bold text-green-500 group-hover:opacity-80 transition-opacity">
                    {dashboardData?.metrics?.approved || 0}
                  </p>
                )}
              </StatCard>
              <StatCard
                icon="rotate-left"
                iconColor="text-destructive"
                iconBg="bg-destructive/10"
                borderColor="border-destructive/40"
                title="Returned Packages"
                navigation={ROUTES.requestedDeploymentFrameworks.byReviewStatus(
                  STATUS_REJECTED
                )}
              >
                {isLoading || !dashboardData ? (
                  <Skeleton className="h-10 w-16 mt-1" />
                ) : (
                  <p className="text-4xl font-bold text-destructive group-hover:opacity-80 transition-opacity">
                    {dashboardData?.metrics?.returned || 0}
                  </p>
                )}
              </StatCard>
            </div>
          </DashboardHeaderCard>

          {/* Assigned Frameworks & Assessment Finalisation (Stages 3 & 4) */}
          <CardWrapper
            left={
              <div>
                <CardTitle className="text-lg">
                  Assigned Frameworks &amp; Assessment Finalisation
                </CardTitle>
                <p className="text-xs text-muted-foreground">
                  Frameworks where you are assigned as primary Expert for
                  assessment review and finalisation ({STATUS_FINALIZED}:{" "}
                  {dashboardData?.metrics?.finalized || 0}).
                </p>
              </div>
            }
            right={
              <Button variant="link">
                <Link
                  to={ROUTES.assignedFrameworks.list}
                  className="flex items-center gap-1"
                >
                  View All
                  <Icon name="chevron-right" size="16px" />
                </Link>
              </Button>
            }
          >
            <CardContent className="p-0 -m-2">
              <Table className="w-full text-sm">
                <TableHeader>
                  <TableRow className="border-b border-border/60 bg-muted/40 text-left text-xs font-medium text-muted-foreground">
                    <TableHead className="px-5 py-3">Framework</TableHead>
                    <TableHead className="px-4 py-3">
                      Assessment Stage
                    </TableHead>
                    <TableHead className="px-4 py-3">Subscription</TableHead>
                    <TableHead className="px-4 py-3">
                      Assigned Auditor
                    </TableHead>
                    <TableHead className="px-4 py-3">Assigned At</TableHead>
                    <TableHead className="px-5 py-3 text-right">
                      Action
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>{renderAssignmentRows()}</TableBody>
              </Table>
            </CardContent>
          </CardWrapper>

          {/* Package Review Requests (Stage 5) */}
          <CardWrapper
            left={
              <div>
                <CardTitle className="text-lg">
                  Recent Package Review Requests
                </CardTitle>
                <p className="text-xs text-muted-foreground">
                  Deployment framework packages submitted by auditors for expert
                  review.
                </p>
              </div>
            }
            right={
              <Button variant="link">
                <Link
                  to={deploymentFrameworkRoutes.list}
                  className="flex items-center gap-1"
                >
                  View All
                  <Icon name="chevron-right" size="16px" />
                </Link>
              </Button>
            }
          >
            <CardContent className="p-0 -m-2">
              <Table className="w-full text-sm">
                <TableHeader>
                  <TableRow className="border-b border-border/60 bg-muted/40 text-left text-xs font-medium text-muted-foreground">
                    <TableHead className="px-5 py-3">
                      Deployment Framework
                    </TableHead>
                    <TableHead className="px-4 py-3">Package Version</TableHead>
                    <TableHead className="px-4 py-3">Review Status</TableHead>
                    <TableHead className="px-4 py-3">Health</TableHead>
                    <TableHead className="px-4 py-3">Requested By</TableHead>
                    <TableHead className="px-4 py-3">Requested At</TableHead>
                    <TableHead className="px-5 py-3 text-right">
                      Action
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>{renderTableBody()}</TableBody>
              </Table>
            </CardContent>
          </CardWrapper>

          <div className="flex flex-col gap-5">
            <CardWrapper left="Org Expert Workflow">
              <CardContent>
                <div className="flex flex-col md:flex-row gap-5 justify-between">
                  {WORKFLOW_STEPS.map(
                    ([iconName, title, text, tone], index) => (
                      <div
                        key={title}
                        className="flex-1 relative flex gap-3 md:block group"
                      >
                        <div
                          className={`relative z-10 flex h-12 w-12 shrink-0 items-center justify-center rounded ${tone}`}
                        >
                          <Icon name={iconName} size="24px" />
                        </div>
                        <div className="mt-0 md:mt-3 relative z-10">
                          <p className="text-sm font-semibold">{title}</p>
                          <p className="mt-1 text-xs leading-5 text-muted-foreground">
                            {text}
                          </p>
                        </div>
                        {index < 4 && (
                          <div
                            className="hidden md:block absolute top-6 h-0.5 bg-border/80"
                            style={{ left: "56px", width: "calc(100% - 44px)" }}
                          />
                        )}
                      </div>
                    )
                  )}
                </div>
              </CardContent>
            </CardWrapper>
          </div>
        </>
      )}
    </div>
  );
}
