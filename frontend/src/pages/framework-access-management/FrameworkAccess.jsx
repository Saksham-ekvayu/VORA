/* eslint-disable react/prop-types */

import { lazy, useState } from "react";

import { toast } from "sonner";
import {
  getAdminFrameworkAccess,
  approveFrameworkAccessRequest,
  rejectFrameworkAccessRequest,
  revokeFrameworkAccess,
  deleteFrameworkAccess,
  assignFrameworkAccess,
} from "@/services/adminService";
import DataTable from "@/components/data-table/DataTable";
import LazyBoundary from "@/components/custom/LazyBoundary";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";

const AccessViewModal = lazy(() => import("./components/AccessViewModal"));
const ManageAccessModal = lazy(() => import("./components/ManageAccessModal"));
const GiveFrameworkAccessModal = lazy(
  () => import("./components/GiveFrameworkAccessModal")
);
import UserMiniCard from "@/components/custom/UserMiniCard";
import CustomBadge from "@/components/custom/CustomBadge";
import FrameworkMiniCard from "@/components/custom/FrameworkMiniCard";
import TableRowActionDropdown from "@/components/custom/TableRowActionDropdown";
import { useTableData } from "@/components/data-table/hooks/useTableData";
import {
  getAccessStatusFilterLabel,
  ROLE_GLOBAL_EXPERT,
  LABELS,
  STATUS_APPROVED,
  STATUS_PENDING,
  STATUS_REJECTED,
  STATUS_REVOKED,
} from "@/utils/commonUtils";
import PageTitle from "@/components/custom/PageTitle";

