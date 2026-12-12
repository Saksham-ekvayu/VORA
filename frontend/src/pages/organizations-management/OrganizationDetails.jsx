import { lazy, useState, useCallback } from "react";
import LazyBoundary from "@/components/custom/LazyBoundary";
import { useParams, useNavigate } from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";

import { toast } from "sonner";
import Icon from "@/components/custom/icon/Icon";
import CustomBadge from "@/components/custom/CustomBadge";
import UserMiniCard from "@/components/custom/UserMiniCard";
import PhoneDisplay from "@/components/custom/PhoneDisplay";
import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";
import { Button } from "@/components/ui/button";
import { ConfirmDeleteModal, DeleteUserModal } from "@/components/custom/modal";
import {
  getOrganizationById,
  updateOrganization,
  toggleOrganizationStatus,
  deleteOrganization,
} from "@/services/organizationService";
import {
  createUser,
  updateUserByAdmin,
  toggleUserStatus,
  deleteUser,
  uploadOrganizationAvatarById,
} from "@/services/userService";
const OrgUserModal = lazy(
  () => import("@/pages/profile-management/components/OrgUserModal")
);
const OrganizationManageModal = lazy(
  () =>
    import("@/pages/organizations-management/components/OrganizationManageModal")
);
const RenewSubscriptionModal = lazy(
  () =>
    import("@/pages/framework-assignment-management/components/RenewSubscriptionModal")
);
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import { useHeaderTitle } from "@/hooks/useHeaderTitle";
import { getSubscriptionInfo } from "@/hooks/useSubscriptionStatus";
import DataTable from "@/components/data-table/DataTable";
import { useTableData } from "@/components/data-table/hooks/useTableData";
import UserAvatar from "@/components/custom/UserAvatar";
import {
  isSuperAdmin,
  getAssignmentStatusFilterLabel,
  STATUS_ASSIGNED,
  STATUS_REVOKED,
  STATUS_ACTIVE,
  LABELS,
  STATUS_INACTIVE,
} from "@/utils/commonUtils";
import { useAuth } from "@/context/authContext/useAuth";
import AddressCard from "@/components/custom/AddressCard";
import {
  getFrameworkAssignments,
  revokeFrameworkAssignment,
  assignFrameworksToOrganizations,
} from "@/services/adminService";
const AssignFrameworkToOrganizationModal = lazy(
  () => import("./components/AssignFrameworkToOrganizationModal")
);
const AssignmentViewModal = lazy(
  () =>
    import("@/pages/framework-assignment-management/components/AssignmentViewModal")
);
const ReassignFrameworkModal = lazy(
  () =>
    import("@/pages/framework-assignment-management/components/ReassignFrameworkModal")
);
const RevokeAssignmentModal = lazy(
  () =>
    import("@/pages/framework-assignment-management/components/RevokeAssignmentModal")
);
import FrameworkMiniCard from "@/components/custom/FrameworkMiniCard";
import { ErrorFallback } from "@/components/custom/ErrorBoundary";
import PageTitle from "@/components/custom/PageTitle";
import TableRowActionDropdown from "@/components/custom/TableRowActionDropdown";

