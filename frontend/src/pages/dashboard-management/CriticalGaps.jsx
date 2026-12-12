import { Link, useNavigate } from "react-router-dom";
import useDeploymentFrameworkRoutes from "@/hooks/useDeploymentFrameworkRoutes";
import { ROUTES } from "@/routes/constants/route.constant";

import DataTable from "@/components/data-table/DataTable";
import CustomBadge from "@/components/custom/CustomBadge";
import Icon from "@/components/custom/icon/Icon";
import { useHeaderTitle } from "@/hooks/useHeaderTitle";
import { Button } from "@/components/ui/button";
import { useTableData } from "@/components/data-table/hooks/useTableData";
import { getInternalAuditorCriticalGaps } from "@/services/dashboardService";
import FrameworkMiniCard from "@/components/custom/FrameworkMiniCard";
import { capitalizeFirstLetter } from "@/utils/stringUtils";
import { HIGH, MEDIUM, LOW, getSeverityFilterLabel } from "@/utils/commonUtils";
import PageTitle from "@/components/custom/PageTitle";

// ─── Stat Box ─────────────────────────────────────────────────────────────────

function StatBox({ label, value, valueColor }) {
  return (
    <div className="flex items-center gap-2.5 px-3 py-1.5 rounded border border-border bg-card shadow-sm">
      <span className="text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
        {label}
      </span>
      <span className="w-px h-3.5 bg-border" />
      <span className={`text-sm font-extrabold ${valueColor}`}>{value}</span>
    </div>
  );
}

// ─── Main Page ────────────────────────────────────────────────────────────────

export default function CriticalGaps() {
  useHeaderTitle("critical-gaps", "Critical Gaps");

  const navigate = useNavigate();
  const deploymentFrameworkRoutes = useDeploymentFrameworkRoutes();

  const {
    data: rawData,
    pagination,
    tableProps,
    onFilterChange,
  } = useTableData(getInternalAuditorCriticalGaps, {
    defaultLimit: 10,
    defaultSortBy: "gap_score",
    defaultSortOrder: "desc",
    emptyMessage: "No gaps found",
  });

  /* ---------------- HANDLERS ---------------- */
  const handleSeverityFilter = (status) => {
    onFilterChange("severityFilter", status);
  };

  const tableData = Array.isArray(rawData) ? [] : rawData?.results || [];
  const stats = (Array.isArray(rawData) ? null : rawData?.stats) || {
    priorities: { high: 0, medium: 0, low: 0 },
  };

  const priorityPills = [
    {
      label: "High Priority",
      value: stats.priorities.high,
      color: "text-red-400",
    },
    {
      label: "Medium Priority",
      value: stats.priorities.medium,
      color: "text-amber-400",
    },
    {
      label: "Low Priority",
      value: stats.priorities.low,
      color: "text-emerald-400",
    },
  ];

  // ── Column definitions ──────────────────────────────────────────────────────
  const columns = [
    {
      key: "frameworkVersion",
      label: "Framework",
      sortable: false,
      render: (value, row) => (
        <FrameworkMiniCard
          name={row.frameworkName}
          description={row.frameworkVersion}
          link={deploymentFrameworkRoutes.details(row.id)}
        />
      ),
    },
    {
      key: "controlName",
      label: "Control Name",
      sortable: false,
      render: (value, row) => (
        <div className="max-w-75">
          <Link
            to={deploymentFrameworkRoutes.packageAnalysis(row.id, {
              "package-version": row.packageVersion,
              tab: "gap-analysis",
              control: row.ctrlId,
              ...(row.sectionId ? { section: row.sectionId } : {}),
            })}
            className="inline-block text-wrap hover:underline hover:text-primary line-clamp-2"
            title={value}
          >
            {capitalizeFirstLetter(value)}
          </Link>
        </div>
      ),
    },
    {
      key: "dpName",
      label: "DP Name",
      sortable: false,
      align: "left",
      render: (value) => (
        <div className="max-w-150">
          <span
            className="text-muted-foreground text-wrap line-clamp-2"
            title={value}
          >
            {value}
          </span>
        </div>
      ),
    },
    {
      key: "gap_score",
      label: "Gap Score",
      sortable: false,
      align: "center",
      render: (value) => (
        <span className="font-semibold text-red-400">{value}</span>
      ),
    },
    {
      key: "severity",
      label: "Severity",
      sortable: false,
      align: "right",
      render: (value) => <CustomBadge severity={value} size="xs" />,
    },
  ];

  // ── Header actions ──────────────────────────────────────────────────────────
  const getHeaderActions = () => {
    const urlParams = new URLSearchParams(globalThis.location.search);
    const severityFilter = urlParams.get("severityFilter") || "";
    return [
      {
        type: "dropdown",
        label: getSeverityFilterLabel(severityFilter),
        triggerClassName: "w-fit",
        options: [
          {
            label: "All Severities",
            onClick: () => handleSeverityFilter(""),
          },
          {
            label: HIGH,
            separatorBefore: true,
            onClick: () => handleSeverityFilter(HIGH),
          },
          {
            label: MEDIUM,
            onClick: () => handleSeverityFilter(MEDIUM),
          },
          {
            label: LOW,
            onClick: () => handleSeverityFilter(LOW),
          },
        ],
      },
    ];
  };

  // ── Render ──────────────────────────────────────────────────────────────────
  return (
    <div className="space-y-3 my-2">
      <PageTitle title="Critical Non-Conformances" />
      {/* Hero summary banner */}
      <div className="rounded border border-border bg-linear-to-br from-background to-card p-3 flex flex-col sm:flex-row sm:items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          <p className="text-2xl font-extrabold text-foreground leading-tight">
            <span className="text-red-400">{pagination?.totalItems || 0}</span>{" "}
            <span className="text-base font-semibold">
              Critical Non-Conformances
            </span>
          </p>
          <p className="text-xs text-muted-foreground mt-1 max-w-xl">
            Active control failures exceeding risk tolerance thresholds. Each
            gap requires remediation evidence before the next audit cycle.
          </p>
        </div>

        {/* Right — Button */}
        <div className="flex flex-col items-end gap-2">
          <Button
            size="xs"
            onClick={() => void navigate(ROUTES.compliance.dashboard)}
          >
            <Icon name="chevron-left" size="13px" /> Back to Compliance
            Dashboard
          </Button>
          {/* Priority pills */}
          <div className="flex items-center gap-2 mt-2 flex-wrap">
            {priorityPills.map((p) => (
              <StatBox
                key={p.label}
                label={p.label}
                value={p.value}
                valueColor={p.color}
              />
            ))}
          </div>
        </div>
      </div>

      {/* DataTable — All Active Gaps */}
      <DataTable
        entityName="Gaps"
        columns={columns}
        {...tableProps}
        data={tableData}
        rowKey={(row) => `${row.id}-${row.ctrlId}-${row.dpId}`}
        headerActions={getHeaderActions()}
        searchPlaceholder="Search framework, version, control name or dp name..."
      />
    </div>
  );
}
