/* eslint-disable react/prop-types */

import { lazy } from "react";
import { useDashboardAnalytics } from "./hooks/useDashboardAnalytics";

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import Icon from "@/components/custom/icon/Icon";
import { Link } from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { cn } from "@/lib/utils";
import { useDateFilter } from "./hooks/useDateFilter";
import { getExpertDashboardAnalytics } from "@/services/dashboardService";
import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";
import DashboardError from "./components/DashboardError";
import DashboardHeaderCard from "./components/DashboardHeaderCard";
import StatCard from "../../components/custom/StatCard";
import CardWrapper from "../../components/custom/CardWrapper";
import CustomBadge from "@/components/custom/CustomBadge";
import LazyBoundary from "@/components/custom/LazyBoundary";
import { Skeleton } from "@/components/ui/skeleton";

const UploadTrendChart = lazy(
  () => import("./components/charts/UploadTrendChart")
);
import {
  ROLE_GLOBAL_EXPERT,
  STATUS_APPROVED,
  STATUS_PENDING,
  STATUS_REJECTED,
  STATUS_REVOKED,
  getAccessStatusFilterLabel,
} from "@/utils/commonUtils";
import { useAuth } from "@/context/authContext/useAuth";
import PageTitle from "@/components/custom/PageTitle";

const ACCESS_STATUS_META = {
  [STATUS_APPROVED]: { color: "#0f9f93" },
  [STATUS_PENDING]: { color: "#eab308" },
  [STATUS_REJECTED]: { color: "#ff5a45" },
  [STATUS_REVOKED]: { color: "#2f80ed" },
};

function buildStats(stats) {
  return [
    {
      title: "Framework Categories",
      value: stats.totalCategories || 0,
      description: "Approved, pending, rejected and revoked",
      actionPath: ROUTES.frameworks.categories,
      icon: "lock",
      iconColor: "text-teal-500",
      iconBg: "bg-teal-500/10",
      borderColor: "border-teal-500/40",
    },
    {
      title: "Framework Uploads",
      value: stats.totalUploads || 0,
      description: "Submitted in the selected date range",
      actionPath: ROUTES.frameworks.list,
      icon: "upload",
      iconColor: "text-violet-500",
      iconBg: "bg-violet-500/10",
      borderColor: "border-violet-500/40",
    },
    {
      title: "Framework Approval Progress",
      value: `${stats.approvalProgress || 0}%`,
      description: `${stats.approvedUploads || 0} approved out of ${
        stats.totalUploads || 0
      } uploaded frameworks`,
      actionPath: ROUTES.frameworks.approved(),
      icon: "award",
      iconColor: "text-orange-500",
      iconBg: "bg-orange-500/10",
      borderColor: "border-orange-500/40",
    },
  ];
}

function formatPercentage(value, total) {
  if (!total) return "0.0%";
  return `${((value / total) * 100).toFixed(1)}%`;
}

function buildAccessStatusChartData(accessStatus = {}) {
  const total = Object.keys(ACCESS_STATUS_META).reduce(
    (sum, status) => sum + (accessStatus[status] || 0),
    0
  );

  return Object.entries(ACCESS_STATUS_META).map(([status, meta]) => {
    const value = accessStatus[status] || 0;

    return {
      status,
      name: getAccessStatusFilterLabel(status),
      color: meta.color,
      value,
      percentage: formatPercentage(value, total),
    };
  });
}

function renderPieLabel({ cx, cy, midAngle, outerRadius, value, payload }) {
  if (!value) return null;

  const percentage = payload?.percentage || "0.0%";
  const radius = outerRadius * 0.72;
  const radians = (Math.PI / 180) * -midAngle;
  const x = cx + radius * Math.cos(radians);
  const y = cy + radius * Math.sin(radians);

  return (
    <text
      dominantBaseline="central"
      fill="#ffffff"
      fontSize={14}
      fontWeight={700}
      textAnchor="middle"
      x={x}
      y={y}
    >
      <tspan x={x} dy="-0.35em">
        {value}
      </tspan>
      <tspan x={x} dy="1.25em" fontSize={11}>
        ({percentage})
      </tspan>
    </text>
  );
}

