/* eslint-disable react/prop-types */

import { lazy, useState } from "react";

import { toast } from "sonner";
import DataTable from "@/components/data-table/DataTable";
import LazyBoundary from "@/components/custom/LazyBoundary";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import {
  getSubscriptionInfo,
  SUBSCRIPTION_STATUS,
} from "@/hooks/useSubscriptionStatus";

const AssignFrameworkModal = lazy(
  () => import("./components/AssignFrameworkModal")
);
const RevokeAssignmentModal = lazy(
  () => import("./components/RevokeAssignmentModal")
);
const AssignmentViewModal = lazy(
  () => import("./components/AssignmentViewModal")
);
const RenewSubscriptionModal = lazy(
  () => import("./components/RenewSubscriptionModal")
);
const ReassignFrameworkModal = lazy(
  () => import("./components/ReassignFrameworkModal")
);
import UserMiniCard from "@/components/custom/UserMiniCard";
import CustomBadge from "@/components/custom/CustomBadge";
import TableRowActionDropdown from "@/components/custom/TableRowActionDropdown";
import { useTableData } from "@/components/data-table/hooks/useTableData";
import {
  getAssignmentStatusFilterLabel,
  getSubscriptionStatusFilterLabel,
  STATUS_ASSIGNED,
  STATUS_REVOKED,
} from "@/utils/commonUtils";
import {
  getFrameworkAssignments,
  revokeFrameworkAssignment,
  deleteFrameworkAssignment,
  assignFrameworksToOrganizations,
} from "@/services/adminService";
import FrameworkMiniCard from "@/components/custom/FrameworkMiniCard";
import PageTitle from "@/components/custom/PageTitle";