function FrameworkAccess() {
  const [viewModalState, setViewModalState] = useState({
    isOpen: false,
    accessRecord: null,
  });

  const [approveModalState, setApproveModalState] = useState({
    isOpen: false,
    accessRecord: null,
  });

  const [rejectModalState, setRejectModalState] = useState({
    isOpen: false,
    accessRecord: null,
  });

  const [revokeModalState, setRevokeModalState] = useState({
    isOpen: false,
    accessRecord: null,
  });

  const [deleteModalState, setDeleteModalState] = useState({
    isOpen: false,
    accessRecord: null,
  });

  const [giveAccessModalState, setGiveAccessModalState] = useState({
    isOpen: false,
  });

  const [loadingStates, setLoadingStates] = useState({});

  // Use custom hook for table data management
  const { tableProps, onFilterChange, refetch } = useTableData(
    getAdminFrameworkAccess,
    {
      defaultLimit: 10,
      defaultSortBy: "updatedAt",
      defaultSortOrder: "desc",
      emptyMessage: "No framework access records found",
    }
  );

  /* ---------------- HANDLERS ---------------- */
  const handleStatusFilter = (status) => {
    onFilterChange("status", status);
  };

  /* ---------------- APPROVE ACCESS ---------------- */
  const handleApproveAccess = async () => {
    try {
      const accessRecord = approveModalState.accessRecord;
      const requestId = accessRecord?.id;

      if (!requestId) {
        toast.error("Invalid access record. Cannot approve access.");
        return;
      }

      const response = await approveFrameworkAccessRequest(requestId);
      if (response?.success === false) {
        throw new Error(response?.message || "Failed to approve access");
      }
      toast.success(
        response?.message || "Framework access approved successfully"
      );
      setApproveModalState({ isOpen: false, accessRecord: null });
      refetch();
    } catch (e) {
      console.error("Approve access error:", e);
      throw e;
    }
  };

  /* ---------------- REJECT ACCESS ---------------- */
  const handleRejectAccess = async () => {
    try {
      const accessRecord = rejectModalState.accessRecord;
      const requestId = accessRecord?.id;

      if (!requestId) {
        toast.error("Invalid access record. Cannot reject access.");
        return;
      }

      const response = await rejectFrameworkAccessRequest(requestId);
      if (response?.success === false) {
        throw new Error(response?.message || "Failed to reject access");
      }
      toast.success(
        response?.message || "Framework access rejected successfully"
      );
      setRejectModalState({ isOpen: false, accessRecord: null });
      refetch();
    } catch (e) {
      console.error("Reject access error:", e);
      throw e;
    }
  };

  /* ---------------- REVOKE ACCESS ---------------- */
  const handleRevokeAccess = async () => {
    try {
      const accessRecord = revokeModalState.accessRecord;
      const expertId = accessRecord?.accessTo?.id;
      const frameworkId = accessRecord?.frameworkCategory?.frameworkId;

      if (!expertId || !frameworkId) {
        toast.error("Invalid expert or framework information");
        return;
      }

      const response = await revokeFrameworkAccess(expertId, frameworkId);
      if (response?.success === false) {
        throw new Error(response?.message || "Failed to revoke access");
      }
      toast.success(
        response?.message || "Framework access revoked successfully"
      );
      setRevokeModalState({ isOpen: false, accessRecord: null });
      refetch();
    } catch (e) {
      console.error("Revoke access error:", e);
      throw e;
    }
  };

  /* ---------------- DELETE ACCESS ---------------- */
  const handleDeleteAccess = async () => {
    try {
      const accessRecord = deleteModalState.accessRecord;
      const accessId = accessRecord?.id;

      if (!accessId) {
        toast.error("Invalid access record information");
        return;
      }

      const response = await deleteFrameworkAccess(accessId);
      if (response?.success === false) {
        throw new Error(response?.message || "Failed to delete access");
      }
      toast.success(
        response?.message || "Framework access deleted successfully"
      );
      setDeleteModalState({ isOpen: false, accessRecord: null });
      refetch();
    } catch (e) {
      console.error("Delete access error:", e);
      throw e;
    }
  };

  /* ---------------- GIVE ACCESS SUCCESS ---------------- */
  const handleGiveAccessSuccess = () => {
    setGiveAccessModalState({ isOpen: false });
    refetch();
  };

  /* ---------------- GIVE ACCESS FROM DROPDOWN ---------------- */
  const handleGiveAccessFromDropdown = async (row) => {
    const expertId = row?.accessTo?.id;
    const frameworkCategoryId = row?.frameworkCategory?.frameworkId;

    if (!expertId || !frameworkCategoryId) {
      toast.error("Invalid expert or framework information");
      return;
    }

    const loadingKey = `give-access-${row.id}`;
    setLoadingStates((prev) => ({ ...prev, [loadingKey]: true }));

    try {
      const response = await assignFrameworkAccess(expertId, [
        frameworkCategoryId,
      ]);
      toast.success(
        response.message || "Framework access assigned successfully"
      );
      refetch();
    } catch (e) {
      toast.error(e.message || "Failed to assign framework access");
    } finally {
      setLoadingStates((prev) => ({ ...prev, [loadingKey]: false }));
    }
  };

  /* ---------------- TABLE CONFIG ---------------- */
  const columns = [
    {
      key: "accessTo",
      label: LABELS[ROLE_GLOBAL_EXPERT],
      sortable: false,
      render: (value, row) => (
        <UserMiniCard
          name={row.accessTo?.name}
          email={row.accessTo?.email}
          avatar={row.accessTo?.avatar}
          link={`/profiles/${row.accessTo?.id}`}
        />
      ),
    },
    {
      key: "frameworkCategory.frameworkCategoryName",
      label: "Framework",
      sortable: false,
      render: (value, row) => (
        <FrameworkMiniCard
          name={row.frameworkCategory?.frameworkCategoryName}
          description={row.frameworkCategory?.frameworkCode}
        />
      ),
    },
    {
      key: "frameworkCategory.isActive",
      label: "Category Status",
      sortable: false,
      render: (value, row) => {
        const isActive = row?.frameworkCategory?.isActive
          ? "active"
          : "inactive";

        return <CustomBadge status={isActive} />;
      },
    },
    {
      key: "status",
      label: "Status",
      sortable: false,
      render: (value) => {
        return <CustomBadge status={value} />;
      },
    },
    {
      key: "actionBy",
      label: "Action By",
      sortable: false,
      render: (value, row) => {
        if (row.status === STATUS_APPROVED && row.approval?.approvedBy) {
          return (
            <UserMiniCard
              name={row.approval.approvedBy.name}
              email={row.approval.approvedBy.email}
              avatar={row.approval.approvedBy.avatar}
            />
          );
        } else if (
          row.status === STATUS_REJECTED &&
          row.rejection?.rejectedBy
        ) {
          return (
            <UserMiniCard
              name={row.rejection.rejectedBy.name}
              email={row.rejection.rejectedBy.email}
              avatar={row.rejection.rejectedBy.avatar}
            />
          );
        } else if (row.status === STATUS_REVOKED && row.revocation?.revokedBy) {
          return (
            <UserMiniCard
              name={row.revocation.revokedBy.name}
              email={row.revocation.revokedBy.email}
              avatar={row.revocation.revokedBy.avatar}
            />
          );
        } else if (row.status === STATUS_PENDING) {
          return (
            <UserMiniCard
              name={LABELS[STATUS_PENDING]}
              email="Awaiting admin action"
              icon="clock"
              isRequestPending={true}
            />
          );
        }
        return <span className="text-muted-foreground text-sm">—</span>;
      },
    },
    {
      key: "actionDate",
      label: "Action On",
      sortable: false,
      render: (value, row) => {
        let date = null;
        if (row.status === STATUS_APPROVED && row.approval?.approvedAt) {
          date = row.approval.approvedAt;
        } else if (
          row.status === STATUS_REJECTED &&
          row.rejection?.rejectedAt
        ) {
          date = row.rejection.rejectedAt;
        } else if (row.status === STATUS_REVOKED && row.revocation?.revokedAt) {
          date = row.revocation.revokedAt;
        } else if (row.status === STATUS_PENDING) {
          date = row.createdAt;
        }

        return date ? (
          formatDateWithMonthNameAndTime(date, true)
        ) : (
          <span className="text-muted-foreground text-sm">—</span>
        );
      },
    },
  ];

  const renderRowActions = (row) => {
    const isPending = row.status === STATUS_PENDING;
    const isApproved = row.status === STATUS_APPROVED;
    const isRejected = row.status === STATUS_REJECTED;
    const isRevoked = row.status === STATUS_REVOKED;
    const loadingKey = `give-access-${row.id}`;
    const isGivingAccess = loadingStates[loadingKey];

    const actions = [
      {
        id: `view-${row.id}`,
        label: "View Details",
        icon: "eye",
        onClick: () => setViewModalState({ isOpen: true, accessRecord: row }),
      },
    ];

    if (isPending) {
      actions.push(
        {
          id: `approve-${row.id}`,
          label: "Approve Access",
          icon: "check",
          variant: "primary",
          onClick: () =>
            setApproveModalState({ isOpen: true, accessRecord: row }),
        },
        {
          id: `reject-${row.id}`,
          label: "Reject Access",
          icon: "close",
          variant: "destructive",
          onClick: () =>
            setRejectModalState({ isOpen: true, accessRecord: row }),
        }
      );
    }

    if (isApproved) {
      actions.push({
        id: `revoke-${row.id}`,
        label: "Revoke Access",
        icon: "ban",
        variant: "destructive",
        onClick: () => setRevokeModalState({ isOpen: true, accessRecord: row }),
      });
    }

    if (isRejected || isRevoked) {
      actions.push(
        {
          id: `give-access-${row.id}`,
          label: isGivingAccess ? "Giving Access..." : "Give Access",
          icon: isGivingAccess ? "loader" : "plus",
          onClick: () => handleGiveAccessFromDropdown(row),
          disabled: isGivingAccess,
        },
        {
          id: `delete-${row.id}`,
          label: "Delete Access",
          icon: "delete",
          variant: "destructive",
          onClick: () =>
            setDeleteModalState({ isOpen: true, accessRecord: row }),
        }
      );
    }

    return <TableRowActionDropdown actions={actions} />;
  };

  const getHeaderActions = () => {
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
      {
        type: "button",
        label: "Give Framework Access",
        icon: "plus",
        onClick: () => setGiveAccessModalState({ isOpen: true }),
      },
    ];
  };

  /* ---------------- UI ---------------- */
  return (
    <div className="my-2">
      <PageTitle title="Framework Access" />
      {/* Data Table */}
      <DataTable
        entityName="Access Records"
        columns={columns}
        {...tableProps}
        renderRowActions={renderRowActions}
        headerActions={getHeaderActions()}
        searchPlaceholder="Search expert, framework, status..."
      />

      {viewModalState.isOpen && viewModalState.accessRecord && (
        <LazyBoundary fallback={null}>
          <AccessViewModal
            accessRecord={viewModalState.accessRecord}
            onClose={() =>
              setViewModalState({ isOpen: false, accessRecord: null })
            }
          />
        </LazyBoundary>
      )}

      {approveModalState.isOpen && approveModalState.accessRecord && (
        <LazyBoundary fallback={null}>
          <ManageAccessModal
            type="approve"
            accessRecord={approveModalState.accessRecord}
            onConfirm={handleApproveAccess}
            onCancel={() =>
              setApproveModalState({ isOpen: false, accessRecord: null })
            }
          />
        </LazyBoundary>
      )}

      {rejectModalState.isOpen && rejectModalState.accessRecord && (
        <LazyBoundary fallback={null}>
          <ManageAccessModal
            type="reject"
            accessRecord={rejectModalState.accessRecord}
            onConfirm={handleRejectAccess}
            onCancel={() =>
              setRejectModalState({ isOpen: false, accessRecord: null })
            }
          />
        </LazyBoundary>
      )}

      {revokeModalState.isOpen && revokeModalState.accessRecord && (
        <LazyBoundary fallback={null}>
          <ManageAccessModal
            type="revoke"
            accessRecord={revokeModalState.accessRecord}
            onConfirm={handleRevokeAccess}
            onCancel={() =>
              setRevokeModalState({ isOpen: false, accessRecord: null })
            }
          />
        </LazyBoundary>
      )}

      {deleteModalState.isOpen && deleteModalState.accessRecord && (
        <LazyBoundary fallback={null}>
          <ManageAccessModal
            type="delete"
            accessRecord={deleteModalState.accessRecord}
            onConfirm={handleDeleteAccess}
            onCancel={() =>
              setDeleteModalState({ isOpen: false, accessRecord: null })
            }
          />
        </LazyBoundary>
      )}

      {giveAccessModalState.isOpen && (
        <LazyBoundary fallback={null}>
          <GiveFrameworkAccessModal
            isOpen={giveAccessModalState.isOpen}
            onSuccess={handleGiveAccessSuccess}
            onClose={() => setGiveAccessModalState({ isOpen: false })}
          />
        </LazyBoundary>
      )}
    </div>
  );
}

export default FrameworkAccess;
