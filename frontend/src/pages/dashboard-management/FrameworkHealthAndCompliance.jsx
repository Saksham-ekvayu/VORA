/* eslint-disable react/prop-types */

import { useDashboardAnalytics } from "./hooks/useDashboardAnalytics";

import { lazy } from "react";
import { Link, useNavigate } from "react-router-dom";
import useDeploymentFrameworkRoutes from "@/hooks/useDeploymentFrameworkRoutes";
import { ROUTES } from "@/routes/constants/route.constant";
import { cn } from "@/lib/utils";
import CardWrapper from "../../components/custom/CardWrapper";
import ProgressBar from "../../components/custom/ProgressBar";
import Icon from "@/components/custom/icon/Icon";
import { useDateFilter } from "./hooks/useDateFilter";
import { getFrameworkHealthConfig } from "@/utils/commonUtils";
import DashboardHeaderCard from "./components/DashboardHeaderCard";
import {
  getInternalAuditorDashboardAnalytics,
  getDeploymentComplianceAll,
} from "@/services/dashboardService";
import { formatDateOnly } from "@/utils/dateFormatter";
import { Skeleton } from "@/components/ui/skeleton";
import DashboardError from "./components/DashboardError";
import StatCard from "../../components/custom/StatCard";
import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "@/components/ui/table";
import LazyBoundary from "@/components/custom/LazyBoundary";

const DeploymentPointsPieChart = lazy(
  () => import("./components/charts/DeploymentPointsPieChart")
);
const DeploymentComplianceCharts = lazy(
  () => import("./components/charts/DeploymentComplianceCharts")
);
import PageTitle from "@/components/custom/PageTitle";
import useHeaderTitle from "@/hooks/useHeaderTitle";

// ─── Main Component ──────────────────────────────────────────────────────────

function useInternalAuditorDashboardData(
  startDate,
  endDate,
  statusFilter,
  frameworkFilter
) {
  const {
    dashboardData,
    loading: isLoading,
    error,
    refetch: fetchDashboardData,
  } = useDashboardAnalytics(
    "internal-auditor",
    async (params) => {
      const [res, insightsRes] = await Promise.all([
        getInternalAuditorDashboardAnalytics({
          startDate: params.startDate,
          endDate: params.endDate,
        }),
        getDeploymentComplianceAll(params),
      ]);

      if (res?.success === false || insightsRes?.success === false) {
        return {
          success: false,
          message:
            res?.message || insightsRes?.message || "Failed to fetch analytics",
        };
      }
      return {
        success: true,
        data: { ...res.data, ...insightsRes.data },
      };
    },
    { startDate, endDate, statusFilter, frameworkFilter },
    { fallbackMessage: "Failed to fetch analytics" }
  );

  return { dashboardData, isLoading, error, fetchDashboardData };
}

function EmptyState({ message = "No data available", icon = "inbox" }) {
  return (
    <div className="flex flex-col items-center justify-center h-full text-muted-foreground py-8 gap-2 text-center">
      <Icon name={icon} size="24px" className="opacity-50" />
      <span className="text-xs">{message}</span>
    </div>
  );
}

function DashboardStats({
  isLoading,
  dashboardData,
  datePreset,
  startDate,
  endDate,
  handleDateChange,
}) {
  const statCards = [
    {
      title: "Overall Protection",
      icon: "security",
      iconColor: "text-primary",
      navigation: ROUTES.compliance.overallProtection,
      value: `${dashboardData?.overallProtection || 0}%`,
      valueClass: "text-primary",
    },
    {
      title: "Critical Gaps",
      icon: "warning",
      iconColor: "text-destructive",
      iconBg: "bg-destructive/10",
      borderColor: "border-destructive/40",
      navigation: ROUTES.compliance.criticalGaps,
      value: dashboardData?.criticalGaps || 0,
      valueClass: "text-destructive",
    },
    {
      title: "Extra Controls",
      icon: "star",
      iconColor: "text-secondary",
      iconBg: "bg-secondary/10",
      borderColor: "border-secondary/40",
      navigation: ROUTES.compliance.extraControls,
      value: dashboardData?.extraControls || 0,
      valueClass: "text-secondary",
    },
  ];

  return (
    <DashboardHeaderCard
      left={
        <div className="flex flex-col gap-0.5">
          <span className="text-base font-semibold leading-tight">
            Audit &amp; Compliance Overview
          </span>
          <span className="text-xs font-normal text-muted-foreground">
            Real-time control coverage · Gap analysis · Framework adherence
          </span>
        </div>
      }
      datePreset={datePreset}
      startDate={startDate}
      endDate={endDate}
      onDateChange={handleDateChange}
    >
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {statCards.map((card) => (
          <StatCard key={card.title} {...card}>
            {isLoading || !dashboardData ? (
              <Skeleton className="h-10 w-24 mt-1" />
            ) : (
              <p
                className={`text-4xl font-bold ${card.valueClass} group-hover:opacity-80 transition-opacity`}
              >
                {card.value}
              </p>
            )}
          </StatCard>
        ))}
      </div>
    </DashboardHeaderCard>
  );
}

