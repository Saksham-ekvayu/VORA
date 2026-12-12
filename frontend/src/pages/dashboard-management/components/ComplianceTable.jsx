import { Button } from "@/components/ui/button";
import CustomBadge from "@/components/custom/CustomBadge";
import Icon from "@/components/custom/icon/Icon";
import DataTable from "@/components/data-table/DataTable";
import { useState, useCallback } from "react";
import SearchInput from "@/components/custom/SearchInput";
import DateFilter from "./DateFilter";
import ReviewerFeedbackModal from "./ReviewerFeedbackModal";
import UserMiniCard from "@/components/custom/UserMiniCard";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import { capitalizeFirstLetter } from "@/utils/stringUtils";
import { useAuth } from "@/context/authContext/useAuth";
import {
  getStatusTextColor,
  getPriorityTextColor,
  getConfidenceTextColor,
  COMPLIANCE_STATUS_OPTIONS,
  FEEDBACK_PRIORITY_OPTIONS,
  CONFIDENCE_OPTIONS,
  HIGH,
  MEDIUM,
  isOrgFrameworkSpecialist,
} from "@/utils/commonUtils";
import SelectDropdown from "@/components/custom/SelectDropdown";

const columns = [
  {
    key: "status",
    label: "Status",
    render: (val) => (
      <CustomBadge
        status={val}
        size="sm"
        className="font-normal"
        showDot={false}
      />
    ),
  },
  {
    key: "framework",
    label: "Framework / Version",
    render: (val, row) => (
      <div className="text-xs font-medium max-w-60 line-clamp-2 whitespace-normal">
        {capitalizeFirstLetter(row.framework)} {row.version} (v
        {row.packageVersion})
      </div>
    ),
  },
  {
    key: "control",
    label: "Control",
    render: (val) => (
      <div className="text-xs font-medium max-w-65 line-clamp-2 whitespace-normal">
        {capitalizeFirstLetter(val)}
      </div>
    ),
  },
  {
    key: "deploymentPoint",
    label: "Deployment Point",
    render: (val) => (
      <div className="text-xs max-w-75 whitespace-normal leading-relaxed line-clamp-2">
        {capitalizeFirstLetter(val)}
      </div>
    ),
  },
  {
    key: "match",
    label: "Match",
    render: (val) => (
      <div className="text-xs font-semibold text-foreground">{val}</div>
    ),
  },
  {
    key: "confidence",
    label: "Confidence",
    render: (val) => {
      let color = "destructive";
      if (val?.toLowerCase() === HIGH) color = "emerald";
      else if (val?.toLowerCase() === MEDIUM) color = "amber";

      return (
        <CustomBadge
          label={val}
          color={color}
          size="xs"
          className="font-normal justify-center"
          showDot={false}
        />
      );
    },
  },
  {
    key: "priority",
    label: "Priority",
    align: "center",
    render: (_, row) => {
      const priority = row.reviewerFeedback?.priority;
      if (!priority)
        return <span className="text-xs text-muted-foreground">N/A</span>;
      return (
        <CustomBadge
          label={capitalizeFirstLetter(priority)}
          severity={priority}
          size="xs"
          showDot={false}
          className="font-normal justify-center"
        />
      );
    },
  },
  {
    key: "updatedAt",
    label: "Last Updated",
    render: (value) => formatDateWithMonthNameAndTime(value, true),
  },
];

const renderRowActions = (row, isExpanded, toggleExpand) => (
  <Button
    variant="outline"
    size="icon"
    className="h-8 w-8 text-muted-foreground hover:text-foreground hover:bg-accent border-border"
    onClick={toggleExpand}
  >
    <Icon name={isExpanded ? "chevron-up" : "chevron-down"} size="16px" />
  </Button>
);

const getRelevantDisplay = (relevant) => {
  if (relevant === true) return { label: "True", color: "success" };
  if (relevant === false) return { label: "False", color: "danger" };
  return { label: "N/A", color: "neutral" };
};

