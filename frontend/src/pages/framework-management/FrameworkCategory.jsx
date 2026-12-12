/* eslint-disable react/prop-types */

import { lazy, useState } from "react";

import { getFrameworkCategory } from "@/services/frameworkService";
import LazyBoundary from "@/components/custom/LazyBoundary";
import TableRowActionDropdown from "@/components/custom/TableRowActionDropdown";

const RequestAccessModal = lazy(
  () => import("./components/RequestAccessModal")
);
import { useTableData } from "@/components/data-table/hooks/useTableData";
import DataTable from "@/components/data-table/DataTable";
import CustomBadge from "@/components/custom/CustomBadge";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import {
  createActiveStatusFilterAction,
  getAccessStatusFilterLabel,
  getRequestActionIcon,
  getRequestActionLabel,
  STATUS_PENDING,
  STATUS_APPROVED,
  STATUS_REJECTED,
  STATUS_REVOKED,
  LABELS,
} from "@/utils/commonUtils";
import FrameworkMiniCard from "@/components/custom/FrameworkMiniCard";
import PageTitle from "@/components/custom/PageTitle";

function FrameworkCategory() {
  const [requestModalState, setRequestModalState] = useState({
    isOpen: false,
    framework: null,
  });

  // Use custom hook for table data management
  const { tableProps, onFilterChange, refetch } = useTableData(
    getFrameworkCategory,
    {
      defaultLimit: 10,
      defaultSortBy: "createdAt",
      defaultSortOrder: "desc",
      emptyMessage: "No framework category found",
    }
  );

  /* ---------------- HANDLERS ---------------- */
  const handleStatusFilter = (status) => {
    onFilterChange("isActive", status);
  };

  const handleAccessStatusFilter = (status) => {
    onFilterChange("accessStatus", status);
  };

  /* ---------------- REQUEST ACCESS HANDLERS ---------------- */
  const handleRequestAccessSuccess = () => {
    refetch();
    setRequestModalState({ isOpen: false, framework: null });
  };

  /* ---------------- TABLE CONFIG ---------------- */
  const columns = [
    {
      key: "frameworkCategoryName",
      label: "Framework Category",
      sortable: true,
      render: (value, row) => (
        <FrameworkMiniCard
          name={row.frameworkCategoryName}
          description={row.code}
        />
      ),
    },
    {
      key: "description",
      label: "Description",
      sortable: false,
      render: (value) => (
        <span className="block w-96 max-w-full text-xs line-clamp-2 whitespace-normal wrap-break-word">
          {value || "No description provided"}
        </span>
      ),
    },
    {
      key: "isActive",
      label: "Status",
      sortable: true,
      render: (value) => (
        <CustomBadge size="sm" isActive={value} className="w-fit" />
      ),
    },
    {
      key: "requestStatus",
      label: "Access Status",
      sortable: false,
      align: "center",
      render: (value) => {
        if (!value)
          return <span className="text-muted-foreground text-sm">N/A</span>;

        return <CustomBadge size="sm" status={value} className="w-fit" />;
      },
    },
    {
      key: "createdAt",
      label: "Created At",
      sortable: true,
      render: (value) => formatDateWithMonthNameAndTime(value, true),
    },
  ];

  const renderRowActions = (row) => {
    const isActive = row.isActive;
    const hasRequested = row.hasRequested;
    const requestStatus = row.requestStatus;

    // Allow requesting if not requested or if revoked / rejected
    const canRequest =
      !hasRequested ||
      requestStatus === STATUS_REVOKED ||
      requestStatus === STATUS_REJECTED;
    const isDisabled = !isActive || !canRequest;

    const actions = [
      {
        id: `request-${row.id}`,
        label: getRequestActionLabel(requestStatus, hasRequested),
        icon: getRequestActionIcon(requestStatus, hasRequested),
        className:
          hasRequested && requestStatus !== STATUS_REVOKED
            ? "text-muted-foreground"
            : "",
        disabled: isDisabled,
        onClick: () => {
          if (!isDisabled) {
            setRequestModalState({ isOpen: true, framework: row });
          }
        },
      },
    ];

    return <TableRowActionDropdown actions={actions} />;
  };

  const getHeaderActions = () => {
    const urlParams = new URLSearchParams(globalThis.location.search);
    const statusFilter = urlParams.get("isActive") || "";
    const accessStatusFilter = urlParams.get("accessStatus") || "";

    return [
      createActiveStatusFilterAction(statusFilter, handleStatusFilter),
      {
        type: "dropdown",
        label: getAccessStatusFilterLabel(accessStatusFilter),
        triggerClassName: "w-fit",
        options: [
          { label: "All Status", onClick: () => handleAccessStatusFilter("") },
          {
            label: LABELS[STATUS_PENDING],
            onClick: () => handleAccessStatusFilter(STATUS_PENDING),
            separatorBefore: true,
          },
          {
            label: LABELS[STATUS_APPROVED],
            onClick: () => handleAccessStatusFilter(STATUS_APPROVED),
          },
          {
            label: LABELS[STATUS_REJECTED],
            onClick: () => handleAccessStatusFilter(STATUS_REJECTED),
          },
          {
            label: LABELS[STATUS_REVOKED],
            onClick: () => handleAccessStatusFilter(STATUS_REVOKED),
          },
        ],
      },
    ];
  };

  /* ---------------- UI ---------------- */
  return (
    <div className="my-2">
      <PageTitle title="Framework Categories" />
      <DataTable
        entityName="Framework Categories"
        columns={columns}
        {...tableProps}
        headerActions={getHeaderActions()}
        renderRowActions={renderRowActions}
        searchPlaceholder="Filter categories by name or code..."
      />

      {/* Request Access Modal */}
      {requestModalState.isOpen && requestModalState.framework && (
        <LazyBoundary fallback={null}>
          <RequestAccessModal
            framework={requestModalState.framework}
            onSuccess={handleRequestAccessSuccess}
            onClose={() =>
              setRequestModalState({ isOpen: false, framework: null })
            }
          />
        </LazyBoundary>
      )}
    </div>
  );
}

export default FrameworkCategory;
