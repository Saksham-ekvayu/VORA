/* eslint-disable react/prop-types */

import { lazy, useState, useEffect, useCallback, useRef } from "react";
import PageTitle from "@/components/custom/PageTitle";
import { toast } from "sonner";
import DataTable from "@/components/data-table/DataTable";
import LazyBoundary from "@/components/custom/LazyBoundary";
import { DeleteUserModal } from "@/components/custom/modal";

const OrgUserModal = lazy(() => import("./components/OrgUserModal"));
const ExpertModal = lazy(() => import("./components/ExpertModal"));
import PhoneDisplay from "@/components/custom/PhoneDisplay";
import {
  getAllUsers,
  createUser,
  deleteUser,
  updateUserByAdmin,
  toggleUserStatus,
} from "@/services/userService";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import {
  createActiveStatusFilterAction,
  getRoleFilterLabel,
  isSuperAdmin,
  isGlobalExpert,
  isOrgAdmin,
  ROLE_GLOBAL_EXPERT,
  ROLE_ORG_ADMIN,
  ROLE_ORG_AUDITOR,
  ROLE_ORG_EXPERT,
  ROLE_ORG_IT_ADMIN,
  ROLE_ORG_FRAMEWORK_SPECIALIST,
  LABELS,
} from "@/utils/commonUtils";
import CustomBadge from "@/components/custom/CustomBadge";
import UserMiniCard from "@/components/custom/UserMiniCard";
import TableRowActionDropdown from "@/components/custom/TableRowActionDropdown";
import { useAuth } from "@/context/authContext/useAuth";
import { useTableData } from "@/components/data-table/hooks/useTableData";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";