export default function OrganizationDetails() {
  const { id } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();

  const [error, setError] = useState(null);
  const [orgUserModalState, setOrgUserModalState] = useState({
    isOpen: false,
    mode: "create",
    user: null,
  });
  const [updateOrganizationOpen, setUpdateOrganizationOpen] = useState(false);
  const [deleteModalState, setDeleteModalState] = useState({
    isOpen: false,
    user: null,
  });

  const [viewModalState, setViewModalState] = useState({
    isOpen: false,
    assignment: null,
  });

  const [revokeModalState, setRevokeModalState] = useState({
    isOpen: false,
    assignment: null,
  });
  const [reassignModalState, setReassignModalState] = useState({
    isOpen: false,
    assignment: null,
  });
  const [renewModalState, setRenewModalState] = useState({
    isOpen: false,
    assignment: null,
  });

  const [assignModalOpen, setAssignModalOpen] = useState(false);
  const [deleteOrganizationOpen, setDeleteOrganizationOpen] = useState(false);

  // Reusable hook to handle the dynamic breadcrumb/header title
  useHeaderTitle(id, "Organization Details");

  const fetchOrganizationAndUsers = useCallback(
    async (params) => {
      const response = await getOrganizationById(id, params);
      if (response?.success) {
        setError(null);
        return {
          organization: response.data,
          data: response.data.users?.data || [],
          pagination: response.data.users?.pagination || {},
          message: response.message,
        };
      }
      throw new Error(
        response?.message || "Failed to load organization details."
      );
    },
    [id]
  );

  const handleError = useCallback((err) => {
    setError(
      err?.message || "An error occurred while fetching organization details."
    );
  }, []);

  const {
    rawData: organizationQueryData,
    loading,
    error: queryError,
    pagination,
    tableProps: usersTableProps,
    refetch: fetchOrganizationDetails,
  } = useTableData(fetchOrganizationAndUsers, {
    defaultLimit: 5,
    defaultSortBy: "createdAt",
    defaultSortOrder: "desc",
    emptyMessage: "No users found",
    onError: handleError,
    prefix: "users_",
  });

  const organization = organizationQueryData?.organization ?? null;
  const effectiveError = error || queryError;

  const fetchOrganizationAssignments = useCallback(
    async (params) => {
      if (!organization?.tenantId)
        return { data: [], pagination: {}, message: "" };
      const response = await getFrameworkAssignments({
        ...params,
        tenantId: organization.tenantId,
      });
      if (response?.success) {
        return {
          data: response.data || [],
          pagination: response.pagination || {},
          message: response.message,
        };
      }
      throw new Error(response?.message || "Failed to load assignments.");
    },
    [organization?.tenantId]
  );

  const {
    pagination: assignmentsPagination,
    tableProps: assignmentsTableProps,
    onFilterChange: handleAssignmentsFilterChange,
    refetch: assignmentsRefetch,
  } = useTableData(fetchOrganizationAssignments, {
    defaultLimit: 5,
    defaultSortBy: "createdAt",
    defaultSortOrder: "desc",
    emptyMessage: "No framework assignments found",
    additionalDeps: [organization?.tenantId],
    prefix: "assignments_",
  });

  const handleRevokeAssignment = async () => {
    try {
      const assignment = revokeModalState.assignment;
      const organizationId = assignment?.organization?.id || id;
      const frameworkId = assignment?.frameworkId;

      if (!organizationId || !frameworkId) {
        toast.error("Invalid assignment record. Cannot revoke.");
        return;
      }

      const response = await revokeFrameworkAssignment(
        organizationId,
        frameworkId
      );
      toast.success(response.message);
      setRevokeModalState({ isOpen: false, assignment: null });
      assignmentsRefetch();
    } catch (e) {
      toast.error(e.message);
      throw e;
    }
  };

  const handleReassignAssignment = async (period) => {
    const row = reassignModalState.assignment;
    const organizationId = row?.organization?.id || id;
    const tenantId = row?.tenantId || organization?.tenantId;
    const frameworkId = row?.frameworkId;
    if (!organizationId || !tenantId || !frameworkId) {
      throw new Error("Invalid assignment record. Cannot reassign.");
    }
    const response = await assignFrameworksToOrganizations(
      organizationId,
      tenantId,
      [frameworkId],
      period
    );
    if (response?.success === false) {
      throw new Error(response.message || "Failed to reassign framework.");
    }
    toast.success(response.message);
    assignmentsRefetch();
  };

  const handleCopyTenantId = (tenantId) => {
    if (!tenantId) return;
    void navigator.clipboard.writeText(tenantId);
    toast.success("Tenant ID copied to clipboard!");
  };

  const handleSaveOrganizationUser = async (data) => {
    try {
      if (orgUserModalState.mode === "update") {
        const userId =
          orgUserModalState.user?.id || orgUserModalState.user?._id;
        const response = await updateUserByAdmin(userId, data);
        if (!response?.success) {
          throw new Error(response?.message || "Failed to update user");
        }
        toast.success(response.message || "User updated successfully");
      } else {
        const response = await createUser(data);
        if (!response?.success) {
          throw new Error(response?.message || "Failed to create user");
        }
        toast.success(response.message || "User created successfully");
      }
      setOrgUserModalState({ isOpen: false, mode: "create", user: null });
      fetchOrganizationDetails();
    } catch (e) {
      console.error("Save user error:", e);
      throw e;
    }
  };

  const handleToggleUserStatus = async (row) => {
    try {
      const userId = row?.id || row?._id;
      if (!userId) {
        toast.error("User ID not found. Cannot toggle status.");
        return;
      }
      const response = await toggleUserStatus(userId);
      toast.success(response.message || "User status updated successfully");
      fetchOrganizationDetails();
    } catch (e) {
      toast.error(e.message || "Failed to toggle user status");
      console.error("Toggle user status error:", e);
    }
  };

  const handleDeleteUser = async () => {
    try {
      const userId = deleteModalState.user?.id || deleteModalState.user?._id;

      if (!userId) {
        toast.error("User ID not found. Cannot delete user.");
        return;
      }

      const response = await deleteUser(userId);
      if (!response?.success) {
        throw new Error(response?.message || "Failed to delete user");
      }
      toast.success("User deleted successfully");
      setDeleteModalState({ isOpen: false, user: null });
      fetchOrganizationDetails();
    } catch (e) {
      console.error("Delete user error:", e);
      throw e;
    }
  };

  const handleUpdateOrganization = async (data) => {
    try {
      const response = await updateOrganization(id, data);
      if (!response?.success) {
        throw new Error(response?.message || "Failed to update organization");
      }
      toast.success(response.message || "Organization updated successfully");
      setUpdateOrganizationOpen(false);
      fetchOrganizationDetails();
    } catch (e) {
      console.error("Update organization error:", e);
      throw e;
    }
  };

  const handleToggleStatus = async () => {
    try {
      const response = await toggleOrganizationStatus(id);
      toast.success(
        response.message || "Organization status updated successfully"
      );
      fetchOrganizationDetails();
    } catch (e) {
      toast.error(e.message || "Failed to toggle organization status");
      console.error("Toggle status error:", e);
    }
  };

  const handleDeleteOrganization = async () => {
    try {
      const response = await deleteOrganization(id);
      if (!response?.success) {
        throw new Error(response?.message || "Failed to delete organization");
      }
      toast.success(response.message || "Organization deleted successfully");
      setDeleteOrganizationOpen(false);
      // Navigate back to organizations list after deletion
      setTimeout(() => {
        void navigate(ROUTES.organizations.list);
      }, 1000);
    } catch (e) {
      console.error("Delete organization error:", e);
      throw e;
    }
  };

  if (loading && !organization) {
    return <LoadingSpinner className="min-h-[calc(100vh-150px)]" />;
  }

  if (effectiveError || !organization) {
    const message =
      effectiveError ||
      "We couldn't retrieve the details for this organization.";
    return (
      <ErrorFallback
        error={message}
        resetError={fetchOrganizationDetails}
        onBack={() => void navigate(ROUTES.organizations.list)}
        title="Error Loading Details"
        description={message}
        badgeLabel="Error"
        variant="page"
      />
    );
  }

  const columns = [
    {
      key: "name",
      label: "User",
      sortable: true,
      render: (value, row) => (
        <UserMiniCard
          name={value}
          email={row.email}
          avatar={row.avatar}
          isEmailVerified={row.isEmailVerified}
          link={`/profiles/${row.id || row._id}`}
        />
      ),
    },
    {
      key: "phone",
      label: "Phone",
      sortable: false,
      render: (value) => <PhoneDisplay value={value} />,
    },
    {
      key: "role",
      label: "Role",
      sortable: false,
      render: (v) => <CustomBadge role={v} />,
    },
    {
      key: "isActive",
      label: "Status",
      sortable: false,
      render: (v) => <CustomBadge isActive={v} />,
    },
    {
      key: "createdAt",
      label: "Created On",
      sortable: true,
      render: (v) => formatDateWithMonthNameAndTime(v, true),
    },
  ];

  const assignmentColumns = [
    {
      key: "frameworkName",
      label: "Framework",
      sortable: false,
      render: (value, row) => (
        <FrameworkMiniCard
          name={row?.frameworkName}
          description={row?.frameworkVersion}
          link={`/frameworks/${row?.frameworkId}`}
        />
      ),
    },
    {
      key: "status",
      label: "Status",
      sortable: false,
      render: (value) => <CustomBadge status={value} />,
    },
    {
      key: "subscriptionStatus",
      label: "Subscription",
      sortable: false,
      render: (_, row) => {
        const sub = getSubscriptionInfo(row);
        return <CustomBadge status={sub.status} />;
      },
    },
    {
      key: "assignedBy",
      label: "Assigned By",
      sortable: false,
      render: (value, row) => {
        const assignedEvent = row.assignmentHistory?.find(
          (e) => e.action === STATUS_ASSIGNED
        );
        const assignedBy = assignedEvent?.by;
        return assignedBy?.name ? (
          <UserMiniCard
            name={assignedBy.name}
            email={assignedBy.email}
            avatar={assignedBy.avatar}
          />
        ) : (
          <span className="text-muted-foreground text-sm">—</span>
        );
      },
    },
    {
      key: "assignedAt",
      label: "Assigned On",
      sortable: false,
      render: (value, row) =>
        row.assignedAt ? (
          <span className="text-sm whitespace-nowrap">
            {formatDateWithMonthNameAndTime(row.assignedAt, true)}
          </span>
        ) : (
          <span className="text-muted-foreground text-sm">—</span>
        ),
    },
  ];

  const renderRowActions = (row) => {
    const actions = [
      {
        id: `view-${row.id || row._id}`,
        label: "View",
        icon: "eye",
        onClick: () => void navigate(ROUTES.profile.details(row.id || row._id)),
      },
      {
        id: `update-${row.id || row._id}`,
        label: "Update",
        icon: "edit",
        disabled: !organization.isActive || !row.isActive,
        onClick: () =>
          setOrgUserModalState({
            isOpen: true,
            mode: "update",
            user: row,
          }),
      },
      {
        id: `toggle-${row.id || row._id}`,
        label: row.isActive ? "Deactivate" : "Activate",
        icon: "power",
        disabled: !organization.isActive,
        onClick: () => handleToggleUserStatus(row),
      },
      {
        id: `delete-${row.id || row._id}`,
        label: "Delete User",
        icon: "delete",
        variant: "destructive",
        disabled: !organization.isActive,
        onClick: () => setDeleteModalState({ isOpen: true, user: row }),
      },
    ].filter(Boolean);

    return <TableRowActionDropdown actions={actions} />;
  };

  const getHeaderActions = () => {
    return [
      {
        type: "button",
        label: "Create User",
        icon: "plus",
        disabled: !organization.isActive,
        onClick: () =>
          setOrgUserModalState({
            isOpen: true,
            mode: "create",
            user: null,
          }),
      },
    ].filter(Boolean);
  };

  const getAssignmentHeaderActions = () => {
    const urlParams = new URLSearchParams(globalThis.location.search);
    const assignmentFrameworkStatusFilter =
      urlParams.get("assignments_assignmentStatus") || "";

    return [
      {
        type: "dropdown",
        label: getAssignmentStatusFilterLabel(assignmentFrameworkStatusFilter),
        triggerClassName: "w-fit",
        options: [
          {
            label: "All Status",
            onClick: () =>
              handleAssignmentsFilterChange("assignmentStatus", ""),
          },
          ...[STATUS_ASSIGNED, STATUS_REVOKED].map((s, idx) => ({
            label: s,
            onClick: () => handleAssignmentsFilterChange("assignmentStatus", s),
            separatorBefore: idx === 0,
          })),
        ],
      },
      {
        type: "button",
        label: "Assign Frameworks",
        icon: "plus",
        disabled: !organization.isActive,
        onClick: () => setAssignModalOpen(true),
      },
    ];
  };

  const renderAssignmentRowActions = (row) => {
    const actions = [
      {
        id: `view-${row.id}`,
        label: "View Details",
        icon: "eye",
        onClick: () => setViewModalState({ isOpen: true, assignment: row }),
      },
    ];

    if (row.status === STATUS_ASSIGNED) {
      const sub = getSubscriptionInfo(row);
      if (sub.isExpired) {
        actions.push({
          id: `renew-${row.id}`,
          label: "Renew Subscription",
          icon: "refresh",
          disabled: !organization.isActive,
          onClick: () => setRenewModalState({ isOpen: true, assignment: row }),
        });
      }
      actions.push({
        id: `revoke-${row.id}`,
        label: "Revoke Assignment",
        icon: "ban",
        variant: "destructive",
        disabled: !organization.isActive,
        onClick: () => setRevokeModalState({ isOpen: true, assignment: row }),
      });
    }

    if (row.status === STATUS_REVOKED) {
      actions.push({
        id: `reassign-${row.id}`,
        label: "Reassign Framework",
        icon: "refresh",
        variant: "primary",
        onClick: () => setReassignModalState({ isOpen: true, assignment: row }),
      });
    }

    return <TableRowActionDropdown actions={actions} />;
  };

  return (
    <div className="space-y-4 my-2">
      <PageTitle title="Organization Details" />
      {/* Organization Header Card */}
      <div className="relative group">
        <div className="absolute -inset-1 bg-linear-to-r from-primary/20 to-primary/10 rounded blur-xl opacity-20 group-hover:opacity-30 transition"></div>
        <div className="relative rounded border border-border bg-card shadow-xl overflow-hidden">
          {/* Header Band with Buttons */}
          <div className="h-24 bg-linear-to-r from-primary to-primary/80 relative overflow-hidden">
            {/* Abstract design elements */}
            <div className="absolute top-0 right-0 w-64 h-64 bg-white/10 rounded -translate-y-1/2 translate-x-1/2 blur-3xl"></div>
            <div className="absolute bottom-0 left-0 w-48 h-48 bg-black/10 rounded translate-y-1/2 -translate-x-1/2 blur-2xl"></div>

            <div className="absolute inset-0 bg-linear-to-b from-transparent to-black/30"></div>

            {/* Action Buttons on Header */}
            <div className="absolute top-4 right-4 flex gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={() => setUpdateOrganizationOpen(true)}
                disabled={!organization.isActive}
                className="gap-2 text-white hover:text-primary bg-white/10"
              >
                <Icon name="edit" size="16px" className="mr-1" />
                Update Organization
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={handleToggleStatus}
                className="gap-2 text-white hover:text-primary bg-white/10"
              >
                <Icon name="power" size="16px" className="mr-1" />
                {organization.isActive ? "Deactivate" : "Activate"}
              </Button>
              <Button
                size="sm"
                variant="destructive"
                onClick={() => setDeleteOrganizationOpen(true)}
                className="gap-2"
              >
                <Icon name="delete" size="16px" className="mr-1" />
                Delete Organization
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() => void navigate(-1)}
                className="gap-2 text-white hover:text-primary bg-white/10"
              >
                <Icon name="chevron-left" size="16px" className="mr-1" />
                Back
              </Button>
            </div>
          </div>

          {/* Profile Core Info Row */}
          <div className="px-6 pb-6">
            <div className="relative flex flex-col md:flex-row md:items-start gap-4 -mt-10">
              {/* Avatar with border */}
              <div className="relative shrink-0 self-start p-1.5 bg-card rounded shadow-xl border border-border/50">
                <UserAvatar
                  user={organization}
                  size="4xl"
                  className="rounded"
                  editable={isSuperAdmin(user?.role)}
                  uploadFn={
                    isSuperAdmin(user?.role)
                      ? (file) => uploadOrganizationAvatarById(file, id)
                      : undefined
                  }
                  onUploaded={
                    isSuperAdmin(user?.role)
                      ? fetchOrganizationAndUsers
                      : undefined
                  }
                />
              </div>

              <div className="flex-1 min-w-0 pb-1 md:pt-12">
                <div className="flex flex-wrap items-center gap-2 mb-1.5">
                  <h1 className="text-2xl font-extrabold text-foreground tracking-tight">
                    {organization.name}
                  </h1>
                  <CustomBadge isActive={organization.isActive} />
                </div>

                <div className="flex flex-wrap gap-y-1.5 gap-x-4 text-[13px]">
                  <span className="flex items-center gap-2 text-muted-foreground font-medium">
                    <Icon
                      name="email"
                      size="14px"
                      className="text-primary/70"
                    />
                    {organization.email}
                  </span>
                  <span className="flex items-center gap-2 text-muted-foreground font-medium">
                    <Icon
                      name="phone"
                      size="14px"
                      className="text-primary/70"
                    />
                    <PhoneDisplay value={organization.phone} />
                  </span>
                  <span className="flex items-center gap-2 text-muted-foreground font-medium">
                    <Icon
                      name="phone"
                      size="14px"
                      className="text-primary/70"
                    />
                    <PhoneDisplay value={organization.secondaryPhone} />
                  </span>
                  <span className="flex items-center gap-2 text-muted-foreground font-medium">
                    <Icon
                      name="calendar"
                      size="14px"
                      className="text-primary/70"
                    />
                    Registered{" "}
                    {formatDateWithMonthNameAndTime(organization.createdAt)}
                  </span>
                  <span className="flex items-center gap-2 text-muted-foreground font-medium">
                    <Icon
                      name="calendar"
                      size="14px"
                      className="text-primary/70"
                    />
                    Last Sync{" "}
                    {formatDateWithMonthNameAndTime(organization.updatedAt)}
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Main Grid Section */}
      {/* Left column: Address & Users */}
      <div className="lg:col-span-1 space-y-4">
        {/* Addresses Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {/* Permanent Address */}
          <AddressCard
            title="Permanent Address"
            iconName="home"
            address={organization.address?.permanentAddress}
          />

          {/* Temporary Address */}
          <AddressCard
            title="Temporary Address"
            iconName="location"
            address={organization.address?.temporaryAddress}
          />

          {/* Tenant Details Card */}
          <div className="p-4 rounded border border-border bg-card shadow-lg relative overflow-hidden border-l-4 border-l-primary/80">
            <div className="flex items-center gap-2 mb-2 pb-2 border-b border-border/40">
              <div className="p-1 rounded bg-primary/10 text-primary flex items-center justify-center">
                <Icon name="building" size="16px" />
              </div>
              <h3 className="text-[10px] font-black text-muted-foreground uppercase tracking-[0.2em]">
                Tenant Administration
              </h3>
            </div>

            <div className="space-y-2 text-sm">
              {/* Tenant ID block */}
              <div className="flex items-center gap-2 min-w-0">
                <span className="shrink-0 text-[10px] uppercase font-bold text-muted-foreground tracking-widest opacity-70">
                  Tenant ID :
                </span>
                <div className="min-w-0 flex flex-1 items-center justify-between gap-2">
                  <code className="min-w-0 text-xs font-bold text-primary select-all uppercase truncate">
                    {organization.tenantId}
                  </code>
                  <button
                    type="button"
                    onClick={() => handleCopyTenantId(organization.tenantId)}
                    className="shrink-0 px-1 rounded text-muted-foreground hover:text-primary hover:bg-muted transition cursor-pointer"
                    title="Copy Tenant ID"
                  >
                    <Icon name="copy" size="14px" />
                  </button>
                </div>
              </div>

              {/* Created By details */}
              {organization.createdBy?.user?.id && (
                <div className="pt-3 border-t border-border/40">
                  <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70 mb-2">
                    Registered By Authority
                  </span>
                  <div className="p-2 rounded bg-muted/10 border border-border/30">
                    <UserMiniCard
                      name={organization.createdBy.user.name}
                      email={organization.createdBy.user.email}
                      avatar={organization.createdBy.user.avatar}
                    />
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        <div className="space-y-4">
          {/* Associated Users Table Card */}
          <div className="border-t-4 rounded-t border-t-primary/80">
            <div className="p-4 border border-border bg-muted/10 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <div className="p-1 rounded bg-primary/10 text-primary flex items-center justify-center">
                  <Icon name="users" size="16px" />
                </div>
                <h3 className="font-extrabold text-foreground">
                  Associated Tenant Users ({pagination?.totalItems || 0})
                </h3>
              </div>
            </div>

            <DataTable
              entityName="Users"
              columns={columns}
              {...usersTableProps}
              searchPlaceholder="Search users by name and email..."
              renderRowActions={renderRowActions}
              headerActions={getHeaderActions()}
            />
          </div>

          {/* Assignments Table Card */}
          <div className="border-t-4 rounded-t border-t-primary/80">
            <div className="p-4 border border-border bg-muted/10 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <div className="p-1 rounded bg-primary/10 text-primary flex items-center justify-center">
                  <Icon name="file-text" size="16px" />
                </div>
                <h3 className="font-extrabold text-foreground">
                  Framework Assignments (
                  {assignmentsPagination?.totalItems || 0})
                </h3>
              </div>
            </div>

            <DataTable
              entityName="Assignments"
              columns={assignmentColumns}
              {...assignmentsTableProps}
              headerActions={getAssignmentHeaderActions()}
              renderRowActions={renderAssignmentRowActions}
              searchPlaceholder="Search frameworks..."
            />
          </div>
        </div>
      </div>

      {orgUserModalState.isOpen && (
        <LazyBoundary fallback={null}>
          <OrgUserModal
            open={orgUserModalState.isOpen}
            onOpenChange={(open) =>
              setOrgUserModalState((prev) => ({ ...prev, isOpen: open }))
            }
            mode={orgUserModalState.mode}
            user={orgUserModalState.user}
            organization={organization}
            onSave={handleSaveOrganizationUser}
          />
        </LazyBoundary>
      )}

      {updateOrganizationOpen && (
        <LazyBoundary fallback={null}>
          <OrganizationManageModal
            open={updateOrganizationOpen}
            onOpenChange={setUpdateOrganizationOpen}
            mode="update"
            organization={organization}
            onSave={handleUpdateOrganization}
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

      {viewModalState.isOpen && viewModalState.assignment && (
        <LazyBoundary fallback={null}>
          <AssignmentViewModal
            assignment={viewModalState.assignment}
            onClose={() =>
              setViewModalState({ isOpen: false, assignment: null })
            }
          />
        </LazyBoundary>
      )}

      {assignModalOpen && (
        <LazyBoundary fallback={null}>
          <AssignFrameworkToOrganizationModal
            isOpen={assignModalOpen}
            organization={organization}
            onSuccess={() => {
              setAssignModalOpen(false);
              assignmentsRefetch();
            }}
            onClose={() => setAssignModalOpen(false)}
          />
        </LazyBoundary>
      )}

      {revokeModalState.isOpen && revokeModalState.assignment && (
        <LazyBoundary fallback={null}>
          <RevokeAssignmentModal
            assignment={revokeModalState.assignment}
            onConfirm={handleRevokeAssignment}
            onCancel={() =>
              setRevokeModalState({ isOpen: false, assignment: null })
            }
          />
        </LazyBoundary>
      )}

      {renewModalState.isOpen && renewModalState.assignment && (
        <LazyBoundary fallback={null}>
          <RenewSubscriptionModal
            isOpen={renewModalState.isOpen}
            assignment={renewModalState.assignment}
            onClose={() =>
              setRenewModalState({ isOpen: false, assignment: null })
            }
            onSuccess={() => assignmentsRefetch()}
          />
        </LazyBoundary>
      )}

      {reassignModalState.isOpen && reassignModalState.assignment && (
        <LazyBoundary fallback={null}>
          <ReassignFrameworkModal
            isOpen={reassignModalState.isOpen}
            assignment={reassignModalState.assignment}
            onSubmit={handleReassignAssignment}
            onClose={() =>
              setReassignModalState({ isOpen: false, assignment: null })
            }
          />
        </LazyBoundary>
      )}

      {deleteOrganizationOpen && (
        <ConfirmDeleteModal
          open={deleteOrganizationOpen}
          onCancel={() => setDeleteOrganizationOpen(false)}
          onConfirm={handleDeleteOrganization}
          title="Delete Organization"
          description="Are you sure you want to delete this organization organization? This action cannot be undone."
          bodyText="Deleting this organization will permanently remove all associated tenant data:"
          warningText="All users, framework assignments, and deployment frameworks will be permanently deleted. This action cannot be undone."
          warningVariant="destructive"
          entityIcon="building"
          entityName={organization.name}
          entitySubtitle={organization.email}
          badges={[
            {
              text: organization.tenantId,
              className: "bg-blue-100 text-blue-800",
            },
            {
              text: organization.isActive
                ? LABELS[STATUS_ACTIVE]
                : LABELS[STATUS_INACTIVE],
              className: organization.isActive
                ? "bg-green-100 text-green-800"
                : "bg-red-100 text-red-800",
            },
          ]}
        />
      )}
    </div>
  );
}
