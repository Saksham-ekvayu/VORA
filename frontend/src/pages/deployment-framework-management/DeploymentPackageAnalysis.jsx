import { lazy, useEffect, useState, useMemo, useCallback } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";

import Icon from "@/components/custom/icon/Icon";
import { Button } from "@/components/ui/button";
import {
  Link,
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";
import { useAuth } from "@/context/authContext/useAuth";
import {
  getDeploymentFrameworkPackageByVersion,
  downloadDeploymentFrameworkReport,
  getDeploymentFrameworkPackageDetailWS,
} from "@/services/deploymentFrameworkService";
import { toast } from "sonner";
import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";
import LazyBoundary from "@/components/custom/LazyBoundary";
import DeploymentFrameworkPackageTable from "./components/custom/DeploymentFrameworkPackageTable";

const GapsTable = lazy(() => import("./components/custom/GapTable"));
const ComparisonsTable = lazy(
  () => import("./components/custom/ComparisionTable")
);
import {
  getStatusBadgeProps,
  transformAssignedFrameworks,
} from "./components/helper/deploymentFrameworkHelpers";
import {
  isOrgAuditor,
  STATUS_EXTRACTED,
  STATUS_FAILED,
  STATUS_REVOKED,
  statusVariantMap,
  typeVariantMap,
  STATUS_UPLOADED,
  STATUS_PROCESSING,
  STATUS_PENDING,
  STATUS_COMPLETED,
  STATUS_MERGED,
  STATUS_APPROVED,
  STATUS_REQUESTED,
  STATUS_REJECTED,
} from "@/utils/commonUtils";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import AnalysisActions from "./components/AnalysisActions";
import DeploymentFrameworkBanner from "./components/DeploymentFrameworkBanner";

const ControlsPanel = lazy(() => import("@/components/custom/ControlsPanel"));
const ExpertReviewModal = lazy(() => import("./components/ExpertReviewModal"));
import { useAssignedFrameworks } from "@/hooks/useAssignedFrameworks";
import { useWebSocket } from "@/hooks/useWebSocket";
import SearchInput from "@/components/custom/SearchInput";
import CardWrapper from "@/components/custom/CardWrapper";
import CustomBadge from "@/components/custom/CustomBadge";
import PageTitle from "@/components/custom/PageTitle";
import { useHeaderTitle } from "@/hooks/useHeaderTitle";

const StatusPlaceholder = ({ status, message, type }) => {
  const getStatusConfig = (status) => {
    const normalized = status?.toLowerCase() || STATUS_PENDING;
    switch (normalized) {
      case STATUS_COMPLETED:
        return {
          icon: "verified",
          bgClass: "bg-green-100",
          iconClass: "text-green-600",
        };
      case STATUS_PROCESSING:
      case "in-progress":
        return {
          icon: "loader",
          bgClass: "bg-blue-100",
          iconClass: "text-blue-600",
        };
      case STATUS_FAILED:
        return {
          icon: "alert-circle",
          bgClass: "bg-rose-100",
          iconClass: "text-rose-600",
        };
      default:
        return {
          icon: "clock",
          bgClass: "bg-amber-100",
          iconClass: "text-amber-600",
        };
    }
  };

  const normalized = status?.toLowerCase() || STATUS_PENDING;
  const config = getStatusConfig(status);
  const displayTitle = `${type?.charAt(0).toUpperCase()}${type?.slice(1)} - ${normalized}`;

  return (
    <div className="flex flex-col items-center justify-center p-8 text-center min-h-60 border border-dashed border-border/80 rounded bg-muted/5 m-1">
      <div
        className={`w-12 h-12 rounded ${config.bgClass} flex items-center justify-center mb-3 shadow-xs`}
      >
        <Icon name={config.icon} className={config.iconClass} size="20px" />
      </div>
      <h3 className="font-semibold text-sm text-foreground mb-1">
        {displayTitle}
      </h3>
      {message && normalized === STATUS_FAILED && (
        <div className="mt-3 px-3 py-1.5 bg-rose-500/5 border border-rose-500/20 rounded text-[11px] font-mono text-rose-600 max-w-sm break-all leading-normal">
          {message}
        </div>
      )}
    </div>
  );
};

// Helper to extract and set weightage at control level from deployment points
const enrichControlsWithWeightage = (sections) => {
  if (!sections) return sections;
  return sections.map((section) => ({
    ...section,
    controls: (section.controls || []).map((control) => {
      // If control has weightage, return as is
      if (control.weightage !== undefined) {
        return control;
      }
      // Otherwise, calculate from deployment points (use first deployment point's weightage or average)
      const deploymentPoints = control.deployment_points || [];
      const weightage =
        deploymentPoints.length > 0 ? deploymentPoints[0].weightage || 0 : 0;
      return { ...control, weightage };
    }),
  }));
};

export default function DeploymentPackageAnalysis() {
  const { id } = useParams();
  useHeaderTitle(id, "Deployment Framework Details");
  const [searchParams, setSearchParams] = useSearchParams();
  const packageVersion = searchParams.get("package-version");
  const activeTab = searchParams.get("tab") || "package";
  const navigate = useNavigate();
  const { user } = useAuth();
  const showInternalAuditorActions = isOrgAuditor(user?.role);
  const [globalSearch, setGlobalSearch] = useState("");

  const [activelyExtractingFileIds, setActivelyExtractingFileIds] = useState(
    new Map()
  );

  const handleExtractionTriggered = useCallback((fileId) => {
    setActivelyExtractingFileIds((prev) => {
      const next = new Map(prev);
      next.set(fileId, Date.now());
      return next;
    });
  }, []);

  const handleTabChange = (value) => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        next.set("tab", value);
        return next;
      },
      { replace: true }
    );
  };

  const { assignedFrameworks } = useAssignedFrameworks();

  const [downloading, setDownloading] = useState(false);
  const [expertReviewModal, setExpertReviewModal] = useState({
    open: false,
    action: null,
  });

  const queryClient = useQueryClient();
  const analysisQueryKey = queryKeys.deploymentFrameworks.analysis(id, {
    packageVersion,
  });

  const {
    data: framework = null,
    isPending: loading,
    refetch,
  } = useQuery({
    queryKey: analysisQueryKey,
    enabled: Boolean(id && packageVersion),
    queryFn: async () => {
      try {
        const response = await getDeploymentFrameworkPackageByVersion(
          id,
          packageVersion
        );
        return response?.success ? response.data : null;
      } catch (error) {
        toast.error(error?.message || "Failed to fetch framework details");
        throw error;
      }
    },
  });

  const setFramework = useCallback(
    (updater) => {
      queryClient.setQueryData(analysisQueryKey, (prev) =>
        typeof updater === "function" ? updater(prev ?? null) : updater
      );
    },
    [queryClient, analysisQueryKey]
  );

  const fetchDetails = useCallback(async () => {
    if (!id || !packageVersion) return null;
    const result = await refetch();
    return result.data ?? null;
  }, [id, packageVersion, refetch]);

  useEffect(() => {
    if (!framework) return;
    const docs =
      framework.packages?.find((pkg) => pkg.packageVersion === packageVersion)
        ?.documents || [];
    setActivelyExtractingFileIds((prev) => {
      let changed = false;
      const next = new Map(prev);
      const now = Date.now();

      for (const [fileId, timestamp] of prev.entries()) {
        const doc = docs.find((d) => d.fileId === fileId);
        if (doc) {
          if (
            doc.aiExtraction?.status === STATUS_PROCESSING ||
            doc.aiExtraction?.status === STATUS_UPLOADED ||
            ((doc.aiExtraction?.status === STATUS_EXTRACTED ||
              doc.aiExtraction?.status === STATUS_FAILED) &&
              now - timestamp > 15000)
          ) {
            next.delete(fileId);
            changed = true;
          }
        }
      }
      return changed ? next : prev;
    });
  }, [framework, packageVersion]);

  // Resolve the package matching the query param version, fallback to first package
  const activePackage = useMemo(() => {
    if (!framework?.packages?.length) return null;
    return framework.packages.find(
      (pkg) => pkg.packageVersion === packageVersion
    );
  }, [framework, packageVersion]);
  const isPackageLockedForReview = [
    STATUS_REQUESTED,
    STATUS_APPROVED,
    STATUS_REJECTED,
  ].includes(activePackage?.expertReview?.status);

  const comparisonData = activePackage?.comparison || null;
  const gapAnalysisData = activePackage?.gapAnalysis || null;

  const isComparisonCompleted =
    comparisonData?.status?.toLowerCase() === STATUS_COMPLETED;
  const isGapAnalysisCompleted =
    gapAnalysisData?.status?.toLowerCase() === STATUS_COMPLETED;
  const isReportReady = isComparisonCompleted && isGapAnalysisCompleted;

  const hasDocumentsProcessing = useMemo(() => {
    const docs = activePackage?.documents || [];
    return docs.some(
      (doc) =>
        [STATUS_UPLOADED, STATUS_PROCESSING].includes(
          doc.aiExtraction?.status
        ) || activelyExtractingFileIds.has(doc.fileId)
    );
  }, [activePackage, activelyExtractingFileIds]);

  const isMergeProcessing =
    activePackage?.mergeDocument?.status === STATUS_PROCESSING;
  const isComparisonProcessing = comparisonData?.status === STATUS_PROCESSING;
  const isGapAnalysisProcessing = gapAnalysisData?.status === STATUS_PROCESSING;

  const shouldListen =
    hasDocumentsProcessing ||
    isMergeProcessing ||
    isComparisonProcessing ||
    isGapAnalysisProcessing;

  const getWsClient = useCallback(
    () => getDeploymentFrameworkPackageDetailWS(id, packageVersion),
    [id, packageVersion]
  );

  useWebSocket(getWsClient, {
    enabled: shouldListen,
    onMessage: (data) => {
      setFramework(data);
    },
  });

  const assignedFramework = useMemo(() => {
    return transformAssignedFrameworks(assignedFrameworks, framework);
  }, [assignedFrameworks, framework]);

  const isAssignedFrameworkRevoked =
    assignedFramework?.status === STATUS_REVOKED;
  const isAssignedFrameworkFinalized =
    assignedFramework?.finalization?.isFinalized === true;

  const getDownloadReportTitle = () => {
    if (isAssignedFrameworkRevoked) {
      return "The assigned framework has been revoked";
    }
    if (!isAssignedFrameworkFinalized) {
      return "Finalize the assigned framework before using it";
    }
    if (isReportReady) {
      return "Download deployment framework report";
    }
    return "Report can only be downloaded after both comparison and gap analysis are completed";
  };

  const comparisonBadge = getStatusBadgeProps(
    comparisonData?.status,
    "comparison"
  );
  const gapBadge = getStatusBadgeProps(gapAnalysisData?.status, "gap");
  const mergeBadge = getStatusBadgeProps(
    activePackage?.mergeDocument?.status,
    "merge"
  );
  const status = activePackage?.mergeDocument?.status;

  const handleDownloadReport = async () => {
    if (!framework || !activePackage || !isReportReady) return;
    try {
      setDownloading(true);
      await downloadDeploymentFrameworkReport(
        framework.id || id,
        activePackage.packageVersion,
        `${framework?.frameworkVersion.replace(/[^a-zA-Z0-9]/g, "_")}_report.pdf`
      );
    } catch (error) {
      toast.error(error?.message || "Failed to download report");
    } finally {
      setDownloading(false);
    }
  };

  if (loading) {
    return <LoadingSpinner className="min-h-[calc(100vh-100px)]" />;
  }

  return (
    <div className="space-y-4 mt-2">
      <PageTitle title="Deployment Package Analysis" />
      <CardWrapper
        left={
          <div className="flex items-center gap-3 flex-wrap">
            <div className="w-10 h-10 rounded bg-primary/10 flex items-center justify-center">
              <Icon name="git-alt" size="28px" className="text-primary" />
            </div>

            <div className="flex flex-col">
              <h2 className="text-sm font-semibold text-foreground">
                {framework?.frameworkName}
              </h2>

              <div className="flex items-center gap-2 text-xs text-muted-foreground mt-1 flex-wrap">
                {/* Official framework version */}
                {assignedFramework?.isOwned ? (
                  <Link
                    to={ROUTES.assignedFrameworks.details(
                      framework?.assignedFramework?.id
                    )}
                    className="px-2 py-1 rounded bg-primary/10 text-primary font-medium capitalize hover:underline"
                  >
                    {framework?.frameworkVersion}
                  </Link>
                ) : (
                  <span className="px-2 py-1 rounded bg-primary/10 text-primary font-medium capitalize">
                    {framework?.frameworkVersion}
                  </span>
                )}

                <span className="px-2 py-1 rounded bg-muted text-muted-foreground font-medium text-[11px]">
                  VS
                </span>

                {/* Deployment package version */}
                <span className="px-2 py-1 rounded bg-emerald-100 text-emerald-700 font-medium">
                  Deployment Package v{activePackage?.packageVersion}
                </span>

                {/* Package type badge */}
                {activePackage?.type && (
                  <CustomBadge
                    label={activePackage.type?.replace("-", " ")}
                    color={typeVariantMap[activePackage.type] || "amber"}
                    size="sm"
                  />
                )}

                {/* Package status badge */}
                {activePackage?.status && (
                  <CustomBadge
                    label={activePackage.status}
                    color={statusVariantMap[activePackage.status] || "gray"}
                    size="sm"
                  />
                )}

                {/* Trigger info */}
                {activePackage?.trigger && (
                  <CustomBadge
                    label={activePackage.trigger}
                    color="amber"
                    size="sm"
                  />
                )}
              </div>
            </div>
          </div>
        }
        right={
          <div className="flex items-center gap-2">
            <AnalysisActions
              frameworkId={id}
              currentPackage={activePackage}
              isAssignedFrameworkRevoked={isAssignedFrameworkRevoked}
              isAssignedFrameworkFinalized={isAssignedFrameworkFinalized}
              isSubscriptionExpired={assignedFramework?.isSubscriptionExpired}
              viewContext="comparison-header"
              setExpertReviewModal={setExpertReviewModal}
            />
            <Button
              size="sm"
              onClick={handleDownloadReport}
              disabled={
                downloading ||
                !isReportReady ||
                isAssignedFrameworkRevoked ||
                !isAssignedFrameworkFinalized
              }
              title={getDownloadReportTitle()}
            >
              <Icon
                name={downloading ? "loader" : "download"}
                size="12px"
                className={downloading ? "animate-spin" : ""}
              />
              {downloading ? " Generating..." : " Report"}
            </Button>
            <Button
              size="sm"
              className="shrink-0"
              onClick={() => void navigate(-1)}
            >
              <Icon name="chevron-left" size="14px" />
              Back
            </Button>
          </div>
        }
      >
        <DeploymentFrameworkBanner assignedFramework={assignedFramework} />
        <Tabs value={activeTab} onValueChange={handleTabChange} className="">
          <div className="flex items-center justify-between w-full gap-3 flex-wrap border-b pb-2">
            <TabsList className="w-[40%]">
              <TabsTrigger value="package">Package</TabsTrigger>
              <TabsTrigger value="controls">Controls</TabsTrigger>
              <TabsTrigger value="comparison">Comparison</TabsTrigger>
              <TabsTrigger value="gap-analysis">Gap Analysis</TabsTrigger>
            </TabsList>

            {activeTab !== "package" && (
              <div className="flex items-center gap-2 flex-wrap sm:flex-nowrap">
                <div className="shrink-0">
                  <SearchInput
                    value={globalSearch}
                    onChange={setGlobalSearch}
                    onClear={() => setGlobalSearch("")}
                    placeholder="Search Sections, Controls & DPs..."
                    className="w-50 sm:w-[320px] bg-background h-8 text-xs"
                  />
                </div>
                {(() => {
                  let viewContext;
                  if (activeTab === "controls") {
                    viewContext = "controls-tab";
                  } else if (activeTab === "comparison") {
                    viewContext = "comparison-tab";
                  } else {
                    viewContext = "gap-tab";
                  }
                  return (
                    <AnalysisActions
                      frameworkId={id}
                      currentPackage={activePackage}
                      isAssignedFrameworkRevoked={isAssignedFrameworkRevoked}
                      isAssignedFrameworkFinalized={
                        isAssignedFrameworkFinalized
                      }
                      isSubscriptionExpired={
                        assignedFramework?.isSubscriptionExpired
                      }
                      viewContext={viewContext}
                      onRefresh={() => fetchDetails(false)}
                    />
                  );
                })()}
                {activeTab === "controls" && (
                  <span className={mergeBadge.className}>
                    {mergeBadge.label}
                  </span>
                )}
                {activeTab === "comparison" && (
                  <span className={comparisonBadge.className}>
                    {comparisonBadge.label}
                  </span>
                )}
                {activeTab === "gap-analysis" && (
                  <span className={gapBadge.className}>{gapBadge.label}</span>
                )}
              </div>
            )}
          </div>
          <TabsContent value="package">
            <DeploymentFrameworkPackageTable
              preReleasePackage={activePackage}
              frameworkId={framework?.id}
              documentWidth="max-w-200"
              showAllColumns={true}
              showActions={
                showInternalAuditorActions &&
                !isPackageLockedForReview &&
                !isAssignedFrameworkRevoked &&
                isAssignedFrameworkFinalized
              }
              isReadOnly={
                isPackageLockedForReview ||
                isAssignedFrameworkRevoked ||
                !isAssignedFrameworkFinalized
              }
              onExtractionTriggered={handleExtractionTriggered}
              onSuccess={() => fetchDetails(false)}
            />
          </TabsContent>
          <TabsContent value="controls">
            {status === STATUS_MERGED ? (
              <LazyBoundary>
                <ControlsPanel
                  sections={enrichControlsWithWeightage(
                    activePackage.mergeDocument.controls_data || []
                  )}
                  totalSections={
                    activePackage.mergeDocument.controls_data?.length || 0
                  }
                  totalControls={
                    activePackage.mergeDocument.controls_data?.reduce(
                      (acc, s) => acc + (s.controls?.length || 0),
                      0
                    ) || 0
                  }
                  canModify={false}
                  showApplicability={false}
                  globalSearch={globalSearch}
                />
              </LazyBoundary>
            ) : (
              <StatusPlaceholder
                status={status}
                message={activePackage?.mergeDocument?.message}
                type="merge"
              />
            )}
          </TabsContent>
          <TabsContent value="comparison">
            {comparisonData?.status?.toLowerCase() === STATUS_COMPLETED ? (
              <LazyBoundary>
                <ComparisonsTable
                  comparisonDataSource={comparisonData}
                  packageStatus={activePackage?.status}
                  expertReviewStatus={activePackage?.expertReview?.status}
                  onRefresh={() => fetchDetails(false)}
                  globalSearch={globalSearch}
                />
              </LazyBoundary>
            ) : (
              <StatusPlaceholder
                status={comparisonData?.status}
                message={comparisonData?.message}
                type="comparison"
              />
            )}
          </TabsContent>
          <TabsContent value="gap-analysis">
            {gapAnalysisData?.status?.toLowerCase() === STATUS_COMPLETED ? (
              <LazyBoundary>
                <GapsTable
                  deploymentGaps={gapAnalysisData}
                  packageStatus={activePackage?.status}
                  expertReviewStatus={activePackage?.expertReview?.status}
                  onRefresh={() => fetchDetails(false)}
                  globalSearch={globalSearch}
                />
              </LazyBoundary>
            ) : (
              <StatusPlaceholder
                status={gapAnalysisData?.status}
                message={gapAnalysisData?.message}
                type="gap"
              />
            )}
          </TabsContent>
        </Tabs>
      </CardWrapper>

      {expertReviewModal.open && (
        <LazyBoundary fallback={null}>
          <ExpertReviewModal
            isOpen={expertReviewModal.open}
            onClose={() => setExpertReviewModal({ open: false, action: null })}
            action={expertReviewModal.action}
            frameworkId={framework?.id || id}
            packageVersion={activePackage?.packageVersion}
            packageData={activePackage}
            onSuccess={() => fetchDetails(false)}
          />
        </LazyBoundary>
      )}
    </div>
  );
}
