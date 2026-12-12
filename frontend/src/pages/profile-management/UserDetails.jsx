import { lazy, useState, useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import PageTitle from "@/components/custom/PageTitle";
import { ErrorFallback } from "@/components/custom/ErrorBoundary";
import LazyBoundary from "@/components/custom/LazyBoundary";
import { useParams, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { queryKeys } from "@/lib/queryKeys";
import Icon from "@/components/custom/icon/Icon";
import CustomBadge from "@/components/custom/CustomBadge";
import UserMiniCard from "@/components/custom/UserMiniCard";
import PhoneDisplay from "@/components/custom/PhoneDisplay";
import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";
import { Button } from "@/components/ui/button";
import { DeleteUserModal } from "@/components/custom/modal";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import {
  getUserById,
  toggleUserStatus,
  deleteUser,
  updateUserByAdmin,
} from "@/services/userService";
const OrgUserModal = lazy(
  () => import("@/pages/profile-management/components/OrgUserModal")
);
const ExpertModal = lazy(
  () => import("@/pages/profile-management/components/ExpertModal")
);
import { getFrameworkAccessByUserId } from "@/services/adminService";
import DataTable from "@/components/data-table/DataTable";
import { useTableData } from "@/components/data-table/hooks/useTableData";
import FrameworkMiniCard from "@/components/custom/FrameworkMiniCard";
import {
  getAccessStatusFilterLabel,
  isGlobalExpert,
  STATUS_APPROVED,
  STATUS_PENDING,
  STATUS_REJECTED,
  STATUS_REVOKED,
  LABELS,
} from "@/utils/commonUtils";
import UserAvatar from "@/components/custom/UserAvatar";
import { useHeaderTitle } from "@/hooks/useHeaderTitle";

export default function UserDetails() {
  const { id } = useParams();
  const navigate = useNavigate();

  // Reusable hook to handle the dynamic breadcrumb/header title
  useHeaderTitle(id, "Profile Details");

  const [togglingStatus, setTogglingStatus] = useState(false);
  const [deleteModalState, setDeleteModalState] = useState({
    isOpen: false,
    user: null,
  });
  const [orgUserModalOpen, setOrgUserModalOpen] = useState(false);
  const [expertModalOpen, setExpertModalOpen] = useState(false);

  const {
    data: user = null,
    isPending,
    isFetching,
    error: queryError,
    refetch: fetchUserDetails,
  } = useQuery({
    queryKey: queryKeys.users.detail(id),
    enabled: Boolean(id),
    queryFn: async () => {
      const response = await getUserById(id);
      if (!response?.success) {
        throw new Error(response?.message || "Failed to load user details.");
      }
      return response.data;
    },
  });

  const loading = Boolean(id) && (isPending || isFetching);
  const error = queryError
    ? queryError.message || "An error occurred while fetching user details."
    : null;

  const handleOpenEditModal = () => {
    if (!user) return;
    if (isGlobalExpert(user.role)) {
      setExpertModalOpen(true);
    } else {
      setOrgUserModalOpen(true);
    }
  };

  // Stable curried fetcher — recreated only when id changes
  const frameworkAccessFetcher = useMemo(
    () => getFrameworkAccessByUserId(id),
    [id]
  );

  const {
    tableProps: accessTableProps,
    onFilterChange: handleAccessFilterChange,
  } = useTableData(frameworkAccessFetcher, {
    defaultLimit: 5,
    defaultSortBy: "createdAt",
    defaultSortOrder: "desc",
    emptyMessage: "No framework access records found for this user.",
  });

  const handleUpdateUser = async (data) => {
    try {
      const response = await updateUserByAdmin(id, data);
      if (!response?.success) {
        throw new Error(response?.message || "Failed to update user");
      }
      toast.success(response.message || "User updated successfully");
      setOrgUserModalOpen(false);
      setExpertModalOpen(false);
      void fetchUserDetails();
    } catch (e) {
      console.error("Update user error:", e);
      throw e;
    }
  };

  const handleToggleStatus = async () => {
    setTogglingStatus(true);
    try {
      const response = await toggleUserStatus(id);
      toast.success(response?.message || "User status updated successfully");
      void fetchUserDetails();
    } catch (e) {
      toast.error(e?.message || "Failed to toggle user status");
    } finally {
      setTogglingStatus(false);
    }
  };

  const handleDeleteUser = async () => {
    try {
      const response = await deleteUser(id);
      if (!response?.success)
        throw new Error(response?.message || "Failed to delete user");
      toast.success(response?.message || "User deleted successfully");
      setDeleteModalState({ isOpen: false, user: null });
      void navigate(-1);
    } catch (e) {
      console.error("Delete user error:", e);
      throw e;
    }
  };

  const handleStatusFilter = (status) =>
    handleAccessFilterChange("status", status);

  /* ─── Framework Access Table config ─── */
  const accessColumns = [
    {
      key: "frameworkCategory.frameworkCode",
      label: "Framework Category",
      sortable: false,
      render: (_, row) => (
        <FrameworkMiniCard
          name={row.frameworkCategory?.frameworkCategoryName}
          description={row.frameworkCategory?.frameworkCode}
        />
      ),
    },
    {
      key: "frameworkCategory.frameworkCategoryName",
      label: "Description",
      sortable: false,
      render: (_, row) => (
        <span className="text-xs whitespace-nowrap line-clamp-2">
          {row.frameworkCategory?.description}
        </span>
      ),
    },
    {
      key: "status",
      label: "Status",
      sortable: true,
      render: (value) => <CustomBadge status={value} />,
    },
    {
      key: "createdAt",
      label: "Requested On",
      sortable: true,
      render: (value) => formatDateWithMonthNameAndTime(value, true),
    },
  ];

  const getAccessHeaderActions = () => {
    const urlParams = new URLSearchParams(globalThis.location.search);
    const statusFilter = urlParams.get("status") || "";
    return [
      {
        type: "dropdown",
        label: getAccessStatusFilterLabel(statusFilter),
        triggerClassName: "w-fit",
        options: [
          { label: "All Status", onClick: () => handleStatusFilter("") },
          {
            label: LABELS[STATUS_PENDING],
            onClick: () => handleStatusFilter(STATUS_PENDING),
            separatorBefore: true,
          },
          {
            label: LABELS[STATUS_APPROVED],
            onClick: () => handleStatusFilter(STATUS_APPROVED),
          },
          {
            label: LABELS[STATUS_REJECTED],
            onClick: () => handleStatusFilter(STATUS_REJECTED),
          },
          {
            label: LABELS[STATUS_REVOKED],
            onClick: () => handleStatusFilter(STATUS_REVOKED),
          },
        ],
      },
    ];
  };

  /* ─── LOADING ─── */
  if (loading) return <LoadingSpinner className="min-h-[calc(100vh-150px)]" />;

  /* ─── ERROR ─── */
  if (error || !user) {
    const message = error || "We couldn't retrieve the details for this user.";
    return (
      <ErrorFallback
        error={message}
        resetError={fetchUserDetails}
        onBack={() => void navigate(-1)}
        title="Error Loading Details"
        description={message}
        badgeLabel="Error"
        variant="page"
      />
    );
  }

  return (
    <div className="space-y-4 my-2">
      <PageTitle title="User Details" />
      {/* ─── HEADER CARD ─── */}
      <div className="relative group">
        <div className="absolute -inset-1 bg-linear-to-r from-primary/20 to-primary/10 rounded blur-xl opacity-20 group-hover:opacity-30 transition" />
        <div className="relative rounded border border-border bg-card shadow-xl overflow-hidden">
          <div className="h-16 bg-linear-to-r from-primary to-primary/80 relative overflow-hidden flex items-center justify-end px-4">
            <div className="space-x-2">
              <Button
                variant="outline"
                size="sm"
                onClick={handleOpenEditModal}
                className="gap-2 text-white hover:text-primary bg-white/10 relative z-10"
              >
                <Icon name="edit" size="14px" /> Update
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  void handleToggleStatus();
                }}
                disabled={togglingStatus}
                className="gap-2 text-white hover:text-primary bg-white/10 relative z-10"
              >
                <Icon name="power" size="14px" />
                {togglingStatus && "Updating..."}
                {!togglingStatus && (user.isActive ? "Deactivate" : "Activate")}
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setDeleteModalState({ isOpen: true, user })}
                className="gap-2 text-white hover:text-primary bg-white/10 relative z-10"
              >
                <Icon name="delete" size="14px" /> Delete
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => void navigate(-1)}
                className="gap-2 text-white hover:text-primary bg-white/10 relative z-10"
              >
                <Icon name="chevron-left" size="14px" /> Back
              </Button>
            </div>
            <div className="absolute top-0 right-0 w-48 h-48 bg-white/5 rounded -translate-y-1/3 translate-x-1/3 blur-2xl" />
          </div>

          <div className="px-3 pb-2 -mt-4">
            <div className="flex flex-col md:flex-row md:items-end gap-4">
              <div className="relative p-1.5 bg-card rounded shadow-xl border border-border/50 shrink-0">
                <UserAvatar user={user} size="3xl" />
              </div>
              <div className="flex-1 min-w-0">
                <h1 className="text-2xl font-extrabold text-foreground tracking-tight truncate">
                  {user.name}
                </h1>
                <div className="flex flex-wrap items-center gap-2 mt-1.5 mb-2">
                  <CustomBadge isActive={user.isActive} />
                  <CustomBadge role={user.role} />
                  {user.isEmailVerified && (
                    <CustomBadge label="Verified" color="blue" />
                  )}
                </div>
                <div className="flex flex-wrap gap-x-4 gap-y-1.5 text-xs text-muted-foreground font-medium">
                  {user.designation && (
                    <span className="flex items-center gap-1.5">
                      <Icon
                        name="briefcase"
                        size="12px"
                        className="text-primary/70"
                      />
                      {user.designation}
                    </span>
                  )}
                </div>
              </div>

              {user.createdBy?.user?.id && (
                <div className="shrink-0 self-center md:self-end">
                  <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                    Registered By
                  </span>
                  <div className="rounded bg-muted/10 border border-border/30">
                    <UserMiniCard
                      name={user.createdBy.user.name}
                      email={user.createdBy.user.email}
                      avatar={user.createdBy.user.avatar}
                    />
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* ─── DETAIL CARDS (SINGLE ROW) ─── */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        {/* Email Address */}
        <div className="p-3.5 rounded border border-border bg-card shadow-sm hover:shadow transition-shadow flex items-center gap-3 border-l-4 border-l-primary/80">
          <div className="w-8 h-8 rounded bg-primary/10 text-primary flex items-center justify-center shrink-0">
            <Icon name="email" size="14px" />
          </div>
          <div className="min-w-0 flex-1">
            <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
              Email Address
            </span>
            <span
              className="text-xs font-semibold text-foreground truncate block"
              title={user.email}
            >
              {user.email || "N/A"}
            </span>
          </div>
        </div>

        {/* Phone Number */}
        <div className="p-3.5 rounded border border-border bg-card shadow-sm hover:shadow transition-shadow flex items-center gap-3 border-l-4 border-l-primary/80">
          <div className="w-8 h-8 rounded bg-primary/10 text-primary flex items-center justify-center shrink-0">
            <Icon name="phone" size="14px" />
          </div>
          <div className="min-w-0 flex-1">
            <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
              Phone Number
            </span>
            <span className="text-xs font-semibold text-foreground truncate block">
              {user.phone ? <PhoneDisplay value={user.phone} /> : "N/A"}
            </span>
          </div>
        </div>

        {/* Secondary Phone Number */}
        <div className="p-3.5 rounded border border-border bg-card shadow-sm hover:shadow transition-shadow flex items-center gap-3 border-l-4 border-l-primary/80">
          <div className="w-8 h-8 rounded bg-primary/10 text-primary flex items-center justify-center shrink-0">
            <Icon name="phone" size="14px" />
          </div>
          <div className="min-w-0 flex-1">
            <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
              Secondary Phone
            </span>
            <span className="text-xs font-semibold text-foreground truncate block">
              {user.secondaryPhone ? (
                <PhoneDisplay value={user.secondaryPhone} />
              ) : (
                "N/A"
              )}
            </span>
          </div>
        </div>

        {/* Created On */}
        <div className="p-3.5 rounded border border-border bg-card shadow-sm hover:shadow transition-shadow flex items-center gap-3 border-l-4 border-l-primary/80">
          <div className="w-8 h-8 rounded bg-green-500/10 text-green-600 flex items-center justify-center shrink-0">
            <Icon name="calendar" size="14px" />
          </div>
          <div className="min-w-0 flex-1">
            <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
              Created On
            </span>
            <span
              className="text-xs font-semibold text-foreground truncate block"
              title={formatDateWithMonthNameAndTime(user.createdAt)}
            >
              {formatDateWithMonthNameAndTime(user.createdAt)}
            </span>
          </div>
        </div>

        {/* Last Updated */}
        <div className="p-3.5 rounded border border-border bg-card shadow-sm hover:shadow transition-shadow flex items-center gap-3 border-l-4 border-l-primary/80">
          <div className="w-8 h-8 rounded bg-blue-500/10 text-blue-600 flex items-center justify-center shrink-0">
            <Icon name="refresh" size="14px" />
          </div>
          <div className="min-w-0 flex-1">
            <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
              Last Updated
            </span>
            <span
              className="text-xs font-semibold text-foreground truncate block"
              title={formatDateWithMonthNameAndTime(user.updatedAt)}
            >
              {formatDateWithMonthNameAndTime(user.updatedAt)}
            </span>
          </div>
        </div>
      </div>

      {/* ─── ORGANIZATION CARD (IF APPLICABLE) ─── */}
      {user.organization && (
        <div className="p-4 rounded border border-border bg-card shadow-lg space-y-4 border-l-4 border-l-primary/80">
          <div className="flex items-center justify-between border-b border-border/40 pb-3">
            <div className="flex items-center gap-2.5">
              <div className="p-1.5 rounded bg-primary/10 text-primary flex items-center justify-center">
                <Icon name="building" size="18px" />
              </div>
              <div>
                <h3 className="text-base font-bold tracking-tight">
                  Organization Profile
                </h3>
                <p className="text-[11px] text-muted-foreground">
                  Company details and registered addresses
                </p>
              </div>
            </div>
            <CustomBadge label="Organization" color="purple" size="sm" />
          </div>

          {/* Organization Core Info */}
          <div className="flex items-center gap-4">
            <div className="relative shrink-0">
              <UserAvatar
                user={user.organization}
                size="3xl"
                className="rounded shadow-lg"
              />
            </div>
            <div className="flex flex-col gap-1.5 flex-1 min-w-0">
              <h4 className="text-base font-bold text-foreground">
                {user.organization.name}
              </h4>

              <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-muted-foreground font-medium">
                <span className="flex items-center gap-1.5">
                  <Icon
                    name="email"
                    size="14px"
                    className="text-primary/70 shrink-0"
                  />
                  {user.organization.email || "N/A"}
                </span>

                {user.organization.phone && (
                  <span className="flex items-center gap-1.5">
                    <Icon
                      name="phone"
                      size="14px"
                      className="text-primary/70 shrink-0"
                    />
                    <PhoneDisplay value={user.organization.phone} />
                  </span>
                )}

                {user.organization.secondaryPhone && (
                  <span className="flex items-center gap-1.5">
                    <Icon
                      name="phone"
                      size="14px"
                      className="text-primary/70 shrink-0 opacity-70"
                    />
                    <PhoneDisplay value={user.organization.secondaryPhone} />
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* Addresses Grid */}
          <div className="grid sm:grid-cols-2 gap-4 pt-2 border-t border-border/40">
            {/* Permanent Address */}
            <div className="p-3 rounded bg-muted/20 border border-border/40 space-y-2">
              <div className="flex items-center gap-2 text-primary font-bold text-xs uppercase tracking-wider">
                <Icon name="home" size="14px" />
                <span>Permanent Address</span>
              </div>
              <div className="space-y-1.5 text-xs">
                <div>
                  <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                    Locality / Sector
                  </span>
                  <span className="font-semibold text-foreground wrap-break-words">
                    {user.organization.address?.permanentAddress?.locality ||
                      "N/A"}
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-2 pt-1">
                  <div>
                    <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                      City
                    </span>
                    <span className="font-semibold text-foreground truncate block">
                      {user.organization.address?.permanentAddress?.city ||
                        "N/A"}
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                      State
                    </span>
                    <span className="font-semibold text-foreground truncate block">
                      {user.organization.address?.permanentAddress?.state ||
                        "N/A"}
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                      Country
                    </span>
                    <span className="font-semibold text-foreground truncate block">
                      {user.organization.address?.permanentAddress?.country ||
                        "N/A"}
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* Temporary Address */}
            <div className="p-3 rounded bg-muted/20 border border-border/40 space-y-2">
              <div className="flex items-center gap-2 text-primary font-bold text-xs uppercase tracking-wider">
                <Icon name="location" size="14px" />
                <span>Temporary Address</span>
              </div>
              <div className="space-y-1.5 text-xs">
                <div>
                  <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                    Locality / Sector
                  </span>
                  <span className="font-semibold text-foreground wrap-break-words">
                    {user.organization.address?.temporaryAddress?.locality ||
                      "N/A"}
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-2 pt-1">
                  <div>
                    <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                      City
                    </span>
                    <span className="font-semibold text-foreground truncate block">
                      {user.organization.address?.temporaryAddress?.city ||
                        "N/A"}
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                      State
                    </span>
                    <span className="font-semibold text-foreground truncate block">
                      {user.organization.address?.temporaryAddress?.state ||
                        "N/A"}
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                      Country
                    </span>
                    <span className="font-semibold text-foreground truncate block">
                      {user.organization.address?.temporaryAddress?.country ||
                        "N/A"}
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ─── Framework Access DataTable ─── */}
      {isGlobalExpert(user.role) && (
        <div className="rounded border border-border bg-card shadow-xl overflow-hidden border-t-4 border-t-primary/80 lg:col-span-3">
          <div className="p-4 border-b border-border bg-muted/10 flex items-center gap-2">
            <div className="p-1 rounded bg-primary/10 text-primary flex items-center justify-center">
              <Icon name="security" size="16px" />
            </div>
            <h3 className="font-extrabold text-foreground">
              Framework Access Records
            </h3>
          </div>
          <DataTable
            entityName="Access Records"
            columns={accessColumns}
            {...accessTableProps}
            headerActions={getAccessHeaderActions()}
            searchPlaceholder="Search framework code..."
          />
        </div>
      )}

      {orgUserModalOpen && (
        <LazyBoundary fallback={null}>
          <OrgUserModal
            open={orgUserModalOpen}
            onOpenChange={setOrgUserModalOpen}
            mode="update"
            user={user}
            onSave={handleUpdateUser}
          />
        </LazyBoundary>
      )}

      {expertModalOpen && (
        <LazyBoundary fallback={null}>
          <ExpertModal
            open={expertModalOpen}
            onOpenChange={setExpertModalOpen}
            mode="update"
            expert={user}
            onSave={handleUpdateUser}
          />
        </LazyBoundary>
      )}

      {deleteModalState.isOpen && deleteModalState.user && (
        <DeleteUserModal
          open={deleteModalState.isOpen}
          onCancel={() => setDeleteModalState({ isOpen: false, user: null })}
          onConfirm={handleDeleteUser}
          user={deleteModalState.user}
        />
      )}
    </div>
  );
}