function FrameworkAssignment() {
  const [assignModalOpen, setAssignModalOpen] = useState(false);

  const [viewModalState, setViewModalState] = useState({
    isOpen: false,
    assignment: null,
  });
  const [renewModalState, setRenewModalState] = useState({
    isOpen: false,
    assignment: null,
  });

  const [revokeModalState, setRevokeModalState] = useState({
    isOpen: false,
    assignment: null,
  });

  const [deleteModalState, setDeleteModalState] = useState({
    isOpen: false,
    assignment: null,
  });
  const [reassignModalState, setReassignModalState] = useState({
    isOpen: false,
    assignment: null,
  });

  // Use custom hook for table data management
  const { tableProps, onFilterChange, refetch } = useTableData(
    getFrameworkAssignments,
    {
      defaultLimit: 10,
      defaultSortBy: "createdAt",
      defaultSortOrder: "desc",
      emptyMessage: "No framework assignments found",
    }
  );

  /* ---------------- HANDLERS ---------------- */
  const handleFrameworkAssignmentFilter = (assignmentStatus) => {
    onFilterChange("assignmentStatus", assignmentStatus);
  };

  const handleSubscriptionStatusFilter = (subscriptionStatus) => {
    onFilterChange("subscriptionStatus", subscriptionStatus);
  };

  /* ---------------- REVOKE ---------------- */
  const handleRevokeAssignment = async () => {
    const assignment = revokeModalState.assignment;
    const organizationId = assignment?.organization?.id;
    const frameworkId = assignment?.frameworkId;

    if (!organizationId || !frameworkId) {
      toast.error("Invalid assignment record. Cannot revoke.");
      return;
    }

    const response = await revokeFrameworkAssignment(
      organizationId,
      frameworkId
    );
    if (response?.success === false) {
      throw new Error(response.message || "Failed to revoke assignment");
    }
    toast.success(response.message);
    setRevokeModalState({ isOpen: false, assignment: null });
    refetch();
  };

  /* ---------------- DELETE ---------------- */
  const handleDeleteAssignment = async () => {
    const assignment = deleteModalState.assignment;
    const assignmentId = assignment?.id;

    if (!assignmentId) {
      toast.error("Invalid assignment record. Cannot delete.");
      return;
    }

    try {
      const response = await deleteFrameworkAssignment(assignmentId);
      if (response?.success === false) {
        throw new Error(response.message || "Failed to delete assignment");
      }
      toast.success(
        response.message || "Framework assignment deleted successfully"
      );
      setDeleteModalState({ isOpen: false, assignment: null });
      refetch();
    } catch (e) {
      console.error("Delete assignment error:", e);
      throw e;
    }
  };

  /* ---------------- REASSIGN ---------------- */
  const handleReassignAssignment = async (period) => {
    const row = reassignModalState.assignment;
    const organizationId = row?.organization?.id;
    const tenantId = row?.tenantId;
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
    refetch();
  };

  /* ---------------- TABLE CONFIG ---------------- */
  const columns = [
    {
      key: "organization.name",
      label: "Organization",
      sortable: false,
      render: (value, row) => (
        <UserMiniCard
          name={row.organization?.name}
          email={row.organization?.email}
          avatar={row.organization?.avatar}
          link={`/organizations/${row.organization?.id}`}
        />
      ),
    },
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
      key: "assignmentHistory.assignedBy",
      label: "Assignment By",
      sortable: false,
      render: (value, row) => {
        const assignedEvent = [...(row.assignmentHistory || [])]
          .sort((a, b) => new Date(b.date) - new Date(a.date))
          .find((e) => e.action === STATUS_ASSIGNED);

        return assignedEvent?.by?.name ? (
          <UserMiniCard
            name={assignedEvent.by.name}
            email={assignedEvent.by.email}
            avatar={assignedEvent.by.avatar}
          />
        ) : (
          <span className="text-muted-foreground text-sm">—</span>
        );
      },
    },
    {
      key: "assignmentHistory.assignedAt",
      label: "Assignment At",
      sortable: false,
      render: (value, row) => {
        const assignedEvent = [...(row.assignmentHistory || [])]
          .sort((a, b) => new Date(b.date) - new Date(a.date))
          .find((e) => e.action === STATUS_ASSIGNED);

        return assignedEvent?.date ? (
          formatDateWithMonthNameAndTime(assignedEvent.date, true)
        ) : (
          <span className="text-muted-foreground text-sm">—</span>
        );
      },
    },
  ];

  const renderRowActions = (row) => {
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
          onClick: () => setRenewModalState({ isOpen: true, assignment: row }),
        });
      }
      actions.push({
        id: `revoke-${row.id}`,
        label: "Revoke Assignment",
        icon: "ban",
        variant: "destructive",
        onClick: () => setRevokeModalState({ isOpen: true, assignment: row }),
      });
    }

    if (row.status === STATUS_REVOKED) {
      actions.push(
        {
          id: `reassign-${row.id}`,
          label: "Reassign Framework",
          icon: "refresh",
          onClick: () =>
            setReassignModalState({ isOpen: true, assignment: row }),
        },
        {
          id: `delete-${row.id}`,
          label: "Delete Assignment",
          icon: "delete",
          variant: "destructive",
          onClick: () => setDeleteModalState({ isOpen: true, assignment: row }),
        }
      );
    }

    return <TableRowActionDropdown actions={actions} />;
  };

  const getHeaderActions = () => {
    const urlParams = new URLSearchParams(globalThis.location.search);
    const assignmentFrameworkStatusFilter =
      urlParams.get("assignmentStatus") || "";
    const subscriptionStatusFilter = urlParams.get("subscriptionStatus") || "";

    return [
      {
        type: "dropdown",
        label: getAssignmentStatusFilterLabel(assignmentFrameworkStatusFilter),
        triggerClassName: "w-fit",
        options: [
          {
            label: "All Status",
            onClick: () => handleFrameworkAssignmentFilter(""),
          },
          ...[STATUS_ASSIGNED, STATUS_REVOKED].map((s, idx) => ({
            label: s,
            onClick: () => handleFrameworkAssignmentFilter(s),
            separatorBefore: idx === 0,
          })),
        ],
      },
      {
        type: "dropdown",
        label: getSubscriptionStatusFilterLabel(subscriptionStatusFilter),
        triggerClassName: "w-fit",
        options: [
          {
            label: "All Subscriptions",
            onClick: () => handleSubscriptionStatusFilter(""),
          },
          ...Object.values(SUBSCRIPTION_STATUS).map((status, idx) => ({
            label: getSubscriptionStatusFilterLabel(status),
            onClick: () => handleSubscriptionStatusFilter(status),
            separatorBefore: idx === 0,
          })),
        ],
      },
      {
        type: "button",
        label: "Assign Frameworks",
        icon: "plus",
        onClick: () => setAssignModalOpen(true),
      },
    ];
  };

  /* ---------------- UI ---------------- */
  return (
    <div className="my-2 space-y-8">
      <PageTitle title="Framework Assignments" />
      <DataTable
        entityName="Assignments"
        columns={columns}
        {...tableProps}
        renderRowActions={renderRowActions}
        headerActions={getHeaderActions()}
        searchPlaceholder="Search organization or framework..."
      />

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

      {renewModalState.isOpen && renewModalState.assignment && (
        <LazyBoundary fallback={null}>
          <RenewSubscriptionModal
            isOpen={renewModalState.isOpen}
            assignment={renewModalState.assignment}
            onClose={() =>
              setRenewModalState({ isOpen: false, assignment: null })
            }
            onSuccess={() => refetch()}
          />
        </LazyBoundary>
      )}

      {assignModalOpen && (
        <LazyBoundary fallback={null}>
          <AssignFrameworkModal
            isOpen={assignModalOpen}
            onSuccess={() => {
              setAssignModalOpen(false);
              refetch();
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

      {deleteModalState.isOpen && deleteModalState.assignment && (
        <LazyBoundary fallback={null}>
          <RevokeAssignmentModal
            type="delete"
            assignment={deleteModalState.assignment}
            onConfirm={handleDeleteAssignment}
            onCancel={() =>
              setDeleteModalState({ isOpen: false, assignment: null })
            }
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
    </div>
  );
}

export default FrameworkAssignment;
