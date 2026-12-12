import { lazy, useState, useCallback, useEffect, useMemo } from "react";

import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { ROUTES } from "@/routes/constants/route.constant";
import {
  getDeploymentComplianceAll,
  downloadDeploymentCompliance,
  triggerComplianceAgentEvaluateAll,
  getComplianceRunHistory,
  getComplianceRunComparison,
} from "@/services/dashboardService";
import { useDateFilter } from "./hooks/useDateFilter";
import { useDashboardAnalytics } from "./hooks/useDashboardAnalytics";
import DashboardError from "./components/DashboardError";
import CardWrapper from "../../components/custom/CardWrapper";
import StatCard from "@/components/custom/StatCard";
import { useTableData } from "@/components/data-table/hooks/useTableData";
import ComplianceTable, {
  ComplianceHeaderActions,
} from "./components/ComplianceTable";
import ComplianceComparisonModal from "./components/ComplianceComparisonModal";
import LazyBoundary from "@/components/custom/LazyBoundary";
import SelectDropdown from "@/components/custom/SelectDropdown";
import Icon from "@/components/custom/icon/Icon";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

const getEmptyComparisonLabel = (comparableCount) =>
  comparableCount === 0 ? "No other runs available" : "Choose a previous run";

const DeploymentComplianceCharts = lazy(
  () => import("./components/charts/DeploymentComplianceCharts")
);

const formatRunDate = (timestamp) =>
  timestamp ? new Date(timestamp).toLocaleString() : "Unknown date";

import {
  LABELS,
  STATUS_COMPLIANT,
  STATUS_NOT_ASSESSED,
  STATUS_NOT_COMPLIANT,
  STATUS_REQUIRES_ATTENTION,
} from "@/utils/commonUtils";
import PageTitle from "@/components/custom/PageTitle";

