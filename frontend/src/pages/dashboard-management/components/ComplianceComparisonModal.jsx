import { useMemo, useState } from "react";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { ModalHeader } from "@/components/custom/modal";
import DataTable from "@/components/data-table/DataTable";
import CustomBadge from "@/components/custom/CustomBadge";
import { Button } from "@/components/ui/button";

const CHANGE_BADGE_MAP = {
  improved: {
    label: "Improved",
    className: "bg-emerald-500/10 text-emerald-700",
  },
  declined: {
    label: "Declined",
    className: "bg-red-500/10 text-red-700",
  },
  newlyAssessed: {
    label: "Newly Assessed",
    className: "bg-sky-500/10 text-sky-700",
  },
  newly_assessed: {
    label: "Newly Assessed",
    className: "bg-sky-500/10 text-sky-700",
  },
  unavailable: {
    label: "Unavailable",
    className: "bg-amber-500/10 text-amber-700",
  },
};

const formatRunTimestamp = (iso) =>
  iso ? new Date(iso).toLocaleString() : "Unknown date";

const formatSignedDelta = (val, suffix = "") => {
  if (val === null || val === undefined) return "";
  const prefix = val > 0 ? "+" : "";
  return `${prefix}${val}${suffix}`;
};

const renderSnapshotCell = (status, score, match, confidence, relevant) => (
  <div className="space-y-1 py-0.5 whitespace-nowrap">
    <CustomBadge
      status={status || "not-assessed"}
      size="sm"
      className="font-normal"
      showDot={false}
    />
    {((score !== null && score !== undefined) ||
      (match !== null && match !== undefined)) && (
      <div className="text-[11px] text-muted-foreground">
        {score !== null && score !== undefined ? `Score: ${score}%` : ""}
        {match !== null && match !== undefined ? ` · Match: ${match}%` : ""}
      </div>
    )}
    {confidence && (
      <div className="text-[11px] text-muted-foreground capitalize">
        Confidence: {confidence}
      </div>
    )}
    {relevant !== null && relevant !== undefined && (
      <div className="text-[11px] text-muted-foreground">
        Relevant: {relevant ? "True" : "False"}
      </div>
    )}
  </div>
);

const comparisonColumns = [
  {
    key: "controlId",
    label: "Control",
    sortable: true,
    render: (_val, row) => (
      <div className="min-w-44 max-w-56 whitespace-normal py-0.5">
        {row.sectionName && (
          <div className="text-[10px] uppercase tracking-wide text-muted-foreground mb-0.5">
            {row.sectionName}
          </div>
        )}
        <div className="text-xs font-semibold text-foreground">
          {row.controlId}
        </div>
        {row.controlName && (
          <div className="mt-0.5 text-[11px] leading-relaxed text-muted-foreground">
            {row.controlName}
          </div>
        )}
      </div>
    ),
  },
  {
    key: "dpId",
    label: "Deployment Point & Evidence",
    sortable: true,
    render: (_val, row) => {
      const fileChanged =
        row.beforeFileName &&
        row.afterFileName &&
        row.beforeFileName !== row.afterFileName;
      return (
        <div className="min-w-64 max-w-md whitespace-normal py-0.5">
          <div className="text-xs font-medium text-foreground">{row.dpId}</div>
          {row.deploymentPoint && (
            <div className="mt-0.5 text-[11px] leading-relaxed text-muted-foreground">
              {row.deploymentPoint}
            </div>
          )}
          {(row.afterFileName || row.beforeFileName) && (
            <div className="mt-1.5 text-[11px] text-primary break-all">
              {fileChanged
                ? `File: ${row.beforeFileName} → ${row.afterFileName}`
                : `File: ${row.afterFileName || row.beforeFileName}`}
            </div>
          )}
        </div>
      );
    },
  },
  {
    key: "afterStatus",
    label: "Current (Latest)",
    sortable: true,
    render: (_val, row) =>
      renderSnapshotCell(
        row.afterStatus,
        row.afterScore,
        row.afterMatch,
        row.afterConfidence,
        row.afterRelevant
      ),
  },
  {
    key: "beforeStatus",
    label: "Compared Run",
    sortable: true,
    render: (_val, row) =>
      renderSnapshotCell(
        row.beforeStatus,
        row.beforeScore,
        row.beforeMatch,
        row.beforeConfidence,
        row.beforeRelevant
      ),
  },
  {
    key: "change",
    label: "Change",
    sortable: true,
    render: (_val, row) => {
      const changeMeta = CHANGE_BADGE_MAP[row.change] || {
        label: row.change,
        className: "bg-muted text-muted-foreground",
      };
      return (
        <div className="space-y-1 py-0.5 whitespace-nowrap">
          <span
            className={`inline-block rounded px-2 py-0.5 text-[11px] font-medium ${changeMeta.className}`}
          >
            {changeMeta.label}
          </span>
          {row.scoreDelta !== null &&
            row.scoreDelta !== undefined &&
            row.scoreDelta !== 0 && (
              <div
                className={`text-[11px] font-semibold ${
                  row.scoreDelta > 0 ? "text-emerald-700" : "text-red-700"
                }`}
              >
                Score: {formatSignedDelta(row.scoreDelta, "%")}
              </div>
            )}
        </div>
      );
    },
  },
];