function FrameworkHealthCard({ isLoading, dashboardData }) {
  const deploymentFrameworkRoutes = useDeploymentFrameworkRoutes();

  return (
    <CardWrapper left="Framework Health" className="flex flex-col">
      <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-muted-foreground border-b border-border pb-1.5 shrink-0">
        <span>Framework</span>
        <span>IMPLEMENTED / TOTAL POINTS</span>
      </div>

      <div
        className="overflow-y-auto flex-1 pr-0.5"
        style={{ maxHeight: "220px" }}
      >
        {(isLoading || !dashboardData) &&
          Array.from({ length: 3 }).map((_, i) => (
            <div
              key={`health-skeleton-${i}`}
              className="flex items-center gap-3 w-full group py-1.5 border-b border-border last:border-0"
            >
              <Skeleton className="h-5 w-24 shrink-0" />
              <Skeleton className="h-4 flex-1 rounded" />
              <Skeleton className="h-4 w-8 shrink-0" />
            </div>
          ))}

        {!isLoading &&
          dashboardData?.frameworkHealth?.length > 0 &&
          dashboardData?.frameworkHealth?.map((fw) => (
            <Link
              to={deploymentFrameworkRoutes.packageAnalysis(fw.id, {
                "package-version": fw.packageVersion,
                tab: "gap-analysis",
                status: "implemented",
              })}
              key={
                fw.id || `${fw.name}-${fw.version}-${fw.packageVersion || ""}`
              }
              className="flex items-center gap-3 w-full group cursor-pointer py-1.5 border-b border-border last:border-0"
            >
              <span
                className={cn(
                  "text-[11px] font-semibold px-1 py-0.3 rounded text-white shrink-0 min-w-24 text-center group-hover:opacity-80 transition-opacity",
                  getFrameworkHealthConfig(fw.readiness).tagClass
                )}
              >
                {fw.version || fw.name} (v{fw.packageVersion})
              </span>
              <div className="flex-1">
                <ProgressBar
                  value={fw.readiness}
                  color={getFrameworkHealthConfig(fw.readiness).barColor}
                />
              </div>
              <span className="text-xs font-bold text-foreground w-9 text-right shrink-0 group-hover:text-primary transition-colors">
                {fw.readiness}%
              </span>
              <span className="text-xs ">
                ({fw.implemented_dps}/{fw.total_dps})
              </span>
            </Link>
          ))}

        {!isLoading &&
          dashboardData &&
          dashboardData?.frameworkHealth?.length <= 0 && (
            <EmptyState message="No framework data available" />
          )}
      </div>
    </CardWrapper>
  );
}

function DeploymentPointsCard({ isLoading, dashboardData, deploymentPieData }) {
  return (
    <CardWrapper left="Deployment Points" className="flex flex-col">
      <div
        className="flex-1 w-full flex flex-col"
        style={{ maxHeight: "250px" }}
      >
        {isLoading || !dashboardData ? (
          <div className="flex-1 flex items-center justify-center min-h-50">
            <Icon
              name="loader"
              size="24px"
              className="animate-spin text-primary"
            />
          </div>
        ) : (
          <LazyBoundary fallback={<Skeleton className="h-64 w-full" />}>
            <DeploymentPointsPieChart data={deploymentPieData} />
          </LazyBoundary>
        )}
      </div>
    </CardWrapper>
  );
}

