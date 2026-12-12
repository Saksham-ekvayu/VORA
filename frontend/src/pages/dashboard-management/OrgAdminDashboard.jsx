/* eslint-disable react/prop-types */

import { lazy, useState } from "react";
import { useDashboardAnalytics } from "./hooks/useDashboardAnalytics";

import { Link } from "react-router-dom";
import useDeploymentFrameworkRoutes from "@/hooks/useDeploymentFrameworkRoutes";
import { ROUTES } from "@/routes/constants/route.constant";
import { cn } from "@/lib/utils";
import CardWrapper from "../../components/custom/CardWrapper";
import DashboardHeaderCard from "./components/DashboardHeaderCard";
import { useDateFilter } from "./hooks/useDateFilter";
import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";
import DashboardError from "./components/DashboardError";
import Icon from "@/components/custom/icon/Icon";
import { useAuth } from "@/context/authContext/useAuth";
import {
  ROLE_ORG_ADMIN,
  STATUS_ASSIGNED,
  STATUS_FINALIZED,
} from "@/utils/commonUtils";
import {
  formatDateWithMonthName,
  formatDateWithMonthNameAndTime,
} from "@/utils/dateFormatter";
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from "recharts";
import LazyBoundary from "@/components/custom/LazyBoundary";
import { Skeleton } from "@/components/ui/skeleton";

const UserRegistrationChart = lazy(
  () =>
    import("@/pages/dashboard-management/components/charts/UserRegistrationChart")
);
import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "@/components/ui/table";
import CustomBadge from "@/components/custom/CustomBadge";
import UserAvatar from "@/components/custom/UserAvatar";
import { getOrganizationAdminDashboardAnalytics } from "@/services/dashboardService";

// ─── Chart colours ────────────────────────────────────────────────────────────
const FW_COLORS = ["#0f9f93", "#8b5cf6", "#3b82f6", "#f97316", "#ec4899"];

import StatCard from "../../components/custom/StatCard";
import PageTitle from "@/components/custom/PageTitle";

// Custom tooltip: framework name + Assigned on / Deployed on / Status
const CustomTooltip = ({ active, payload, data }) => {
  if (!active || !payload?.length) return null;
  const item = payload[0].payload;
  return (
    <div className="bg-background rounded px-4 py-3 shadow-2xl border border-border min-w-50">
      <div className="flex items-center gap-2 mb-2 pb-2 border-b border-border">
        <span
          className="w-2.5 h-2.5 rounded shrink-0"
          style={{
            backgroundColor: FW_COLORS[data.indexOf(item) % FW_COLORS.length],
          }}
        />
        <p className="text-sm font-bold text-foreground">{item.version}</p>
      </div>
      <div className="space-y-1.5">
        <div className="flex items-center justify-between gap-6">
          <span className="text-xs text-muted-foreground">Assigned on</span>
          <span className="text-xs font-semibold text-foreground">
            {formatDateWithMonthName(item.assignedOn)}
          </span>
        </div>
        <div className="flex items-center justify-between gap-6">
          <span className="text-xs text-muted-foreground">Deployed on</span>
          <span className="text-xs font-semibold text-foreground">
            {formatDateWithMonthName(item.deployedOn)}
          </span>
        </div>
      </div>
    </div>
  );
};

// ─── Deployed Frameworks Donut Chart ─────────────────────────────────────────

