import { lazy, useState } from "react";
import { useNavigate } from "react-router-dom";
import LazyBoundary from "@/components/custom/LazyBoundary";
import { ROUTES } from "@/routes/constants/route.constant";
import { useTableData } from "@/components/data-table/hooks/useTableData";
import { getAssignmentFrameworks } from "@/services/frameworkAssignmentService";
import DataTable from "@/components/data-table/DataTable";
import CustomBadge from "@/components/custom/CustomBadge";
import UserMiniCard from "@/components/custom/UserMiniCard";
import TableRowActionDropdown from "@/components/custom/TableRowActionDropdown";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import {
  getAssignmentStatusFilterLabel,
  getFinalizationStatusFilterLabel,
  LABELS,
  ROLE_ORG_ADMIN,
  STATUS_ASSIGNED,
  STATUS_FINALIZED,
  STATUS_PENDING,
  STATUS_REVOKED,
} from "@/utils/commonUtils";
import FrameworkMiniCard from "@/components/custom/FrameworkMiniCard";
import PageTitle from "@/components/custom/PageTitle";
import { useAuth } from "@/context/authContext/useAuth";
import { getSubscriptionInfo } from "@/hooks/useSubscriptionStatus";

const AssignmentMembershipModal = lazy(
  () => import("./components/AssignmentMembershipModal")
);

