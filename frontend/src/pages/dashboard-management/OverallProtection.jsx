import { useNavigate } from "react-router-dom";
import useDeploymentFrameworkRoutes from "@/hooks/useDeploymentFrameworkRoutes";
import { ROUTES } from "@/routes/constants/route.constant";

import DataTable from "@/components/data-table/DataTable";
import Icon from "@/components/custom/icon/Icon";
import { useHeaderTitle } from "@/hooks/useHeaderTitle";
import { Button } from "@/components/ui/button";
import { useTableData } from "@/components/data-table/hooks/useTableData";
import { getInternalAuditorOverallProtection } from "@/services/dashboardService";
import FrameworkMiniCard from "@/components/custom/FrameworkMiniCard";
import PageTitle from "@/components/custom/PageTitle";

// ─── Stat Mini Box ────────────────────────────────────────────────────────────

function MiniStatBox({ label, value, valueColor }) {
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

export default function OverallProtection() {
  useHeaderTitle("overall-protection", "Overall Protection");

  const navigate = useNavigate();
  const deploymentFrameworkRoutes = useDeploymentFrameworkRoutes();

  // Hook for table data
  const {
    data: rawData,
    onSearch,
    tableProps,
  } = useTableData(getInternalAuditorOverallProtection, {
    defaultSortBy: "framework",
    defaultSortOrder: "asc",
    defaultLimit: 10,
    emptyMessage: "No framework data found",
  });

  const frameworksData = Array.isArray(rawData)
    ? []
    : rawData?.frameworks || [];
  const currentStats = Array.isArray(rawData) ? null : rawData?.stats;

  const columns = [
    {
      key: "framework",
      label: "Framework",
      sortable: false,
      render: (value, row) => (
        <FrameworkMiniCard
          name={row.framework}
          description={row.version}
          link={deploymentFrameworkRoutes.details(row.id)}
        />
      ),
    },
    {
      key: "totalDps",
      label: "Total DPs",
      sortable: false,
      align: "center",
      render: (value) => (
        <span className="text-primary font-semibold">{value}</span>
      ),
    },
    {
      key: "implemented",
      label: "Implemented",
      sortable: false,
      align: "center",
      render: (value) => (
        <span className="text-emerald-500 font-semibold">{value}</span>
      ),
    },
    {
      key: "partiallyImplemented",
      label: "Partially Implemented",
      sortable: false,
      align: "center",
      render: (value) => (
        <span className="text-amber-500 font-semibold">{value}</span>
      ),
    },
    {
      key: "notImplemented",
      label: "Not Implemented",
      sortable: false,
      align: "center",
      render: (value) => (
        <span className="text-red-500 font-semibold">{value}</span>
      ),
    },
    {
      key: "notAssessed",
      label: "Not Assessed",
      sortable: false,
      align: "center",
      render: (value) => (
        <span className="text-muted-foreground font-semibold">{value}</span>
      ),
    },
    {
      key: "weightage",
      label: "Weightage",
      sortable: false,
      align: "center",
      render: (value) => <span className="">{value}%</span>,
    },
  ];

  // ── Header actions ──────────────────────────────────────────────────────────
  const getHeaderActions = () => [];

  // Default stats to avoid render issues when loading
  const statsToUse = currentStats || {
    score: 0,
    trend: 0,
    trendUp: true,
    frameworksActive: 0,
    controlsEvaluated: 0,
    deploymentPoints: 0,
  };

  // ── Render ──────────────────────────────────────────────────────────────────
  return (
    <div className="space-y-3 my-2">
      <PageTitle title="Overall protection" />
      {/* ── Hero banner ───────────────────────────────────────────────────── */}
      <div className="rounded border border-border bg-linear-to-br from-background to-card p-3 flex flex-col sm:flex-row sm:items-start justify-between gap-4">
        {/* Left — score + description + pills */}
        <div className="flex-1 min-w-0">
          <p className="text-2xl font-extrabold text-foreground leading-tight">
            <span className="text-primary">{statsToUse.score}%</span>{" "}
            <span className="text-base font-semibold">
              Overall Protection Score
            </span>
          </p>
          <p className="text-xs text-muted-foreground mt-1 max-w-xl">
            Composite score across all active frameworks, deployment points, and
            control categories. Weighted by criticality and asset exposure.
          </p>
        </div>

        {/* Right — Button & 4 stat boxes */}
        <div className="flex flex-col items-end gap-3 shrink-0">
          <Button
            size="xs"
            onClick={() => void navigate(ROUTES.compliance.dashboard)}
          >
            <Icon name="chevron-left" size="13px" /> Back to Compliance
            Dashboard
          </Button>
          <div className="flex items-center gap-2 flex-wrap justify-end">
            <MiniStatBox
              label="Controls Evaluated"
              value={statsToUse.controlsEvaluated}
              valueColor="text-emerald-500"
            />
            <MiniStatBox
              label="Deployment Points"
              value={statsToUse.deploymentPoints}
              valueColor="text-amber-500"
            />
          </div>
        </div>
      </div>

      {/* ── Framework Contribution table ───────────────────────────────────── */}
      <DataTable
        entityName="Frameworks"
        columns={columns}
        {...tableProps}
        data={frameworksData}
        onClearSearch={() => onSearch("")}
        headerActions={getHeaderActions()}
        searchPlaceholder="Search framework..."
      />
    </div>
  );
}
