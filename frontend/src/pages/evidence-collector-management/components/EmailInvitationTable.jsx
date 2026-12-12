/* eslint-disable react/prop-types */
import DataTable from "@/components/data-table/DataTable";
import { useEffect } from "react";
import { useTableData } from "@/components/data-table/hooks/useTableData";
import CustomBadge from "@/components/custom/CustomBadge";
import UserMiniCard from "@/components/custom/UserMiniCard";
import TableRowActionDropdown from "@/components/custom/TableRowActionDropdown";
import { formatDateWithMonthName } from "@/utils/dateFormatter";
import {
  getEvidenceCollectorInvitations,
  sendAgentEmail,
} from "@/services/evidenceCollectorService";
import {
  getSendStatusFilterLabel,
  LABELS,
  STATUS_FAILED,
  STATUS_SENT,
} from "@/utils/commonUtils";
import { toast } from "sonner";

export default function EmailInvitationTable({
  setIsEmailModalOpen,
  refreshTrigger,
  canManage = false,
  isOperationsLocked = false,
  lockReason = "",
  mergeId,
}) {
  const { tableProps, onFilterChange, refetch } = useTableData(
    getEvidenceCollectorInvitations,
    {
      defaultLimit: 10,
      defaultSortBy: "sent_at",
      defaultSortOrder: "desc",
      emptyMessage: "No collector invitations history found",
    }
  );

  useEffect(() => {
    if (refreshTrigger) void refetch();
  }, [refreshTrigger]); // eslint-disable-line react-hooks/exhaustive-deps

  /* ---------------- HANDLERS ---------------- */
  const handleEmailStatusFilter = (status) => {
    onFilterChange("send_status", status);
  };

  const handleResendEmail = async (row) => {
    if (isOperationsLocked) {
      toast.error(
        lockReason ||
          "Evidence Collector operations are disabled because no active assigned framework is available."
      );
      return;
    }
    const email = row?.reciever_email || row?.email;
    const name = row?.reciever_name || row?.client_name;

    if (!email || !name) {
      toast.error("Email or name not found");
      return;
    }

    try {
      const res = await sendAgentEmail({
        reciever_email: email,
        reciever_name: name,
        merge_id: mergeId,
      });
      toast.success(res?.message || "Email resent successfully");
      void refetch();
    } catch (err) {
      toast.error(err.message || "Failed to resend email");
    }
  };

  const columns = [
    {
      key: "name",
      label: "Receiver",
      sortable: false,
      render: (_, row) => (
        <UserMiniCard
          name={row?.reciever_name || row?.client_name}
          email={row?.reciever_email || row?.email}
        />
      ),
    },
    {
      key: "platform",
      label: "Platform",
      sortable: true,
      render: (_, row) => (
        <span className="text-sm whitespace-nowrap">
          {row?.platform || "N/A"}
        </span>
      ),
    },
    {
      key: "hostname",
      label: "Hostname",
      sortable: false,
      render: (_, row) => (
        <span className="text-sm whitespace-nowrap">
          {row?.hostname || "N/A"}
        </span>
      ),
    },
    {
      key: "send_status",
      label: "Status",
      sortable: true,
      render: (_, row) => (
        <CustomBadge
          status={row?.send_status}
          label={row?.send_status}
          size="sm"
        />
      ),
    },
    {
      key: "sent_at",
      label: "Sent At",
      sortable: true,
      render: (_, row) => (
        <span className="text-sm whitespace-nowrap">
          {formatDateWithMonthName(
            row?.sent_at || row?.createdAt || row?.created_at || "N/A"
          )}
        </span>
      ),
    },
    {
      key: "expires_at",
      label: "Expires At",
      sortable: true,
      render: (_, row) => (
        <span className="text-sm whitespace-nowrap">
          {formatDateWithMonthName(row?.expires_at) || "N/A"}
        </span>
      ),
    },
    {
      key: "downloaded_at",
      label: "Downloaded At",
      sortable: true,
      render: (_, row) => (
        <span className="text-sm whitespace-nowrap">
          {formatDateWithMonthName(row?.downloaded_at) || "N/A"}
        </span>
      ),
    },
    {
      key: "claimed_at",
      label: "Claimed At",
      sortable: true,
      render: (_, row) => (
        <span className="text-sm whitespace-nowrap">
          {formatDateWithMonthName(row?.claimed_at) || "N/A"}
        </span>
      ),
    },
    {
      key: "registered_at",
      label: "Registered At",
      sortable: true,
      render: (_, row) => (
        <span className="text-sm whitespace-nowrap">
          {formatDateWithMonthName(row?.registered_at) || "N/A"}
        </span>
      ),
    },
  ];

  const getHeaderActions = () => {
    const urlParams = new URLSearchParams(globalThis.location.search);
    const statusFilter = urlParams.get("send_status") || "";
    return [
      {
        type: "dropdown",
        label: getSendStatusFilterLabel(statusFilter),
        triggerClassName: "w-fit h-8",
        options: [
          { label: "All Status", onClick: () => handleEmailStatusFilter("") },
          {
            label: LABELS[STATUS_SENT],
            onClick: () => handleEmailStatusFilter(STATUS_SENT),
            separatorBefore: true,
          },
          {
            label: LABELS[STATUS_FAILED],
            onClick: () => handleEmailStatusFilter(STATUS_FAILED),
          },
        ],
      },
      canManage && {
        type: "button",
        label: "Deploy Agent",
        icon: "send",
        disabled: isOperationsLocked,
        onClick: () => {
          if (!isOperationsLocked) setIsEmailModalOpen(true);
        },
      },
    ].filter(Boolean);
  };

  const renderRowActions = (row) => {
    const actions = [
      {
        id: `resend-${row?._id || row?.id}`,
        label: "Resend Invite",
        icon: "send",
        disabled: isOperationsLocked,
        onClick: () => handleResendEmail(row),
      },
    ];

    if (!canManage) return null;
    return <TableRowActionDropdown actions={actions} />;
  };

  return (
    <div className="">
      <DataTable
        title="Agent Deployment Status"
        subtitle="Track installation link delivery, downloads, and agent registration."
        iconName="mail"
        iconIndicator={2}
        columns={columns}
        {...tableProps}
        headerActions={getHeaderActions()}
        searchPlaceholder="Search receivers email and devices..."
        entityName="Agent Status"
        rowKey={(row) => row?._id || row?.id}
        renderRowActions={canManage ? renderRowActions : undefined}
      />
    </div>
  );
}