export default function ComplianceComparisonModal({
  isOpen,
  onClose,
  comparisonData,
}) {
  const [activeTab, setActiveTab] = useState("all");
  const [searchTerm, setSearchTerm] = useState("");
  const [currentPage, setCurrentPage] = useState(1);
  const pageSize = 10;

  const changes = comparisonData?.changes || {};
  const beforeSummary = comparisonData?.beforeSummary;
  const afterSummary = comparisonData?.afterSummary;
  const summaryDelta = comparisonData?.summaryDelta;

  const changedPoints = useMemo(
    () =>
      (comparisonData?.deploymentPoints || []).filter(
        (point) => point.change !== "unchanged"
      ),
    [comparisonData]
  );

  const filteredPoints = useMemo(() => {
    const query = searchTerm.trim().toLowerCase();
    return changedPoints.filter((point) => {
      if (activeTab !== "all" && point.change !== activeTab) return false;
      if (!query) return true;
      return [
        point.controlId,
        point.controlName,
        point.dpId,
        point.deploymentPoint,
        point.beforeFileName,
        point.afterFileName,
      ]
        .filter(Boolean)
        .some((field) => String(field).toLowerCase().includes(query));
    });
  }, [changedPoints, activeTab, searchTerm]);

  const totalPages = Math.max(1, Math.ceil(filteredPoints.length / pageSize));
  const safePage = Math.min(currentPage, totalPages);
  const pagedPoints = useMemo(() => {
    const start = (safePage - 1) * pageSize;
    return filteredPoints.slice(start, start + pageSize);
  }, [filteredPoints, safePage]);

  const tabs = [
    { key: "all", label: `All Changes (${changedPoints.length})` },
    { key: "improved", label: `Improved (${changes.improved ?? 0})` },
    { key: "declined", label: `Declined (${changes.declined ?? 0})` },
    {
      key: "newlyAssessed",
      label: `Newly Assessed (${changes.newlyAssessed ?? 0})`,
    },
  ];
  if ((changes.unavailable ?? 0) > 0) {
    tabs.push({
      key: "unavailable",
      label: `Unavailable (${changes.unavailable})`,
    });
  }

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-[80vw] max-h-[90vh] flex flex-col gap-0 overflow-hidden">
        <ModalHeader
          title="Compliance Run Comparison"
          description="Side-by-side comparison of compliance status, scores, matched evidence files, and deployment points between two snapshots."
        />

        <div className="flex flex-1 min-h-0 flex-col gap-4 p-2 overflow-hidden">
          {beforeSummary && afterSummary && (
            <div className="grid gap-3 md:grid-cols-3">
              <div className="rounded border bg-muted/20 p-4 text-xs space-y-1.5">
                <p className="font-semibold text-muted-foreground">
                  Current Run (Latest)
                </p>
                <p className="font-medium text-foreground">
                  {formatRunTimestamp(afterSummary.createdAt)}
                </p>
                <p className="text-muted-foreground">
                  Compliance:{" "}
                  <span className="font-semibold text-foreground">
                    {afterSummary.compliancePercentage}%
                  </span>{" "}
                  · Avg Score:{" "}
                  <span className="font-semibold text-foreground">
                    {afterSummary.averageComplianceScore}%
                  </span>
                </p>
                <p className="text-muted-foreground">
                  Compliant {afterSummary.compliantCount} · Not-Compliant{" "}
                  {afterSummary.notCompliantCount} · Not Assessed{" "}
                  {afterSummary.notAssessedCount}
                </p>
              </div>
              <div className="rounded border bg-muted/20 p-4 text-xs space-y-1.5">
                <p className="font-semibold text-muted-foreground">
                  Compared Run
                </p>
                <p className="font-medium text-foreground">
                  {formatRunTimestamp(beforeSummary.createdAt)}
                </p>
                <p className="text-muted-foreground">
                  Compliance:{" "}
                  <span className="font-semibold text-foreground">
                    {beforeSummary.compliancePercentage}%
                  </span>{" "}
                  · Avg Score:{" "}
                  <span className="font-semibold text-foreground">
                    {beforeSummary.averageComplianceScore}%
                  </span>
                </p>
                <p className="text-muted-foreground">
                  Compliant {beforeSummary.compliantCount} · Not-Compliant{" "}
                  {beforeSummary.notCompliantCount} · Not Assessed{" "}
                  {beforeSummary.notAssessedCount}
                </p>
              </div>
              <div className="rounded border bg-primary/5 p-4 text-xs space-y-1.5">
                <p className="font-semibold text-primary">Overall Impact</p>
                <p className="text-base font-bold text-foreground">
                  {formatSignedDelta(summaryDelta?.compliancePercentage, "%")}{" "}
                  Compliance
                </p>
                <p className="text-muted-foreground">
                  Avg Score{" "}
                  {formatSignedDelta(summaryDelta?.averageComplianceScore, "%")}{" "}
                  · Compliant {formatSignedDelta(summaryDelta?.compliantCount)}{" "}
                  · Not-Compliant{" "}
                  {formatSignedDelta(summaryDelta?.notCompliantCount)} ·
                  Unchanged {changes.unchanged ?? 0}
                </p>
              </div>
            </div>
          )}

          <div className="flex-1 min-h-0 overflow-hidden">
            <DataTable
              columns={comparisonColumns}
              data={pagedPoints}
              rowKey={(row) => `${row.sectionId}-${row.controlId}-${row.dpId}`}
              searchTerm={searchTerm}
              onSearch={(val) => {
                setSearchTerm(val);
                setCurrentPage(1);
              }}
              onClearSearch={() => {
                setSearchTerm("");
                setCurrentPage(1);
              }}
              searchPlaceholder="Search control, point, or file..."
              entityName="Changes"
              tableMaxHeight="42vh"
              emptyMessage="No changed deployment points match the current filter."
              pagination={{
                currentPage: safePage,
                totalPages,
                totalItems: filteredPoints.length,
                limit: pageSize,
                onPageChange: setCurrentPage,
              }}
              renderHeaderActions={() => (
                <div className="flex flex-wrap items-center gap-1.5">
                  {tabs.map((tab) => (
                    <Button
                      key={tab.key}
                      type="button"
                      size="sm"
                      variant={activeTab === tab.key ? "default" : "outline"}
                      onClick={() => {
                        setActiveTab(tab.key);
                        setCurrentPage(1);
                      }}
                      className="h-8 text-xs"
                    >
                      {tab.label}
                    </Button>
                  ))}
                </div>
              )}
            />
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