function AccessStatusChart({ data, total }) {
  return (
    <div className="grid gap-5 lg:grid-cols-[240px_1fr]">
      <div className="relative h-56">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="value"
              innerRadius={52}
              label={renderPieLabel}
              labelLine={false}
              outerRadius={104}
              paddingAngle={0}
            >
              {data.map((entry) => (
                <Cell key={entry.name} fill={entry.color || "#94a3b8"} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={{
                borderRadius: 6,
                backgroundColor: "var(--color-card)",
                borderColor: "var(--color-border)",
                color: "var(--color-card-foreground)",
                fontSize: 12,
              }}
              wrapperStyle={{ zIndex: 20 }}
            />
          </PieChart>
        </ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 z-0 flex items-center justify-center">
          <div className="text-center">
            <p className="text-2xl font-bold leading-none text-foreground">
              {total}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">Total</p>
          </div>
        </div>
      </div>
      <StatusLegend data={data} />
    </div>
  );
}

function StatusLegend({ data }) {
  return (
    <div className="overflow-hidden rounded border border-border bg-card">
      {data.map((item) => (
        <div
          key={item.name}
          className="grid grid-cols-[1fr_48px_64px] items-center gap-4 border-b border-border px-4 py-4 last:border-b-0"
        >
          <div className="flex items-center gap-3">
            <span
              className="size-3 rounded"
              style={{ backgroundColor: item.color || "#94a3b8" }}
            />
            <Link
              to={ROUTES.frameworks.categoriesByAccessStatus(
                item.name.toLowerCase()
              )}
              className="text-sm font-medium hover:underline"
              style={{ color: item.color || "#64748b" }}
            >
              {item.name}
            </Link>
          </div>
          <span
            className="text-right text-sm font-semibold"
            style={{ color: item.color || "#64748b" }}
          >
            {item.value}
          </span>
          <span
            className="text-right text-sm font-semibold"
            style={{ color: item.color || "#64748b" }}
          >
            {item.percentage}
          </span>
        </div>
      ))}
    </div>
  );
}

function UploadsTable({ rows }) {
  if (!rows.length) {
    return (
      <div className="px-4 py-10 text-center text-sm text-muted-foreground">
        No recent framework uploads found.
      </div>
    );
  }

  return (
    <Table className="table-fixed">
      <TableHeader className="bg-muted/60">
        <TableRow>
          <TableHead className="w-[34%] overflow-hidden text-foreground">
            Framework Name
          </TableHead>
          <TableHead className="w-[16%] overflow-hidden text-foreground">
            Version
          </TableHead>
          <TableHead className="w-[18%] overflow-hidden text-foreground">
            Uploaded By
          </TableHead>
          <TableHead className="w-[17%] overflow-hidden text-foreground">
            Upload Date
          </TableHead>
          <TableHead className="w-[15%] overflow-hidden text-foreground">
            Status
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((row, index) => (
          <TableRow
            key={row.id || `${row.frameworkVersion}-${row.date}-${index}`}
            className="text-xs"
          >
            <TableCell className="min-w-0 overflow-hidden font-medium text-foreground">
              <Link
                to={ROUTES.frameworks.details(row.id)}
                className="block truncate"
                title={row.frameworkName}
              >
                {row.frameworkName}
              </Link>
            </TableCell>
            <TableCell className="overflow-hidden">
              {/* <CodeBadge code={row.frameworkVersion} /> */}
              <CustomBadge
                status={row.frameworkVersion}
                size="sm"
                showDot={false}
              />
            </TableCell>
            <TableCell className="min-w-0 overflow-hidden text-muted-foreground">
              <span className="block truncate" title={row.uploadedBy}>
                {row.uploadedBy}
              </span>
            </TableCell>
            <TableCell className="overflow-hidden text-muted-foreground">
              {row.date}
            </TableCell>
            <TableCell className="overflow-hidden">
              <CustomBadge status={row.status} size="sm" />
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

function ApprovedFrameworksTable({ rows }) {
  if (!rows.length) {
    return (
      <div className="px-4 py-10 text-center text-sm text-muted-foreground">
        No approved frameworks found.
      </div>
    );
  }

  return (
    <Table className="table-fixed">
      <TableHeader className="bg-muted/60">
        <TableRow>
          <TableHead className="w-[34%] overflow-hidden text-foreground">
            Framework Name
          </TableHead>
          <TableHead className="w-[16%] overflow-hidden text-foreground">
            Version
          </TableHead>
          <TableHead className="w-[18%] overflow-hidden text-foreground">
            Approved By
          </TableHead>
          <TableHead className="w-[17%] overflow-hidden text-foreground">
            Approval Date
          </TableHead>
          <TableHead className="w-[15%] overflow-hidden text-foreground">
            Status
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((row, index) => (
          <TableRow
            key={row.id || `${row.frameworkVersion}-${row.date}-${index}`}
            className="text-xs"
          >
            <TableCell className="min-w-0 overflow-hidden font-medium text-foreground">
              <Link
                to={ROUTES.frameworks.details(row.id)}
                className="block truncate"
                title={row.frameworkName}
              >
                {row.frameworkName}
              </Link>
            </TableCell>
            <TableCell className="overflow-hidden">
              {/* <CodeBadge code={row.frameworkVersion} /> */}
              <CustomBadge
                status={row.frameworkVersion}
                size="sm"
                showDot={false}
              />
            </TableCell>
            <TableCell className="min-w-0 overflow-hidden text-muted-foreground">
              <span className="block truncate" title={row.approvedBy}>
                {row.approvedBy}
              </span>
            </TableCell>
            <TableCell className="overflow-hidden text-muted-foreground">
              {row.date}
            </TableCell>
            <TableCell className="overflow-hidden">
              <CustomBadge status={row.status} size="sm" />
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

export default function GlobalExpertDashboard() {
  const { user } = useAuth();
  const { datePreset, startDate, endDate, handleDateChange } = useDateFilter();
  const {
    dashboardData,
    loading,
    error: loadError,
    refetch: fetchDashboardData,
  } = useDashboardAnalytics(
    ROLE_GLOBAL_EXPERT,
    getExpertDashboardAnalytics,
    { startDate, endDate },
    { fallbackMessage: "Failed to load expert dashboard data" }
  );

  if (loading) {
    return <LoadingSpinner className="min-h-[calc(100vh-100px)]" />;
  }

  if (loadError || !dashboardData) {
    return (
      <DashboardError
        error={loadError}
        onRetry={() => {
          void fetchDashboardData();
        }}
      />
    );
  }

  const accessStatus = buildAccessStatusChartData(dashboardData.accessStatus);
  const statCards = buildStats(dashboardData.stats);
  const accessTotal = accessStatus.reduce(
    (sum, item) => sum + (item.value || 0),
    0
  );

  return (
    <div className="space-y-2 mt-2">
      <PageTitle title="Global Extert Dashboard" />
      <DashboardHeaderCard
        user={user}
        datePreset={datePreset}
        startDate={startDate}
        endDate={endDate}
        onDateChange={handleDateChange}
      >
        <div className="grid grid-cols-3 gap-3">
          {statCards.map((stat) => (
            <StatCard
              key={stat.title}
              title={stat.title}
              icon={stat.icon}
              iconColor={stat.iconColor}
              iconBg={stat.iconBg}
              borderColor={stat.borderColor}
              navigation={stat.actionPath}
            >
              <div className="flex flex-col gap-1.5 pt-1">
                <p
                  className={cn(
                    "text-3xl font-bold leading-none",
                    stat.iconColor
                  )}
                >
                  {stat.value}
                </p>
                <p className="text-sm text-muted-foreground">
                  {stat.description}
                </p>
              </div>
            </StatCard>
          ))}
        </div>
      </DashboardHeaderCard>

      <div className="grid gap-2 xl:grid-cols-2">
        <CardWrapper
          left="Framework Upload Trend"
          className="flex flex-col"
          right={
            <Link
              to={ROUTES.frameworks.list}
              className="text-primary cursor-pointer flex items-center gap-1"
            >
              <span className="text-xs font-semibold hover:underline">
                View Full Analytics
              </span>
              <Icon name="external-link" size="12px" />
            </Link>
          }
        >
          <LazyBoundary fallback={<Skeleton className="h-64 w-full" />}>
            <UploadTrendChart data={dashboardData.uploadTrend || []} />
          </LazyBoundary>
        </CardWrapper>

        <CardWrapper
          left="Framework Category Access Status"
          className="flex flex-col"
          right={
            <Link
              to={ROUTES.frameworks.categories}
              className="text-primary cursor-pointer flex items-center gap-1"
            >
              <span className="text-xs font-semibold hover:underline">
                View Status Details
              </span>
              <Icon name="external-link" size="12px" />
            </Link>
          }
        >
          <AccessStatusChart data={accessStatus} total={accessTotal} />
        </CardWrapper>
      </div>

      <div className="grid gap-2 xl:grid-cols-2">
        <CardWrapper
          left="Recent Framework Uploads"
          className="flex flex-col"
          right={
            <Link
              to={ROUTES.frameworks.list}
              className="text-primary cursor-pointer flex items-center gap-1"
            >
              <span className="text-xs font-semibold hover:underline">
                View All Uploads
              </span>
              <Icon name="external-link" size="12px" />
            </Link>
          }
        >
          <div className="-m-2">
            <UploadsTable rows={dashboardData.recentUploads || []} />
          </div>
        </CardWrapper>

        <CardWrapper
          left="Recently Approved Frameworks"
          className="flex flex-col"
          right={
            <Link
              to={ROUTES.frameworks.approved()}
              className="text-primary cursor-pointer flex items-center gap-1"
            >
              <span className="text-xs font-semibold hover:underline">
                View All Approved Frameworks
              </span>
              <Icon name="external-link" size="12px" />
            </Link>
          }
        >
          <div className="-m-2">
            <ApprovedFrameworksTable
              rows={dashboardData.approvedFrameworks || []}
            />
          </div>
        </CardWrapper>
      </div>
    </div>
  );
}