function DeployedFrameworksChart({ data = [] }) {
  const [activeIndex, setActiveIndex] = useState(null);

  if (!data.length) {
    return (
      <div className="flex h-60 w-full flex-col items-center justify-center gap-2 text-center">
        <div className="flex h-12 w-12 items-center justify-center rounded bg-muted/60 text-muted-foreground/70">
          <Icon name="security" size="24px" />
        </div>
        <p className="text-sm font-medium text-foreground">
          No Framework Assignments
        </p>
        <p className="text-xs text-muted-foreground max-w-xs">
          Assigned frameworks will appear here once configured for your
          organization.
        </p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-2 gap-4 items-center w-full max-w-xl mx-auto">
      {/* Donut chart — left column */}
      <div
        className="relative shrink-0 mx-auto"
        style={{ width: 220, height: 220 }}
      >
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="count"
              nameKey="name"
              cx="50%"
              cy="50%"
              innerRadius={62}
              outerRadius={98}
              paddingAngle={2}
              minAngle={2}
              activeIndex={activeIndex}
              onMouseEnter={(_, index) => setActiveIndex(index)}
              onMouseLeave={() => setActiveIndex(null)}
              isAnimationActive={false}
              stroke="#fff"
              strokeWidth={2}
            >
              {data.map((entry, i) => (
                <Cell
                  key={`${entry.name}-${i}`}
                  fill={FW_COLORS[i % FW_COLORS.length]}
                />
              ))}
            </Pie>

            <Tooltip
              content={<CustomTooltip data={data} />}
              wrapperStyle={{ zIndex: 1000 }}
            />
          </PieChart>
        </ResponsiveContainer>

        {/* Centre */}
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
          <div className="text-center">
            <p className="text-2xl font-bold leading-none text-foreground">
              {data.length}
            </p>
            <p className="text-[10px] text-muted-foreground mt-0.5">
              frameworks
            </p>
          </div>
        </div>
      </div>

      {/* Legend — right column */}
      <div className="flex flex-col justify-center gap-2.5 min-w-0 pl-4">
        {data.map((entry, i) => (
          <div
            key={`${entry.name}-${entry.version}-${i}`}
            className="flex items-center gap-2 cursor-default"
          >
            <span
              className="w-2.5 h-2.5 rounded shrink-0"
              style={{ backgroundColor: FW_COLORS[i % FW_COLORS.length] }}
            />
            <span
              className={cn(
                "text-xs transition-colors",
                activeIndex === i
                  ? "text-foreground font-semibold"
                  : "text-muted-foreground"
              )}
            >
              {entry.name} {entry.version ? `(${entry.version})` : ""}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

// ─── Framework Assignments Table ────────────────────────────────────────────────
function FrameworkAssignmentsTable({ rows = [] }) {
  if (!rows.length) {
    return (
      <div className="flex h-60 w-full flex-col items-center justify-center gap-2 text-center">
        <div className="flex h-12 w-12 items-center justify-center rounded bg-muted/60 text-muted-foreground/70">
          <Icon name="assignment" size="24px" />
        </div>
        <p className="text-sm font-medium text-foreground">
          No Framework Assignments
        </p>
        <p className="text-xs text-muted-foreground max-w-xs">
          No assignments found for this period. Newly assigned frameworks will
          be listed here.
        </p>
      </div>
    );
  }
  return (
    <Table>
      <TableHeader>
        <TableRow className="bg-muted/80">
          <TableHead className="text-[10px] uppercase tracking-wide">
            Framework
          </TableHead>
          <TableHead className="text-[10px] uppercase tracking-wide text-right">
            Version
          </TableHead>
          <TableHead className="text-[10px] uppercase tracking-wide text-right">
            Assignment On
          </TableHead>
          <TableHead className="text-[10px] uppercase tracking-wide text-right">
            Status
          </TableHead>
          <TableHead className="text-[10px] uppercase tracking-wide text-right">
            Finalisation
          </TableHead>
          <TableHead className="text-[10px] uppercase tracking-wide text-right">
            Action
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.slice(0, 6).map((fw, idx) => (
          <TableRow key={fw.id || `${fw.name}-${fw.version || ""}-${idx}`}>
            <TableCell>
              <div className="flex items-center gap-2 min-w-0">
                <span className="text-xs font-medium text-foreground truncate inline-block">
                  {fw.name}
                </span>
              </div>
            </TableCell>
            <TableCell className="text-xs text-muted-foreground text-right">
              {fw.version}
            </TableCell>
            <TableCell className="text-xs text-muted-foreground text-right whitespace-nowrap">
              {fw.assignedAt ? formatDateWithMonthName(fw.assignedAt) : "—"}
            </TableCell>
            <TableCell
              className={cn(
                "text-xs font-semibold capitalize text-right",
                fw.assignmentStatus === STATUS_ASSIGNED
                  ? "text-teal-500"
                  : "text-muted-foreground"
              )}
            >
              {fw.assignmentStatus}
            </TableCell>
            <TableCell
              className={cn(
                "text-xs font-semibold capitalize text-right",
                fw.finalizationStatus === STATUS_FINALIZED
                  ? "text-blue-500"
                  : "text-amber-500"
              )}
            >
              {fw.finalizationStatus}
            </TableCell>
            <TableCell className="text-right">
              {fw.id ? (
                <Link
                  to={ROUTES.assignedFrameworks.details(fw.id)}
                  className="text-xs text-primary font-medium inline-flex items-center justify-end gap-0.5 hover:underline whitespace-nowrap"
                >
                  View
                </Link>
              ) : (
                <span className="text-right text-xs text-muted-foreground">
                  —
                </span>
              )}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

// ─── Main Component ───────────────────────────────────────────────────────────
export default function OrgAdminDashboard() {
  const { user } = useAuth();
  const deploymentFrameworkRoutes = useDeploymentFrameworkRoutes();
  const { datePreset, startDate, endDate, handleDateChange } = useDateFilter();

  const {
    dashboardData,
    loading,
    error: loadError,
    refetch: fetchDashboardData,
  } = useDashboardAnalytics(
    ROLE_ORG_ADMIN,
    getOrganizationAdminDashboardAnalytics,
    { startDate, endDate },
    { fallbackMessage: "Failed to load dashboard data" }
  );

  const {
    stats = {},
    charts = {},
    recentCreatedUsers = [],
    deployedFrameworks = [],
    assignedFrameworks = [],
  } = dashboardData || {};

  if (loading) return <LoadingSpinner className="min-h-[70vh]" />;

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

  return (
    <div className="space-y-3 my-2">
      <PageTitle title="Org Admin Dashboard" />

      {/* ── Row 1: Top stat cards ──────────────────────────────────────── */}
      <DashboardHeaderCard
        user={user}
        datePreset={datePreset}
        startDate={startDate}
        endDate={endDate}
        onDateChange={handleDateChange}
      >
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          <StatCard
            title="Total Profiles"
            icon="users"
            iconColor="text-primary"
            iconBg="bg-primary/10"
            borderColor="border-primary/40"
            navigation={ROUTES.profiles.list}
          >
            <div className="text-2xl font-bold text-primary">
              {stats.totalProfiles || 0}
            </div>
          </StatCard>
          <StatCard
            title="Framework Assignments"
            icon="assignment"
            iconColor="text-violet-500"
            iconBg="bg-violet-500/10"
            borderColor="border-violet-500/40"
            navigation={ROUTES.assignedFrameworks.list}
          >
            <div className="text-2xl font-bold text-violet-500">
              {stats.assignedFrameworks ?? stats.totalAssignedFrameworks ?? 0}
            </div>
          </StatCard>
          <StatCard
            title="Deployment Frameworks"
            icon="upload"
            iconColor="text-blue-500"
            iconBg="bg-blue-500/10"
            borderColor="border-blue-500/40"
            navigation={deploymentFrameworkRoutes.list}
          >
            <div className="text-2xl font-bold text-blue-500">
              {stats.deploymentFrameworks ??
                stats.totalDeploymentFrameworks ??
                0}
            </div>
          </StatCard>
        </div>
      </DashboardHeaderCard>

      {/* ── Row 2: Recent Profiles & User Creation Timeline ─────── */}
      <div className="grid xl:grid-cols-2 gap-3 items-stretch">
        {/* Recent Users */}
        <CardWrapper
          left="Recently Created Profiles"
          right={
            <Link
              to={ROUTES.profile.list}
              className="text-primary cursor-pointer flex items-center gap-1 text-xs font-semibold hover:underline"
            >
              View All <Icon name="chevron-right" size="14px" />
            </Link>
          }
          className="flex flex-col"
        >
          <div className="space-y-1.5 flex-1 flex flex-col -m-2">
            {recentCreatedUsers.length === 0 ? (
              <div className="flex-1 flex flex-col items-center justify-center py-8">
                <Icon
                  name="users"
                  size="48px"
                  className="text-muted-foreground mb-4 mx-auto"
                />
                <p className="text-muted-foreground text-center">
                  No recent users
                </p>
              </div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow className="bg-muted/80">
                    <TableHead className="w-12"></TableHead>
                    <TableHead>Name</TableHead>
                    <TableHead>Email</TableHead>
                    <TableHead>Role</TableHead>
                    <TableHead className="text-right">Created At</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {recentCreatedUsers.map((u) => (
                    <TableRow key={u.id}>
                      <TableCell>
                        <UserAvatar user={u} size="xs" />
                      </TableCell>
                      <TableCell>
                        <Link
                          to={ROUTES.profile.details(u.id)}
                          className="hover:underline text-xs"
                        >
                          {u.name}
                        </Link>
                      </TableCell>
                      <TableCell>
                        <Link
                          to={ROUTES.profile.details(u.id)}
                          className="hover:underline text-xs"
                        >
                          {u.email}
                        </Link>
                      </TableCell>
                      <TableCell>
                        <CustomBadge size="xs" role={u.role} />
                      </TableCell>
                      <TableCell className="text-right text-xs whitespace-nowrap">
                        {formatDateWithMonthNameAndTime(u.createdAt)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </div>
        </CardWrapper>

        {/* User Creation Chart */}
        <CardWrapper
          left="Profile Registration Trends"
          className="flex flex-col"
        >
          <LazyBoundary fallback={<Skeleton className="h-64 w-full" />}>
            <UserRegistrationChart data={charts.userCreation} />
          </LazyBoundary>
        </CardWrapper>
      </div>

      {/* ── Row 3: Framework Assignments Pie & Table ─────── */}
      <div className="grid xl:grid-cols-5 gap-3 items-stretch">
        {/* Framework Timeline Chart */}
        <CardWrapper
          left="Framework Assignments"
          right={
            <div className="flex items-center gap-2">
              <Link
                to={ROUTES.assignedFrameworks.list}
                className="text-primary text-xs flex items-center gap-1 font-semibold hover:underline"
              >
                View all <Icon name="chevron-right" size="13px" />
              </Link>
            </div>
          }
          className="flex flex-col xl:col-span-2"
        >
          {deployedFrameworks.length > 0 && (
            <p className="text-[11px] text-muted-foreground mb-2 text-center">
              Hover a slice to see assignment details
            </p>
          )}
          <DeployedFrameworksChart data={deployedFrameworks} />
        </CardWrapper>

        {/* Framework Assignments Table */}
        <CardWrapper
          left="Framework Assignments Overview"
          right={
            <Link
              to={ROUTES.assignedFrameworks.list}
              className="text-primary flex items-center gap-1 text-xs font-semibold hover:underline"
            >
              View all <Icon name="chevron-right" size="14px" />
            </Link>
          }
          className="flex flex-col xl:col-span-3"
        >
          <div className="-m-2">
            <FrameworkAssignmentsTable rows={assignedFrameworks} />
          </div>
        </CardWrapper>
      </div>
    </div>
  );
}