export default function DeploymentCompliance() {
  const navigate = useNavigate();
  const { datePreset, startDate, endDate, handleDateChange } = useDateFilter();
  const [isDownloading, setIsDownloading] = useState(false);
  const [isEvaluating, setIsEvaluating] = useState(false);

  const [searchParams, setSearchParams] = useSearchParams();
  const selectedResultId = searchParams.get("resultId") || "";
  const [comparisonResultId, setComparisonResultId] = useState("");

  const {
    dashboardData: rawRunHistory,
    loading: isHistoryLoading,
    error: historyError,
  } = useDashboardAnalytics(
    "compliance-run-history",
    getComplianceRunHistory,
    { startDate, endDate },
    { fallbackMessage: "Failed to load compliance run history." }
  );
  const runHistory = useMemo(
    () => (Array.isArray(rawRunHistory) ? rawRunHistory : []),
    [rawRunHistory]
  );

  useEffect(() => {
    if (isHistoryLoading) return;
    if (!runHistory.length) {
      if (selectedResultId) {
        setSearchParams(
          (current) => {
            const next = new URLSearchParams(current);
            next.delete("resultId");
            return next;
          },
          { replace: true }
        );
      }
      return;
    }
    const selectionExists = runHistory.some(
      (run) => run.resultId === selectedResultId
    );
    if (!selectionExists) {
      setSearchParams(
        (current) => {
          const next = new URLSearchParams(current);
          next.set("resultId", runHistory[0].resultId);
          return next;
        },
        { replace: true }
      );
    }
  }, [isHistoryLoading, runHistory, selectedResultId, setSearchParams]);

  const latestRuns = useMemo(() => {
    const seen = new Set();
    return runHistory.filter((run) => {
      if (!run.deploymentFrameworkId || seen.has(run.deploymentFrameworkId)) {
        return false;
      }
      seen.add(run.deploymentFrameworkId);
      return true;
    });
  }, [runHistory]);
  const selectedRun = runHistory.find(
    (run) => run.resultId === selectedResultId
  );
  const comparableRuns = useMemo(
    () => runHistory.filter((run) => run.resultId !== selectedResultId),
    [runHistory, selectedResultId]
  );
  const comparisonRun = comparableRuns.find(
    (run) => run.resultId === comparisonResultId
  );
  const [isComparisonModalOpen, setIsComparisonModalOpen] = useState(false);
  const isComparisonOlder =
    selectedRun &&
    comparisonRun &&
    new Date(comparisonRun.createdAt).getTime() <=
      new Date(selectedRun.createdAt).getTime();
  const baseCompareId = isComparisonOlder
    ? comparisonResultId
    : selectedResultId;
  const targetCompareId = isComparisonOlder
    ? selectedResultId
    : comparisonResultId;
  const {
    dashboardData: comparisonData,
    loading: isComparisonLoading,
    error: comparisonError,
  } = useDashboardAnalytics(
    "compliance-run-comparison",
    getComplianceRunComparison,
    { firstResultId: baseCompareId, secondResultId: targetCompareId },
    {
      enabled: Boolean(selectedResultId && comparisonResultId),
      fallbackMessage: "Failed to compare compliance runs.",
    }
  );
  const selectedStreamFilter = searchParams.get("frameworkFilter") || "All";
  const selectedStatusFilter = searchParams.get("statusFilter") || "All";
  const selectedFeedbackPriorityFilter =
    searchParams.get("feedbackPriorityFilter") || "All";
  const selectedConfidenceFilter =
    searchParams.get("confidenceFilter") || "All";

  const fetchDashboardData = useCallback(
    (params) => {
      return getDeploymentComplianceAll({
        ...params,
        startDate,
        endDate,
        resultId: selectedResultId,
        statusFilter: params.statusFilter || "All",
        frameworkFilter: params.frameworkFilter || "All",
        feedbackPriorityFilter: params.feedbackPriorityFilter || "All",
        confidenceFilter: params.confidenceFilter || "All",
      });
    },
    [startDate, endDate, selectedResultId]
  );

  const {
    data: dashboardData,
    loading: isLoading,
    error,
    pagination,
    searchTerm: searchQuery,
    onSearch: setSearchQuery,
    onFilterChange,
    refetch,
  } = useTableData(fetchDashboardData, {
    defaultLimit: 10,
    emptyMessage: "No compliance reports found",
    additionalDeps: [startDate, endDate, selectedResultId],
  });

  const setSelectedStreamFilter = (val) => {
    onFilterChange("frameworkFilter", val === "All" ? "" : val);
  };

  const setSelectedStatusFilter = (val) => {
    onFilterChange("statusFilter", val === "All" ? "" : val);
  };

  const setSelectedFeedbackPriorityFilter = (val) => {
    onFilterChange("feedbackPriorityFilter", val === "All" ? "" : val);
  };

  const setSelectedConfidenceFilter = (val) => {
    onFilterChange("confidenceFilter", val === "All" ? "" : val);
  };

  const handleDownloadReport = async () => {
    try {
      setIsDownloading(true);
      const params = {
        search: searchQuery,
        statusFilter: selectedStatusFilter,
        frameworkFilter: selectedStreamFilter,
        feedbackPriorityFilter: selectedFeedbackPriorityFilter,
        confidenceFilter: selectedConfidenceFilter,
        resultId: selectedResultId,
        startDate,
        endDate,
      };
      const blob = await downloadDeploymentCompliance(params);

      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", "compliance_report.pdf");
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error("Download failed:", err);
      toast.error(err?.message || "Failed to download compliance report.");
    } finally {
      setIsDownloading(false);
    }
  };

  const handleEvaluateCompliance = async () => {
    try {
      setIsEvaluating(true);
      const res = await triggerComplianceAgentEvaluateAll();
      toast.success(
        res.message || "Compliance evaluation triggered successfully."
      );
    } catch (err) {
      console.error("Evaluation failed:", err);
      toast.error(err?.message || "Failed to trigger compliance evaluation.");
    } finally {
      setIsEvaluating(false);
    }
  };

  const streamFilters = dashboardData?.availableFrameworks || [];
  const filteredComplianceReports = dashboardData?.complianceReports || [];
  const stats = dashboardData?.stats || {
    totalRecords: 0,
    compliant: 0,
    nonCompliant: 0,
    notAssessed: 0,
    requiresAttention: 0,
  };

  return (
    <div className="space-y-4 mt-2">
      <PageTitle title="Audit Compliance" />

      {error ? (
        <DashboardError error={error} onRetry={() => refetch()} />
      ) : (
        <>
          <CardWrapper
            left="Audit Compliance Report"
            right={
              <ComplianceHeaderActions
                searchQuery={searchQuery}
                setSearchQuery={setSearchQuery}
                selectedStatusFilter={selectedStatusFilter}
                setSelectedStatusFilter={setSelectedStatusFilter}
                selectedStreamFilter={selectedStreamFilter}
                setSelectedStreamFilter={setSelectedStreamFilter}
                datePreset={datePreset}
                startDate={startDate}
                endDate={endDate}
                handleDateChange={handleDateChange}
                isLoading={isLoading}
                isDownloading={isDownloading}
                isEvaluating={isEvaluating}
                handleEvaluateCompliance={handleEvaluateCompliance}
                handleDownloadReport={handleDownloadReport}
                streamFilters={streamFilters}
                showSearch={false}
                showStatusFilter={false}
                showFrameworkFilter={true}
                showDateFilter={true}
                showEvaluateBtn={true}
                showDownloadBtn={true}
                showBackBtn={true}
                onBack={() => void navigate(ROUTES.compliance.dashboard)}
              />
            }
            className="flex flex-col"
          >
            <div className="mb-4 rounded border bg-muted/20 p-3 space-y-2">
              <div className="grid gap-3 md:grid-cols-[1fr_1fr_auto] md:items-end">
                <div className="space-y-1 min-w-0">
                  <label
                    htmlFor="compliance-run-select"
                    className="text-sm font-medium"
                  >
                    Compliance run
                  </label>
                  <SelectDropdown
                    value={selectedResultId}
                    disabled={isHistoryLoading || latestRuns.length === 0}
                    align="start"
                    matchTriggerWidth
                    preserveValueCase
                    emptyMessage="No completed runs in this date range"
                    options={latestRuns.map((run) => ({
                      value: run.resultId,
                      label: `${formatRunDate(run.createdAt)} · ${run.frameworkName} ${run.frameworkVersion} · v${run.packageVersion} · ${Number(run.compliancePercentage ?? 0).toFixed(2)}% compliant`,
                    }))}
                    customTrigger={
                      <Button
                        id="compliance-run-select"
                        type="button"
                        variant="outline"
                        disabled={isHistoryLoading || latestRuns.length === 0}
                        className="h-10 w-full justify-between bg-background px-3 text-sm font-normal"
                      >
                        <span className="truncate">
                          {selectedRun
                            ? `${formatRunDate(selectedRun.createdAt)} · ${selectedRun.frameworkName} ${selectedRun.frameworkVersion} · v${selectedRun.packageVersion} · ${Number(selectedRun.compliancePercentage ?? 0).toFixed(2)}% compliant`
                            : "No completed runs in this date range"}
                        </span>
                        <Icon
                          name="chevron-down"
                          size="14px"
                          className="ml-2 shrink-0 opacity-50"
                        />
                      </Button>
                    }
                    onChange={(nextResultId) => {
                      setSearchParams((current) => {
                        const next = new URLSearchParams(current);
                        next.set("resultId", nextResultId);
                        return next;
                      });
                      setComparisonResultId("");
                    }}
                  />
                </div>
                <div className="space-y-1 min-w-0">
                  <label
                    htmlFor="compliance-compare-select"
                    className="text-sm font-medium"
                  >
                    Compare with another run
                  </label>
                  <SelectDropdown
                    value={comparisonResultId}
                    disabled={comparableRuns.length === 0}
                    align="start"
                    matchTriggerWidth
                    preserveValueCase
                    showAllOption={Boolean(comparisonResultId)}
                    allOptionLabel="Clear comparison"
                    allOptionValue=""
                    emptyMessage="No previous runs available"
                    options={comparableRuns.map((run) => ({
                      value: run.resultId,
                      label: `${formatRunDate(run.createdAt)} · ${run.frameworkName} · v${run.packageVersion}`,
                    }))}
                    customTrigger={
                      <Button
                        id="compliance-compare-select"
                        type="button"
                        variant="outline"
                        disabled={comparableRuns.length === 0}
                        className="h-10 w-full justify-between bg-background px-3 text-sm font-normal"
                      >
                        <span className="truncate">
                          {comparisonRun
                            ? `${formatRunDate(comparisonRun.createdAt)} · ${comparisonRun.frameworkName} · v${comparisonRun.packageVersion}`
                            : getEmptyComparisonLabel(comparableRuns.length)}
                        </span>
                        <Icon
                          name="chevron-down"
                          size="14px"
                          className="ml-2 shrink-0 opacity-50"
                        />
                      </Button>
                    }
                    onChange={(nextCompareId) => {
                      setComparisonResultId(nextCompareId);
                      setIsComparisonModalOpen(false);
                    }}
                  />
                </div>
                <Button
                  type="button"
                  variant="outline"
                  disabled={!comparisonData?.changes || isComparisonLoading}
                  className="h-10 px-4 text-sm whitespace-nowrap"
                  onClick={() => setIsComparisonModalOpen(true)}
                >
                  {isComparisonLoading ? "Comparing…" : "View Full Comparison"}
                </Button>
              </div>
              {historyError && (
                <p role="alert" className="text-xs text-destructive">
                  {historyError}
                </p>
              )}
              {comparisonError && (
                <p role="alert" className="text-xs text-destructive">
                  {comparisonError}
                </p>
              )}
              <ComplianceComparisonModal
                isOpen={isComparisonModalOpen}
                onClose={() => setIsComparisonModalOpen(false)}
                comparisonData={comparisonData}
              />
            </div>
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-2">
              <StatCard
                icon="file"
                iconColor="text-secondary"
                iconBg="bg-secondary/10"
                borderColor="border-secondary/40"
                title="Total Records"
                onClick={() => setSelectedStatusFilter("All")}
              >
                <span className="font-bold text-2xl">{stats.totalRecords}</span>
              </StatCard>
              <StatCard
                icon="check"
                iconColor="text-primary"
                iconBg="bg-primary/10"
                borderColor="border-primary/40"
                title={LABELS[STATUS_COMPLIANT]}
                onClick={() => setSelectedStatusFilter(STATUS_COMPLIANT)}
              >
                <span className="font-bold text-2xl">{stats.compliant}</span>
              </StatCard>
              <StatCard
                icon="close"
                iconColor="text-destructive"
                iconBg="bg-destructive/10"
                borderColor="border-destructive/40"
                title={LABELS[STATUS_NOT_COMPLIANT]}
                onClick={() => setSelectedStatusFilter(STATUS_NOT_COMPLIANT)}
              >
                <span className="font-bold text-2xl">{stats.nonCompliant}</span>
              </StatCard>
              <StatCard
                icon="minus-circle"
                iconColor="text-gray-500"
                iconBg="bg-gray-500/10"
                borderColor="border-gray-500/40"
                title={LABELS[STATUS_NOT_ASSESSED]}
                onClick={() => setSelectedStatusFilter(STATUS_NOT_ASSESSED)}
              >
                <span className="font-bold text-2xl">{stats.notAssessed}</span>
              </StatCard>
              <StatCard
                icon="warning"
                iconColor="text-warning"
                iconBg="bg-warning/10"
                borderColor="border-warning/40"
                title={LABELS[STATUS_REQUIRES_ATTENTION]}
                onClick={() =>
                  setSelectedStatusFilter(STATUS_REQUIRES_ATTENTION)
                }
              >
                <span className="font-bold text-2xl">
                  {stats.requiresAttention}
                </span>
              </StatCard>
            </div>
          </CardWrapper>

          {/* CHARTS SECTION */}
          <LazyBoundary fallback={<Skeleton className="h-64 w-full" />}>
            <DeploymentComplianceCharts
              startDate={startDate}
              endDate={endDate}
              frameworkFilter={selectedStreamFilter}
              resultId={selectedResultId}
              runHistory={runHistory}
            />
          </LazyBoundary>

          {/* table data of compliance */}
          <CardWrapper
            left="Compliance Details"
            className="p-0 border overflow-hidden"
            right={
              <ComplianceHeaderActions
                searchQuery={searchQuery}
                setSearchQuery={setSearchQuery}
                selectedStatusFilter={selectedStatusFilter}
                setSelectedStatusFilter={setSelectedStatusFilter}
                selectedFeedbackPriorityFilter={selectedFeedbackPriorityFilter}
                setSelectedFeedbackPriorityFilter={
                  setSelectedFeedbackPriorityFilter
                }
                selectedConfidenceFilter={selectedConfidenceFilter}
                setSelectedConfidenceFilter={setSelectedConfidenceFilter}
                isLoading={isLoading}
                showSearch={true}
                showStatusFilter={true}
                showFeedbackPriorityFilter={true}
                showConfidenceFilter={true}
              />
            }
          >
            <ComplianceTable
              data={filteredComplianceReports}
              loading={isLoading}
              pagination={pagination}
              className="border-none -m-2"
              refetch={refetch}
            />
          </CardWrapper>
        </>
      )}
    </div>
  );
}