function ActiveGapsCard({ isLoading, dashboardData, navigate }) {
  const deploymentFrameworkRoutes = useDeploymentFrameworkRoutes();

  return (
    <CardWrapper
      left="Active Gaps"
      right={
        <button
          type="button"
          onClick={() => void navigate(ROUTES.compliance.criticalGaps)}
          className="text-primary flex items-center gap-1 text-xs hover:underline cursor-pointer"
        >
          View All <Icon name="chevron-right" size="14px" />
        </button>
      }
    >
      <div
        className="flex-1 overflow-auto sidebar-scroll -m-2"
        style={{ maxHeight: "260px" }}
      >
        <Table className="w-full">
          <TableHeader className="sticky top-0 bg-card z-10 shadow-xs">
            <TableRow className="text-[10px] uppercase tracking-wide text-muted-foreground border-b border-border hover:bg-transparent">
              <TableHead className="w-12 text-center font-semibold p-2">
                SL.
              </TableHead>
              <TableHead className="font-semibold p-2">Framework</TableHead>
              <TableHead className="text-center font-semibold p-2">
                Ctrl No.
              </TableHead>
              <TableHead className="text-center font-semibold p-2">
                DPs
              </TableHead>
              <TableHead className="text-center font-semibold p-2">
                % Fail
              </TableHead>
              <TableHead className="text-right font-semibold p-2 pr-4">
                Date
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {(isLoading || !dashboardData) &&
              Array.from({ length: 5 }).map((_, i) => (
                <TableRow
                  key={`gaps-skeleton-${i}`}
                  className="border-b border-border"
                >
                  <TableCell className="p-2">
                    <Skeleton className="h-4 w-4 mx-auto" />
                  </TableCell>
                  <TableCell className="p-2">
                    <Skeleton className="h-4 w-24" />
                  </TableCell>
                  <TableCell className="p-2">
                    <Skeleton className="h-4 w-12 mx-auto" />
                  </TableCell>
                  <TableCell className="p-2">
                    <Skeleton className="h-4 w-8 mx-auto" />
                  </TableCell>
                  <TableCell className="p-2">
                    <Skeleton className="h-4 w-10 mx-auto" />
                  </TableCell>
                  <TableCell className="p-2">
                    <Skeleton className="h-4 w-16 ml-auto" />
                  </TableCell>
                </TableRow>
              ))}

            {!isLoading &&
              dashboardData?.activeGaps?.length > 0 &&
              dashboardData.activeGaps.map((gap, idx) => (
                <TableRow
                  key={`${gap.id}-${idx}`}
                  className="border-b border-border transition-colors hover:bg-accent/50 last:border-0"
                >
                  <TableCell className="text-xs text-muted-foreground text-center p-2">
                    {idx + 1}
                  </TableCell>
                  <TableCell className="p-2">
                    <Link
                      to={deploymentFrameworkRoutes.packageAnalysis(
                        gap.frameworkId,
                        {
                          "package-version": gap.packageVersion,
                          tab: "gap-analysis",
                        }
                      )}
                      className="text-xs font-semibold text-primary truncate hover:underline"
                    >
                      {gap.version || gap.framework}
                    </Link>
                  </TableCell>
                  <TableCell className="text-xs text-secondary font-semibold text-center p-2">
                    {gap.id}
                  </TableCell>
                  <TableCell className="text-center p-2">
                    <span className="text-xs text-foreground font-medium">
                      {gap.dps}
                    </span>
                  </TableCell>
                  <TableCell className="text-center p-2">
                    <span
                      className={`text-xs font-bold ${gap.trend === "up" ? "text-emerald-500" : "text-destructive"}`}
                    >
                      {gap.failing}%
                    </span>
                  </TableCell>
                  <TableCell className="text-xs text-right text-muted-foreground whitespace-nowrap p-2 pr-4">
                    {formatDateOnly(gap.lastNC)}
                  </TableCell>
                </TableRow>
              ))}
          </TableBody>
        </Table>

        {!isLoading &&
          dashboardData &&
          dashboardData?.activeGaps?.length <= 0 && (
            <div className="pt-4">
              <EmptyState message="No active gaps reported" />
            </div>
          )}
      </div>
    </CardWrapper>
  );
}

export default function FrameworkHealthAndCompliance() {
  useHeaderTitle("compliance-dashboard", "Framework Health & Compliance");
  const navigate = useNavigate();
  const { datePreset, startDate, endDate, handleDateChange } = useDateFilter();
  const { dashboardData, isLoading, error, fetchDashboardData } =
    useInternalAuditorDashboardData(startDate, endDate);

  // Generate colors for pie chart
  const CHART_COLORS = [
    "#0ea5e9", // sky-500
    "#10b981", // emerald-500
    "#f59e0b", // amber-500
    "#8b5cf6", // violet-500
    "#ec4899", // pink-500
    "#14b8a6", // teal-500
    "#f43f5e", // rose-500
    "#3b82f6", // blue-500
  ];

  const deploymentPieData =
    dashboardData?.deploymentPoints?.map((dp, idx) => ({
      name: `${dp.version || dp.name} (v${dp.packageVersion})`,
      value: dp.count,
      color: CHART_COLORS[idx % CHART_COLORS.length],
      id: dp.id,
      packageVersion: dp.packageVersion,
    })) || [];

  return (
    <div className="space-y-3 mt-2">
      <PageTitle title="Framework Health & Compliance Dashboard" />
      {error ? (
        <DashboardError
          error={error}
          onRetry={() => fetchDashboardData({ startDate, endDate })}
        />
      ) : (
        <>
          <DashboardStats
            isLoading={isLoading}
            dashboardData={dashboardData}
            datePreset={datePreset}
            startDate={startDate}
            endDate={endDate}
            handleDateChange={handleDateChange}
          />

          {/* ── Row 2: Framework Health | Active Gaps | Live Audit ────────────── */}
          <div className="grid xl:grid-cols-3 gap-3 items-stretch">
            {/* Framework Health */}
            <FrameworkHealthCard
              isLoading={isLoading}
              dashboardData={dashboardData}
            />

            {/* Deployment Points */}
            <DeploymentPointsCard
              isLoading={isLoading}
              dashboardData={dashboardData}
              deploymentPieData={deploymentPieData}
            />

            {/* Active Gaps */}
            <ActiveGapsCard
              isLoading={isLoading}
              dashboardData={dashboardData}
              navigate={navigate}
            />

            <div className="xl:col-span-3">
              <LazyBoundary fallback={<Skeleton className="h-64 w-full" />}>
                <DeploymentComplianceCharts
                  showLink={true}
                  startDate={startDate}
                  endDate={endDate}
                />
              </LazyBoundary>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