function AssignedFrameworks() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [assignmentForAuditor, setAssignmentForAuditor] = useState(null);
  const { tableProps, refetch, onFilterChange } = useTableData(
    getAssignmentFrameworks,
    {
      defaultLimit: 10,
      defaultSortBy: "assignedAt",
      defaultSortOrder: "desc",
      emptyMessage: "No finalized frameworks are assigned yet",
    }
  );

  const handleFrameworkAssignmentFilter = (assignmentStatus) => {
    onFilterChange("assignmentStatus", assignmentStatus);
  };

  const handleFinalizationFilter = (finalizationStatus) => {
    onFilterChange("finalizationStatus", finalizationStatus);
  };

  /* ---------------- TABLE CONFIG ---------------- */
  const columns = [
    {
      key: "frameworkName",
      label: "Framework Name",
      sortable: false,
      render: (value, row) => (
        <FrameworkMiniCard
          name={row.frameworkName}
          description={row.frameworkVersion}
          link={`/assigned-frameworks/${row.id}`}
        />
      ),
    },
    {
      key: "assignedAuditor",
      label: "Assigned Auditor",
      sortable: false,
      render: (value, row) =>
        row.assignedAuditor?.id ? (
          <UserMiniCard
            name={row.assignedAuditor.name || row.assignedAuditor.id}
            email={row.assignedAuditor.email}
            avatar={row.assignedAuditor.avatar}
          />
        ) : (
          <span className="text-sm font-medium">Unassigned</span>
        ),
    },
    {
      key: "status",
      label: "Status",
      sortable: false,
      render: (value) => <CustomBadge status={value} size="sm" />,
    },
    {
      key: "subscriptionStatus",
      label: "Subscription",
      sortable: false,
      render: (_, row) => {
        const sub = getSubscriptionInfo(row);
        return <CustomBadge status={sub.status} size="sm" />;
      },
    },
    {
      key: "finalization",
      label: "Finalization",
      sortable: false,
      render: (value, row) => (
        <CustomBadge
          size="sm"
          status={getFinalizationLabel(row.finalization)}
        />
      ),
    },
    {
      key: "finalizedAt",
      label: "Finalized At",
      sortable: true,
      render: (value, row) => {
        if (row.finalization.isFinalized === true) {
          return formatDateWithMonthNameAndTime(
            row.finalization.finalizedAt,
            true
          );
        }
        return <span className="text-sm font-medium">N/A</span>;
      },
    },
    {
      key: "assignedBy",
      label: "Assignment By",
      sortable: false,
      render: (value, row) => {
        let user = null;
        if (row.assignmentHistory && row.assignmentHistory.length > 0) {
          const sortedHistory = [...row.assignmentHistory].sort(
            (a, b) => new Date(b.date) - new Date(a.date)
          );
          if (
            row.status === STATUS_REVOKED &&
            sortedHistory[0].action === STATUS_REVOKED
          ) {
            user = sortedHistory[0].by;
          } else {
            const assignedEvents = sortedHistory.filter(
              (e) => e.action === STATUS_ASSIGNED
            );
            if (assignedEvents.length > 0) {
              user = assignedEvents[0].by;
            }
          }
        }

        if (user) {
          return (
            <UserMiniCard
              name={user.name}
              email={user.email}
              avatar={user.avatar}
            />
          );
        }
        return <span className="text-sm font-medium">System</span>;
      },
    },
    {
      key: "assignedAt",
      label: "Assignment At",
      sortable: true,
      render: (value, row) => {
        let date = row.assignedAt;
        if (row.assignmentHistory && row.assignmentHistory.length > 0) {
          const sortedHistory = [...row.assignmentHistory].sort(
            (a, b) => new Date(b.date) - new Date(a.date)
          );
          if (
            row.status === STATUS_REVOKED &&
            sortedHistory[0].action === STATUS_REVOKED
          ) {
            date = sortedHistory[0].date;
          } else {
            const assignedEvents = sortedHistory.filter(
              (e) => e.action === STATUS_ASSIGNED
            );
            if (assignedEvents.length > 0) {
              date = assignedEvents[0].date;
            }
          }
        }
        return formatDateWithMonthNameAndTime(date, true);
      },
    },
  ];

  const renderRowActions = (row) => {
    const actions = [
      {
        id: `view-${row.id}`,
        label: "View Details",
        icon: "eye",
        onClick: () => void navigate(ROUTES.assignedFrameworks.details(row.id)),
      },
    ];
    if (user?.role === ROLE_ORG_ADMIN && row.status !== STATUS_REVOKED) {
      actions.push({
        id: `assign-auditor-${row.id}`,
        label: row.assignedAuditor?.id ? "Reassign Auditor" : "Assign Auditor",
        icon: "users",
        onClick: () => setAssignmentForAuditor(row),
      });
    }

    return <TableRowActionDropdown actions={actions} />;
  };

  const getHeaderActions = () => {
    const urlParams = new URLSearchParams(globalThis.location.search);
    const assignmentFrameworkStatusFilter =
      urlParams.get("assignmentStatus") || "";
    const finalizationStatusFilter = urlParams.get("finalizationStatus") || "";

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
        label: getFinalizationStatusFilterLabel(finalizationStatusFilter),
        triggerClassName: "w-fit",
        options: [
          {
            label: "All Status",
            onClick: () => handleFinalizationFilter(""),
          },
          {
            label: LABELS[STATUS_FINALIZED],
            separatorBefore: true,
            onClick: () => handleFinalizationFilter(STATUS_FINALIZED),
          },
          {
            label: LABELS[STATUS_PENDING],
            onClick: () => handleFinalizationFilter(STATUS_PENDING),
          },
        ],
      },
    ].filter(Boolean);
  };

  /* ---------------- UI ---------------- */
  return (
    <div className="my-2">
      <PageTitle title="Framework Assignments" />
      <DataTable
        entityName="Framework Assignments"
        columns={columns}
        {...tableProps}
        renderRowActions={renderRowActions}
        headerActions={getHeaderActions()}
        searchPlaceholder="Search by framework name or code..."
      />
      {assignmentForAuditor && (
        <LazyBoundary fallback={null}>
          <AssignmentMembershipModal
            assignment={assignmentForAuditor}
            membershipType="primary_auditor"
            onClose={() => setAssignmentForAuditor(null)}
            onSuccess={refetch}
          />
        </LazyBoundary>
      )}
    </div>
  );
}

function getFinalizationLabel(finalization = {}) {
  if (finalization.isFinalized) return LABELS[STATUS_FINALIZED];
  if (finalization.approvalStatus === "pending_expert_approval") {
    return "Pending Expert Approval";
  }
  return LABELS[STATUS_PENDING];
}

export default AssignedFrameworks;
