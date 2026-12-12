/* eslint-disable react/prop-types */

import { lazy } from "react";
import { useDashboardAnalytics } from "./hooks/useDashboardAnalytics";

import CardWrapper from "../../components/custom/CardWrapper";
import StatCard from "../../components/custom/StatCard";
import LazyBoundary from "@/components/custom/LazyBoundary";

const UserRegistrationChart = lazy(
  () =>
    import("@/pages/dashboard-management/components/charts/UserRegistrationChart")
);
import Icon from "@/components/custom/icon/Icon";
import { getAdminDashboardAnalytics } from "@/services/dashboardService";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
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
import { useAuth } from "@/context/authContext/useAuth";
import { ROLE_GLOBAL_EXPERT } from "@/utils/commonUtils";
import { Skeleton } from "@/components/ui/skeleton";
import { useDateFilter } from "./hooks/useDateFilter";
import CustomBadge from "@/components/custom/CustomBadge";
import UserAvatar from "@/components/custom/UserAvatar";
import DashboardError from "./components/DashboardError";
import DashboardHeaderCard from "./components/DashboardHeaderCard";
import PageTitle from "@/components/custom/PageTitle";

export default function SuperAdminDashboard() {
  const { user } = useAuth();
  const { datePreset, startDate, endDate, handleDateChange } = useDateFilter();

  const {
    dashboardData,
    loading,
    error: loadError,
    refetch: fetchDashboardData,
  } = useDashboardAnalytics(
    "super-admin",
    getAdminDashboardAnalytics,
    { startDate, endDate },
    { fallbackMessage: "Failed to load dashboard data" }
  );

  if (loadError && !dashboardData) {
    return (
      <DashboardError
        error={loadError}
        onRetry={() => {
          void fetchDashboardData();
        }}
      />
    );
  }

  const {
    stats = {},
    charts = {},
    recentCreatedUsers = [],
  } = dashboardData || {};

  const metrics = [
    {
      label: "TOTAL EXPERTS",
      value: stats?.usersByRole?.[ROLE_GLOBAL_EXPERT] || 0,
      iconColor: "text-blue-500",
      iconBg: "bg-blue-500/10",
      borderColor: "border-blue-500/40",
      icon: "user-check",
      path: ROUTES.profile.byRole(ROLE_GLOBAL_EXPERT),
    },
    {
      label: "TOTAL EXPERT-FRAMEWORK ACCESS",
      value: stats.totalApprovedFrameworkAccess || 0,
      iconColor: "text-emerald-500",
      iconBg: "bg-emerald-500/10",
      borderColor: "border-emerald-500/40",
      icon: "vpn-key",
      path: ROUTES.frameworks.categoryAccess,
    },
    {
      label: "TOTAL ORGANIZATIONS",
      value: stats.totalOrganizations || 0,
      iconColor: "text-indigo-500",
      iconBg: "bg-indigo-500/10",
      borderColor: "border-indigo-500/40",
      icon: "building",
      path: ROUTES.organizations.list,
    },
    {
      label: "TOTAL ORGANIZATION-FRAMEWORK ASSIGNMENTS",
      value: stats.totalAssignedFrameworks || 0,
      iconColor: "text-amber-500",
      iconBg: "bg-amber-500/10",
      borderColor: "border-amber-500/40",
      icon: "assignment",
      path: ROUTES.frameworks.assignments,
    },
    {
      label: "TOTAL FRAMEWORK CATEGORIES",
      value: stats.totalFrameworkCategories || 0,
      iconColor: "text-orange-500",
      iconBg: "bg-orange-500/10",
      borderColor: "border-orange-500/40",
      icon: "category",
      path: ROUTES.frameworks.categories,
    },
    {
      label: "TOTAL FRAMEWORKS",
      value: stats.totalFrameworks || 0,
      iconColor: "text-purple-500",
      iconBg: "bg-purple-500/10",
      borderColor: "border-purple-500/40",
      icon: "security",
      path: ROUTES.frameworks.list,
    },
  ];

  const renderUsersContent = () => {
    if (loading || !dashboardData) {
      return (
        <div className="p-4 space-y-4">
          {Array.from({ length: 5 }).map((_, i) => (
            <div
              key={`superadmin-user-skeleton-${i}`}
              className="flex items-center gap-4"
            >
              <Skeleton className="h-8 w-8 rounded" />
              <Skeleton className="h-4 w-32" />
              <Skeleton className="h-4 w-40" />
              <Skeleton className="h-5 w-16" />
              <Skeleton className="h-4 w-24 ml-auto" />
            </div>
          ))}
        </div>
      );
    }

    if (recentCreatedUsers.length === 0) {
      return (
        <div className="flex-1 flex flex-col items-center justify-center py-8">
          <Icon
            name="users"
            size="48px"
            className="text-muted-foreground mb-4 mx-auto"
          />
          <p className="text-muted-foreground text-center">No recent users</p>
        </div>
      );
    }

    return (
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
          {recentCreatedUsers.map((user) => (
            <TableRow key={user.id}>
              <TableCell>
                <UserAvatar user={user} />
              </TableCell>
              <TableCell className="font-medium text-foreground">
                <Link
                  to={ROUTES.profile.details(user.id)}
                  className="hover:underline flex items-center gap-2"
                >
                  {user.name}
                </Link>
              </TableCell>
              <TableCell className="text-muted-foreground">
                {user.email}
              </TableCell>
              <TableCell>
                <CustomBadge status={user.role} />
              </TableCell>
              <TableCell className="text-right text-muted-foreground">
                {formatDateWithMonthNameAndTime(user.createdAt)}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    );
  };

  return (
    <div className="space-y-3 my-2">
      <PageTitle title="Superadmin Dashboard" />
      {/* Metrics */}
      <DashboardHeaderCard
        user={user}
        datePreset={datePreset}
        startDate={startDate}
        endDate={endDate}
        onDateChange={handleDateChange}
      >
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
          {metrics.map((m) => (
            <StatCard
              key={m.label}
              title={m.label}
              icon={m.icon}
              iconColor={m.iconColor}
              iconBg={m.iconBg}
              borderColor={m.borderColor}
              navigation={m.path}
            >
              <h3 className="text-2xl font-bold text-foreground">
                {loading || !dashboardData ? (
                  <Skeleton className="h-8 w-16" />
                ) : (
                  m.value
                )}
              </h3>
            </StatCard>
          ))}
        </div>
      </DashboardHeaderCard>

      {/* User Analytics */}
      <div className="grid xl:grid-cols-2 gap-3 items-stretch">
        {/* Recent Users */}
        <CardWrapper
          left="Recently Created Profiles"
          right={
            <Link
              to={ROUTES.profile.list}
              className="text-primary cursor-pointer flex items-center gap-1"
            >
              View All <Icon name="chevron-right" size="14px" />
            </Link>
          }
          className="flex flex-col"
        >
          <div className="space-y-1.5 flex-1 flex flex-col -m-2">
            {renderUsersContent()}
          </div>
        </CardWrapper>
        {/* User Registration Chart */}
        <CardWrapper
          left="Profile Registration Trends"
          className="flex flex-col"
        >
          {loading || !dashboardData ? (
            <div className="p-4 flex flex-col justify-end h-70">
              <Skeleton className="h-full w-full" />
            </div>
          ) : (
            <LazyBoundary fallback={<Skeleton className="h-64 w-full" />}>
              <UserRegistrationChart data={charts.userCreation} />
            </LazyBoundary>
          )}
        </CardWrapper>
      </div>
    </div>
  );
}