const ExpandedRowContent = ({ row, onRefetch }) => {
  const { user } = useAuth();
  const canManageFeedback = isOrgFrameworkSpecialist(user?.role);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [localFeedback, setLocalFeedback] = useState(
    row.reviewerFeedback || null
  );

  const handleSuccess = (newFeedback) => {
    setLocalFeedback({
      ...localFeedback,
      ...newFeedback,
      reviewed_at: new Date().toISOString(),
    });
    if (onRefetch) onRefetch();
  };

  let confidenceColor = "destructive";
  if (row.confidence?.toLowerCase() === HIGH) confidenceColor = "emerald";
  else if (row.confidence?.toLowerCase() === MEDIUM) confidenceColor = "amber";
  const relevantDisplay = getRelevantDisplay(row.relevant);

  return (
    <div className="flex flex-col gap-4 p-4 bg-accent shadow-sm rounded border border-border w-0 min-w-full whitespace-normal wrap-break-word overflow-hidden">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="space-y-2">
          <div className="flex items-center gap-2 font-bold text-foreground border-b border-border pb-1.5 text-sm">
            <Icon name="file-text" size="14px" className="text-primary" />
            Deployment Point Details
          </div>
          <div className="grid grid-cols-[120px_1fr] gap-x-2 gap-y-1.5 text-[13px] items-start">
            <div className="text-muted-foreground font-medium">
              Deployment Point
            </div>
            <div className="text-foreground/90">
              {capitalizeFirstLetter(row.deploymentPoint) || "N/A"}
            </div>
            <div className="text-muted-foreground font-medium">Section</div>
            <div className="text-foreground/90">
              {capitalizeFirstLetter(row.section) ||
                "A.5 - Information Security Policies"}
            </div>
            <div className="text-muted-foreground font-medium">Control</div>
            <div className="text-foreground/90">
              {capitalizeFirstLetter(row.control)}
            </div>
          </div>
        </div>

        <div className="space-y-2">
          <div className="flex items-center gap-2 font-bold text-foreground border-b border-border pb-1.5 text-sm">
            <Icon name="file-text" size="14px" className="text-primary" />
            Matched Document Details
          </div>
          <div className="grid grid-cols-[120px_1fr] gap-x-2 gap-y-1.5 text-[13px] items-start">
            <div className="text-muted-foreground font-medium">DP Name</div>
            <div className="text-foreground/90">
              {capitalizeFirstLetter(row.documentDpName) || "N/A"}
            </div>
            <div className="text-muted-foreground font-medium">
              Section Name
            </div>
            <div className="text-foreground/90">
              {capitalizeFirstLetter(row.matchedSectionName) || "N/A"}
            </div>
            <div className="text-muted-foreground font-medium">
              Control Name
            </div>
            <div className="text-foreground/90">
              {capitalizeFirstLetter(row.matchedControlName) || "N/A"}
            </div>
          </div>
        </div>
      </div>

      <div className="space-y-2 pt-2 border-t border-border">
        <div className="flex items-center gap-2 font-bold text-foreground border-b border-border pb-1.5 text-sm">
          <Icon name="robot" size="14px" className="text-primary" />
          AI Analysis Details
        </div>
        <div className="grid grid-cols-[130px_1fr_130px_1fr] gap-x-2 gap-y-2 text-[13px] items-start">
          <div className="text-muted-foreground font-medium self-center">
            Confidence
          </div>
          <div className="self-center">
            <CustomBadge
              label={row.confidence || "Unknown"}
              color={confidenceColor}
              size="xs"
              showDot={false}
              className="font-normal justify-center"
            />
          </div>

          <div className="text-muted-foreground font-medium self-center">
            Match
          </div>
          <div className="flex items-center gap-2 self-center w-full">
            <span className="font-semibold min-w-12">{row.match}</span>
            <div className="flex-1 bg-muted rounded h-2 min-w-20">
              <div
                className="bg-primary h-2 rounded"
                style={{ width: row.match }}
              ></div>
            </div>
          </div>

          <div className="text-muted-foreground font-medium self-center">
            Relevant
          </div>
          <div className="self-center">
            <CustomBadge
              label={relevantDisplay.label}
              color={relevantDisplay.color}
              size="xs"
              showDot={false}
              className="font-normal justify-center"
            />
          </div>

          <div className="text-muted-foreground font-medium self-center">
            Compliance Score
          </div>
          <div className="flex items-center gap-2 self-center w-full">
            <span className="font-semibold min-w-12">
              {row.complianceScore != null ? `${row.complianceScore}%` : "N/A"}
            </span>
            {row.complianceScore != null && (
              <div className="flex-1 bg-muted rounded h-2 min-w-20">
                <div
                  className="bg-primary h-2 rounded"
                  style={{
                    width: `${Math.min(100, Math.max(0, Number(row.complianceScore) || 0))}%`,
                  }}
                ></div>
              </div>
            )}
          </div>

          <div className="text-muted-foreground font-medium">Reason</div>
          <div className="text-foreground/90 col-span-3">
            {capitalizeFirstLetter(row.reason) || "N/A"}
          </div>

          <div className="text-muted-foreground font-medium">
            Recommendation
          </div>
          <div className="col-span-3 text-warning font-medium">
            {capitalizeFirstLetter(row.aiRecommendation)}
          </div>
        </div>
      </div>

      <div className="pt-2 border-t border-border mt-2 flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
        <div className="flex-1">
          {localFeedback ? (
            <div className="text-sm">
              <span className="font-semibold text-foreground/90">
                Reviewer Feedback:
              </span>{" "}
              <span className="text-foreground/80">{localFeedback.remark}</span>
              <div className="text-xs text-muted-foreground mt-1 flex items-center gap-2">
                <CustomBadge
                  label={capitalizeFirstLetter(localFeedback.priority)}
                  severity={localFeedback.priority}
                  size="md"
                  showDot={false}
                  className="font-normal justify-center"
                />
                {localFeedback.reviewed_at && (
                  <div className="border-l border-border pl-3 flex items-center gap-3">
                    <UserMiniCard
                      name={
                        localFeedback.reviewed_by?.name || "Unknown Reviewer"
                      }
                      email={localFeedback.reviewed_by?.email}
                      avatar={localFeedback.reviewed_by?.avatar}
                    />
                    <div className="text-xs text-muted-foreground border-l border-border pl-3">
                      Reviewed on: <br />{" "}
                      {formatDateWithMonthNameAndTime(
                        localFeedback.reviewed_at
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="text-sm text-muted-foreground italic">
              No feedback provided yet.
            </div>
          )}
        </div>
        {canManageFeedback && (
          <Button
            size="sm"
            className="h-8"
            onClick={() => setIsModalOpen(true)}
          >
            <Icon
              name={localFeedback ? "edit" : "plus"}
              size="16px"
              className="mr-1"
            />
            {localFeedback ? "Edit Feedback" : "Add Feedback"}
          </Button>
        )}
      </div>

      {canManageFeedback && (
        <ReviewerFeedbackModal
          isOpen={isModalOpen}
          onClose={() => setIsModalOpen(false)}
          row={{ ...row, reviewerFeedback: localFeedback }}
          onSuccess={handleSuccess}
        />
      )}
    </div>
  );
};

function parseStreamFilters(streamFilters = []) {
  if (!streamFilters || streamFilters.length === 0) return [];

  return streamFilters.map((filter) => {
    let displayValue;
    let selectValue;

    if (typeof filter === "object" && filter !== null) {
      const fwName = filter.name || filter.framework || "";
      const pkgVer = filter.packageVersion || "";
      const fwVer =
        filter.frameworkVersion && filter.frameworkVersion !== fwName
          ? filter.frameworkVersion
          : "";

      displayValue = [fwName, fwVer, pkgVer].filter(Boolean).join(" - ");
      selectValue = displayValue;
    } else {
      displayValue = String(filter);
      selectValue = String(filter);
    }

    return { value: selectValue, label: displayValue };
  });
}

export function ComplianceHeaderActions({
  searchQuery,
  setSearchQuery,
  selectedStatusFilter = "All",
  setSelectedStatusFilter,
  selectedStreamFilter = "All",
  setSelectedStreamFilter,
  selectedFeedbackPriorityFilter = "All",
  setSelectedFeedbackPriorityFilter,
  selectedConfidenceFilter = "All",
  setSelectedConfidenceFilter,
  datePreset,
  startDate,
  endDate,
  handleDateChange,
  isLoading = false,
  isDownloading = false,
  isEvaluating = false,
  handleEvaluateCompliance,
  handleDownloadReport,
  streamFilters = [],
  showSearch = false,
  showStatusFilter = true,
  showFrameworkFilter = true,
  showFeedbackPriorityFilter = false,
  showConfidenceFilter = false,
  showDateFilter = false,
  showEvaluateBtn = false,
  showDownloadBtn = false,
  showViewAllBtn = false,
  onViewAll,
  showBackBtn = false,
  onBack,
}) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      {showSearch && setSearchQuery && (
        <div className="w-56">
          <SearchInput
            debounced={true}
            searchTerm={searchQuery || ""}
            onSearch={setSearchQuery}
            onClearSearch={() => setSearchQuery("")}
            placeholder="Search..."
            disabled={isDownloading || isLoading}
          />
        </div>
      )}

      {showStatusFilter && setSelectedStatusFilter && (
        <SelectDropdown
          value={selectedStatusFilter}
          disabled={isDownloading || isLoading}
          onChange={setSelectedStatusFilter}
          options={COMPLIANCE_STATUS_OPTIONS}
          showAllOption
          allOptionLabel="All Statuses"
          valueColorClass={
            selectedStatusFilter !== "All"
              ? getStatusTextColor(selectedStatusFilter)
              : ""
          }
        />
      )}

      {showFeedbackPriorityFilter && setSelectedFeedbackPriorityFilter && (
        <SelectDropdown
          value={selectedFeedbackPriorityFilter}
          disabled={isDownloading || isLoading}
          onChange={setSelectedFeedbackPriorityFilter}
          options={FEEDBACK_PRIORITY_OPTIONS}
          showAllOption
          allOptionLabel="All Priorities"
          valueColorClass={
            selectedFeedbackPriorityFilter !== "All"
              ? getPriorityTextColor(selectedFeedbackPriorityFilter)
              : ""
          }
        />
      )}

      {showConfidenceFilter && setSelectedConfidenceFilter && (
        <SelectDropdown
          value={selectedConfidenceFilter}
          disabled={isDownloading || isLoading}
          onChange={setSelectedConfidenceFilter}
          options={CONFIDENCE_OPTIONS}
          showAllOption
          allOptionLabel="All Confidences"
          valueColorClass={
            selectedConfidenceFilter !== "All"
              ? getConfidenceTextColor(selectedConfidenceFilter)
              : ""
          }
        />
      )}

      {showFrameworkFilter && setSelectedStreamFilter && (
        <SelectDropdown
          value={
            selectedStreamFilter === "All"
              ? "All Frameworks"
              : selectedStreamFilter
          }
          disabled={isDownloading || isLoading}
          onChange={(val) =>
            setSelectedStreamFilter(val === "All" ? "All" : val)
          }
          options={[...parseStreamFilters(streamFilters)]}
          showAllOption
          allOptionLabel="All Frameworks"
          allOptionValue="All"
          emptyMessage="No frameworks available"
          align="end"
          className="w-fit px-3 py-1.5 h-8 text-xs"
        />
      )}

      {showDateFilter && handleDateChange && (
        <DateFilter
          value={datePreset}
          startDate={startDate}
          endDate={endDate}
          onChange={handleDateChange}
          disabled={isDownloading || isLoading}
        />
      )}

      {showEvaluateBtn && handleEvaluateCompliance && (
        <Button
          size="sm"
          variant="outline"
          onClick={handleEvaluateCompliance}
          disabled={isEvaluating || isDownloading || isLoading}
          className="gap-2"
        >
          <Icon
            name={isEvaluating ? "loader" : "play"}
            size="13px"
            className={isEvaluating ? "animate-spin" : ""}
          />
          {isEvaluating ? "Evaluating..." : "Run Compliance Check"}
        </Button>
      )}

      {showDownloadBtn && handleDownloadReport && (
        <Button
          size="sm"
          onClick={handleDownloadReport}
          disabled={isDownloading || isLoading}
          className="gap-2"
        >
          <Icon
            name={isDownloading ? "loader" : "download"}
            size="13px"
            className={isDownloading ? "animate-spin" : ""}
          />
          {isDownloading ? "Downloading..." : "Download Report"}
        </Button>
      )}

      {showViewAllBtn && onViewAll && (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={onViewAll}
          className="text-primary flex items-center gap-1 text-xs hover:underline cursor-pointer shrink-0 h-8 px-2"
        >
          View All <Icon name="chevron-right" size="14px" />
        </Button>
      )}

      {showBackBtn && onBack && (
        <Button
          size="sm"
          onClick={onBack}
          disabled={isDownloading || isLoading}
        >
          <Icon name="chevron-left" size="13px" /> Back
        </Button>
      )}
    </div>
  );
}

export function ComplianceTable({
  data,
  loading,
  pagination,
  hideToolbar = true,
  className,
  refetch,
}) {
  const renderExpandedRow = useCallback(
    (row) => <ExpandedRowContent row={row} onRefetch={refetch} />,
    [refetch]
  );

  return (
    <div className={`${className}`}>
      <DataTable
        columns={columns}
        data={data}
        loading={loading}
        pagination={pagination}
        renderRowActions={renderRowActions}
        renderExpandedRow={renderExpandedRow}
        entityName="Compliance Reports"
        hideToolbar={hideToolbar}
        className="rounded-none border-none"
      />
    </div>
  );
}

export default ComplianceTable;
export { ComplianceHeaderActions as ComplianceFilters };