function Profiles() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const hasManuallyChangedRoleFilter = useRef(false);

  useEffect(() => {
    if (
      isSuperAdmin(user?.role) &&
      searchParams.get("role") === null &&
      !hasManuallyChangedRoleFilter.current
    ) {
      const p = new URLSearchParams(searchParams);
      p.set("role", ROLE_GLOBAL_EXPERT);
      setSearchParams(p, { replace: true });
    }
  }, [user?.role, searchParams, setSearchParams]);

  const fetchUsers = useCallback(
    (params) =>
      getAllUsers({
        ...params,
        role:
          params.role ||
          (isSuperAdmin(user?.role) && !hasManuallyChangedRoleFilter.current
            ? ROLE_GLOBAL_EXPERT
            : ""),
      }),
    [user?.role]
  );

  const [orgUserModalState, setOrgUserModalState] = useState({
    isOpen: false,
    mode: "view",
    user: null,
  });

  const [expertModalState, setExpertModalState] = useState({
    isOpen: false,
    mode: "create",
    expert: null,
  });

  const [deleteModalState, setDeleteModalState] = useState({
    isOpen: false,
    user: null,
  });

  // Use custom hook for table data management
  const { tableProps, onFilterChange, refetch } = useTableData(fetchUsers, {
    defaultLimit: 10,
    defaultSortBy: "createdAt",
    defaultSortOrder: "desc",
    emptyMessage: "No users found",
  });

  /* ---------------- HANDLERS ---------------- */
  const handleRoleFilter = (role) => {
    hasManuallyChangedRoleFilter.current = true;
    onFilterChange("role", role);
  };

  const handleStatusFilter = (status) => {
    onFilterChange("isActive", status);
  };

  /* ---------------- CRUD ---------------- */
  const handleSaveOrgUser = async (data) => {
    try {
      if (orgUserModalState.mode === "create") {
        const response = await createUser(data);
        if (!response?.success) {
          throw new Error(response?.message);
        }
        toast.success(response.message);
      } else {
        const userId =
          orgUserModalState.user?.id || orgUserModalState.user?._id;
        const response = await updateUserByAdmin(userId, data);
        if (!response?.success) {
          throw new Error(response?.message);
        }
        toast.success(response.message);
      }
      setOrgUserModalState({ isOpen: false, mode: "view", user: null });
      refetch();
    } catch (e) {
      console.error("Save org user error:", e);
      throw e;
    }
  };

  const handleSaveExpert = async (data) => {
    try {
      if (expertModalState.mode === "create") {
        const response = await createUser(data);
        if (!response?.success) {
          throw new Error(response?.message);
        }
        toast.success(response.message);
      } else {
        const expertId =
          expertModalState.expert?.id || expertModalState.expert?._id;
        const response = await updateUserByAdmin(expertId, data);
        if (!response?.success) {
          throw new Error(response?.message);
        }
        toast.success(response.message);
      }
      setExpertModalState({ isOpen: false, mode: "create", expert: null });
      refetch();
    } catch (e) {
      console.error("Save expert error:", e);
      throw e;
    }
  };

  const handleDeleteUser = async () => {
    try {
      const userId = deleteModalState.user?.id || deleteModalState.user?._id;

      if (!userId) {
        toast.error("User ID not found. Cannot delete user.");
        console.error("User object:", deleteModalState.user);
        return;
      }

      const response = await deleteUser(userId);
      if (!response?.success) {
        throw new Error(response?.message);
      }
      toast.success("User deleted successfully");
      setDeleteModalState({ isOpen: false, user: null });
      refetch();
    } catch (e) {
      console.error("Delete user error:", e);
      throw e;
    }
  };

  const handleToggleStatus = async (row) => {
    try {
      const userId = row?.id || row?._id;

      if (!userId) {
        toast.error("User ID not found. Cannot toggle status.");
        return;
      }

      const response = await toggleUserStatus(userId);
      toast.success(response.message);
      refetch();
    } catch (e) {
      toast.error(e.message);
      console.error("Toggle status error:", e);
      throw e;
    }
  };

  /* ---------------- TABLE CONFIG ---------------- */
  const columns = [
    {
      key: "name",
      label: "Name",
      sortable: true,
      render: (value, row) => (
        <div className="max-w-50">
          <UserMiniCard
            name={value}
            email={row.email}
            avatar={row.avatar}
            isEmailVerified={row.isEmailVerified}
            link={`/profiles/${row.id}`}
          />
        </div>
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
      sortable: true,
      render: (v) => <CustomBadge role={v} />,
    },
    isOrgAdmin(user.role) && {
      key: "designation",
      label: "Designation",
      sortable: true,
      render: (v) => <CustomBadge role={v} label={v} />,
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
      render: (value) => formatDateWithMonthNameAndTime(value, true),
    },
    {
      key: "updatedAt",
      label: "Updated On",
      sortable: true,
      render: (value) => formatDateWithMonthNameAndTime(value, true),
    },
  ].filter(Boolean);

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
        disabled: !row.isActive,
        onClick: () => {
          if (isGlobalExpert(row.role)) {
            setExpertModalState({ isOpen: true, mode: "update", expert: row });
          } else {
            setOrgUserModalState({ isOpen: true, mode: "update", user: row });
          }
        },
      },
      {
        id: `toggle-${row.id || row._id}`,
        label: row.isActive ? "Deactivate" : "Activate",
        icon: "power",
        onClick: () => handleToggleStatus(row),
      },

      {
        id: `delete-${row.id || row._id}`,
        label: "Delete",
        icon: "delete",
        variant: "destructive",
        onClick: () => setDeleteModalState({ isOpen: true, user: row }),
      },
    ].filter(Boolean);

    return <TableRowActionDropdown actions={actions} />;
  };

  const getHeaderActions = () => {
    const urlParams = new URLSearchParams(globalThis.location.search);
    const roleFilter = urlParams.get("role") || "";
    const statusFilter = urlParams.get("isActive") || "";

    return [
      isSuperAdmin(user.role) && {
        type: "dropdown",
        label: getRoleFilterLabel(roleFilter),
        triggerClassName: "w-fit",
        options: [
          { label: "All Roles", onClick: () => handleRoleFilter("") },
          {
            label: LABELS[ROLE_GLOBAL_EXPERT],
            onClick: () => handleRoleFilter(ROLE_GLOBAL_EXPERT),
            separatorBefore: true,
          },
          {
            label: LABELS[ROLE_ORG_ADMIN],
            onClick: () => handleRoleFilter(ROLE_ORG_ADMIN),
          },
          {
            label: LABELS[ROLE_ORG_EXPERT],
            onClick: () => handleRoleFilter(ROLE_ORG_EXPERT),
          },
          {
            label: LABELS[ROLE_ORG_AUDITOR],
            onClick: () => handleRoleFilter(ROLE_ORG_AUDITOR),
          },
          {
            label: LABELS[ROLE_ORG_IT_ADMIN],
            onClick: () => handleRoleFilter(ROLE_ORG_IT_ADMIN),
          },
          {
            label: LABELS[ROLE_ORG_FRAMEWORK_SPECIALIST],
            onClick: () => handleRoleFilter(ROLE_ORG_FRAMEWORK_SPECIALIST),
          },
        ],
      },
      isOrgAdmin(user.role) && {
        type: "dropdown",
        label: getRoleFilterLabel(roleFilter),
        triggerClassName: "w-fit",
        options: [
          { label: "All Roles", onClick: () => handleRoleFilter("") },
          {
            label: LABELS[ROLE_ORG_EXPERT],
            onClick: () => handleRoleFilter(ROLE_ORG_EXPERT),
            separatorBefore: true,
          },
          {
            label: LABELS[ROLE_ORG_AUDITOR],
            onClick: () => handleRoleFilter(ROLE_ORG_AUDITOR),
          },
          {
            label: LABELS[ROLE_ORG_IT_ADMIN],
            onClick: () => handleRoleFilter(ROLE_ORG_IT_ADMIN),
          },
          {
            label: LABELS[ROLE_ORG_FRAMEWORK_SPECIALIST],
            onClick: () => handleRoleFilter(ROLE_ORG_FRAMEWORK_SPECIALIST),
          },
        ],
      },
      createActiveStatusFilterAction(statusFilter, handleStatusFilter),
      isSuperAdmin(user.role) && [
        {
          type: "button",
          label: "Create Expert",
          icon: "plus",
          onClick: () =>
            setExpertModalState({
              isOpen: true,
              mode: "create",
              expert: null,
            }),
        },
      ],
      isOrgAdmin(user.role) && {
        type: "button",
        label: "Add Profile",
        icon: "plus",
        onClick: () =>
          setOrgUserModalState({ isOpen: true, mode: "create", user: null }),
      },
    ]
      .flat()
      .filter(Boolean);
  };

  /* ---------------- UI ---------------- */
  return (
    <div className="my-2">
      <PageTitle title="Profiles" />
      {/* Data Table */}
      <DataTable
        entityName="Users"
        columns={columns}
        {...tableProps}
        renderRowActions={renderRowActions}
        headerActions={getHeaderActions()}
        searchPlaceholder="Search users by name, email, or phone..."
      />

      {/* Org User Modal */}
      {orgUserModalState.isOpen && (
        <LazyBoundary fallback={null}>
          <OrgUserModal
            open={orgUserModalState.isOpen}
            onOpenChange={(open) => {
              if (!open) {
                setOrgUserModalState({
                  isOpen: false,
                  mode: "view",
                  user: null,
                });
              }
            }}
            mode={orgUserModalState.mode}
            user={orgUserModalState.user}
            onSave={handleSaveOrgUser}
          />
        </LazyBoundary>
      )}

      {/* Expert Modal */}
      {expertModalState.isOpen && (
        <LazyBoundary fallback={null}>
          <ExpertModal
            open={expertModalState.isOpen}
            onOpenChange={(open) => {
              if (!open) {
                setExpertModalState({
                  isOpen: false,
                  mode: "create",
                  expert: null,
                });
              }
            }}
            mode={expertModalState.mode}
            expert={expertModalState.expert}
            onSave={handleSaveExpert}
          />
        </LazyBoundary>
      )}

      {/* Delete User Modal */}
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

export default Profiles;
