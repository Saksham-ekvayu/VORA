/* eslint-disable react/prop-types */

import Icon from "@/components/custom/icon/Icon";
import { ErrorFallback } from "@/components/custom/ErrorBoundary";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ROUTES } from "@/routes/constants/route.constant";
import { useAuth } from "@/context/authContext/useAuth";
import { useHeaderTitle } from "@/hooks/useHeaderTitle";
import {
  isOrgAuditor,
  isOrgAdmin,
  STATUS_PENDING,
  STATUS_CONNECTED,
  STATUS_RUNNING,
  STATUS_PROCESSING,
  STATUS_STARTED,
  STATUS_EXTRACTED,
  STATUS_APPROVED,
  STATUS_REQUESTED,
  STATUS_REJECTED,
  STATUS_REVOKED,
  STATUS_DONE,
  STATUS_FAILED,
  STATUS_LOCKED,
  STATUS_UPLOADED,
  typeVariantMap,
} from "@/utils/commonUtils";
import { lazy, useCallback, useEffect, useState, useMemo } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams, useNavigate, Link } from "react-router-dom";
import { queryKeys } from "@/lib/queryKeys";
import LazyBoundary from "@/components/custom/LazyBoundary";
import {
  ConfirmDeleteModal,
  DeleteDeploymentFrameworkModal,
} from "@/components/custom/modal";
import ConfirmModal from "@/components/custom/modal/ConfirmModal";

const MinorPatchModal = lazy(() => import("./components/MinorPatchModal"));
const MajorPatchModal = lazy(() => import("./components/MajorPatchModal"));
const RequestReviewModal = lazy(
  () => import("./components/RequestReviewModal")
);
const ExpertReviewModal = lazy(() => import("./components/ExpertReviewModal"));
import {
  deleteDeploymentFrameworkPackage,
  getDeploymentFrameworkById,
  deleteDeploymentFramework,
  deployDeploymentPackage,
  getDeploymentFrameworkDetailWS,
} from "@/services/deploymentFrameworkService";
import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import { toast } from "sonner";
import DeploymentFrameworkPackageTable from "./components/custom/DeploymentFrameworkPackageTable";
import DeploymentFrameworkVersionHistoryTable from "./components/custom/DeploymentFrameworkVersionHistoryTable";
import { useAssignedFrameworks } from "@/hooks/useAssignedFrameworks";
import DeploymentFrameworkBanner from "./components/DeploymentFrameworkBanner";
import AnalysisActions from "./components/AnalysisActions";

import {
  getPackageViewModel,
  buildGateSteps,
  transformAssignedFrameworks,
} from "./components/helper/deploymentFrameworkHelpers";
import { useWebSocket } from "@/hooks/useWebSocket";
import CardWrapper from "@/components/custom/CardWrapper";
import UserAvatar from "@/components/custom/UserAvatar";
import StatCard from "@/components/custom/StatCard";
import PageTitle from "@/components/custom/PageTitle";
import { useSubscriptionStatus } from "@/hooks/useSubscriptionStatus";

const getFileType = (document) => {
  if (document?.fileType) return document.fileType.toLowerCase();
  const extension = document?.originalFileName?.split(".").pop();
  return extension ? extension.toLowerCase() : "file";
};

const getFileTypeSummary = (documents = []) => {
  const counts = documents.reduce((summary, document) => {
    const fileType = getFileType(document);
    return { ...summary, [fileType]: (summary[fileType] || 0) + 1 };
  }, {});
  return Object.entries(counts).map(([fileType, count]) => ({
    fileType,
    count,
  }));
};

const compareVersions = (versionA = "0.0.0", versionB = "0.0.0") => {
  const partsA = versionA.split(".").map((p) => Number(p) || 0);
  const partsB = versionB.split(".").map((p) => Number(p) || 0);
  for (let i = 0; i < 3; i += 1) {
    if (partsA[i] !== partsB[i]) return partsA[i] - partsB[i];
  }
  return 0;
};

const getLatestPackage = (packages = []) =>
  [...packages].sort((a, b) =>
    compareVersions(b.packageVersion, a.packageVersion)
  )[0];

const DeploymentFrameworkDetailModals = ({
  minorPatchModalOpen,
  setMinorPatchModalOpen,
  majorPatchModalOpen,
  setMajorPatchModalOpen,
  packageToDelete,
  setPackageToDelete,
  frameworkToDelete,
  setFrameworkToDelete,
  requestReviewModalOpen,
  setRequestReviewModalOpen,
  currentPackage,
  currentReviewPackage,
  framework,
  fetchFrameworkDetails,
  handleDeletePackage,
  handleDeleteConfirm,
}) => {
  const isCurrentPackage =
    packageToDelete?.packageVersion === framework?.currentPackageVersion;
  const isOnlyPackage = (framework?.packages?.length || 0) <= 1;
  const remainingPackages = (framework?.packages || []).filter(
    (pkg) => pkg.packageVersion !== packageToDelete?.packageVersion
  );
  const promotedPackage = getLatestPackage(remainingPackages);
  const documentsCount = packageToDelete?.documents?.length || 0;
  const fileTypeSummary = getFileTypeSummary(packageToDelete?.documents);
  const canDeletePackage = !isOnlyPackage;

  const packageBadges = packageToDelete
    ? [
        {
          text: packageToDelete.type || "package",
          className:
            "bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-400",
        },
        {
          text: packageToDelete.status || STATUS_PENDING,
          className:
            "bg-gray-100 text-gray-800 dark:bg-gray-900/30 dark:text-gray-400",
        },
        ...fileTypeSummary.map(({ fileType, count }) => ({
          text: `${count} ${fileType}${count === 1 ? "" : "s"}`,
          className: "bg-background border border-border text-muted-foreground",
        })),
      ]
    : [];

  let packageWarningText = null;
  if (packageToDelete && (isCurrentPackage || isOnlyPackage)) {
    if (isOnlyPackage) {
      packageWarningText =
        "This is the only package in this framework, so it cannot be deleted here. To remove it, delete the full framework.";
    } else {
      packageWarningText = `You are deleting the current package. After deletion, package v${promotedPackage?.packageVersion} will become the current package automatically.`;
    }
  }

  return (
    <>
      {minorPatchModalOpen && (
        <LazyBoundary fallback={null}>
          <MinorPatchModal
            isOpen={minorPatchModalOpen}
            onClose={() => setMinorPatchModalOpen(false)}
            documents={currentPackage?.documents}
            framework={framework}
            onSuccess={fetchFrameworkDetails}
          />
        </LazyBoundary>
      )}
      {majorPatchModalOpen && (
        <LazyBoundary fallback={null}>
          <MajorPatchModal
            isOpen={majorPatchModalOpen}
            onClose={() => setMajorPatchModalOpen(false)}
            framework={framework}
            onSuccess={fetchFrameworkDetails}
          />
        </LazyBoundary>
      )}
      {requestReviewModalOpen && (
        <LazyBoundary fallback={null}>
          <RequestReviewModal
            isOpen={requestReviewModalOpen}
            onClose={() => setRequestReviewModalOpen(false)}
            frameworkId={framework?.id}
            frameworkName={framework?.frameworkName}
            assignedFrameworkId={
              framework?.assignedFrameworkId || framework?.assignedFramework?.id
            }
            packageVersion={
              currentReviewPackage?.packageVersion ||
              currentPackage?.packageVersion
            }
            onSuccess={fetchFrameworkDetails}
          />
        </LazyBoundary>
      )}
      {packageToDelete && (
        <ConfirmDeleteModal
          open={Boolean(packageToDelete)}
          onCancel={() => setPackageToDelete(null)}
          onConfirm={handleDeletePackage}
          title="Delete Package"
          description="Confirm deletion of deployment package. This action cannot be undone."
          bodyText="This will remove the package from the version history. Documents that are not used by another package will also be removed."
          entityIcon="document"
          entityName={`Package v${packageToDelete.packageVersion}`}
          entitySubtitle={`${documentsCount} document${documentsCount === 1 ? "" : "s"}`}
          badges={packageBadges}
          isActionDisabled={!canDeletePackage}
          warningText={packageWarningText}
        />
      )}
      {frameworkToDelete && (
        <DeleteDeploymentFrameworkModal
          open={!!frameworkToDelete}
          onCancel={() => setFrameworkToDelete(null)}
          onConfirm={handleDeleteConfirm}
          framework={frameworkToDelete}
        />
      )}
    </>
  );
};

const useDeploymentFrameworkActions = ({
  id,
  packageToDelete,
  setPackageToDelete,
  frameworkToDelete,
  setFrameworkToDelete,
  fetchFrameworkDetails,
  navigate,
}) => {
  const handleDeletePackage = async () => {
    if (!packageToDelete) return;
    try {
      const response = await deleteDeploymentFrameworkPackage(
        id,
        packageToDelete.packageVersion
      );
      toast.success(response.message || "Package deleted successfully");
      setPackageToDelete(null);
      await fetchFrameworkDetails(true);
    } catch (error) {
      console.error("Error deleting package:", error);
      toast.error(error?.message || "Failed to delete package");
    }
  };

  const handleDeleteConfirm = async () => {
    if (!frameworkToDelete) return;
    try {
      const result = await deleteDeploymentFramework(frameworkToDelete.id);
      toast.success(result.message || "Framework deleted successfully");
      setFrameworkToDelete(null);
      void navigate(ROUTES.deploymentFrameworks.list);
    } catch (error) {
      console.error("Delete framework error:", error);
      toast.error(error.message || "Failed to delete framework");
    }
  };

  return {
    handleDeletePackage,
    handleDeleteConfirm,
  };
};

const useFrameworkData = (id) => {
  const queryClient = useQueryClient();
  const detailQueryKey = queryKeys.deploymentFrameworks.detail(id);

  const {
    data: framework = null,
    isPending: loading,
    refetch,
  } = useQuery({
    queryKey: detailQueryKey,
    enabled: Boolean(id),
    queryFn: async () => {
      try {
        const response = await getDeploymentFrameworkById(id);
        return response?.success ? response.data : null;
      } catch (error) {
        toast.error(error?.message || "Failed to fetch framework details");
        throw error;
      }
    },
  });

  const setFramework = useCallback(
    (updater) => {
      queryClient.setQueryData(detailQueryKey, (prev) =>
        typeof updater === "function" ? updater(prev ?? null) : updater
      );
    },
    [queryClient, detailQueryKey]
  );

  const fetchFrameworkDetails = useCallback(async () => {
    if (!id) return null;
    const result = await refetch();
    return result.data ?? null;
  }, [id, refetch]);

  return {
    loading,
    framework,
    setFramework,
    fetchFrameworkDetails,
  };
};

// ─── main component ───────────────────────────────────────────────────────────

const DeploymentFrameworkDetail = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const showInternalAuditorActions = isOrgAuditor(user?.role);
  const [minorPatchModalOpen, setMinorPatchModalOpen] = useState(false);
  const [majorPatchModalOpen, setMajorPatchModalOpen] = useState(false);
  const [packageToDelete, setPackageToDelete] = useState(null);
  const [frameworkToDelete, setFrameworkToDelete] = useState(null);
  const [requestReviewModalOpen, setRequestReviewModalOpen] = useState(false);
  const [expertReviewModal, setExpertReviewModal] = useState({
    open: false,
    action: null, // "approve" | "return"
  });
  const [activelyExtractingFileIds, setActivelyExtractingFileIds] = useState(
    new Set()
  );
  const [deployModalOpen, setDeployModalOpen] = useState(false);
  const [refreshingForMinorPatch, setRefreshingForMinorPatch] = useState(false);

  const { loading, framework, setFramework, fetchFrameworkDetails } =
    useFrameworkData(id);

  const handleOpenMinorPatchModal = async () => {
    if (refreshingForMinorPatch) return;

    setRefreshingForMinorPatch(true);
    try {
      const latestFramework = await fetchFrameworkDetails(true);
      if (!latestFramework) {
        toast.error("Failed to refresh deployment framework details.");
        return;
      }
      setMinorPatchModalOpen(true);
    } catch (error) {
      toast.error(
        error?.message || "Failed to refresh deployment framework details."
      );
    } finally {
      setRefreshingForMinorPatch(false);
    }
  };

  const handleExtractionTriggered = useCallback((fileId) => {
    setActivelyExtractingFileIds((prev) => {
      const next = new Set(prev);
      next.add(fileId);
      return next;
    });
  }, []);

  // Reusable hook to handle dynamic breadcrumb/header title
  useHeaderTitle(id, "Deployment Framework Details");

  const { assignedFrameworks, loading: loadingAssignedFramework } =
    useAssignedFrameworks();

  // Transform framework assignments to include labels and other necessary info for display
  const assignedFramework = transformAssignedFrameworks(
    assignedFrameworks,
    framework,
    loadingAssignedFramework
  );

  const packageViewModel = getPackageViewModel(framework);
  const currentPackage = packageViewModel.currentPackage;
  const preReleasePackage = packageViewModel.preReleasePackage;
  const livePackage = packageViewModel.livePackage;
  const currentReviewPackage = packageViewModel.currentReviewPackage;
  const expertReviewStatus = currentReviewPackage?.expertReview?.status;
  const isAwaitingExpertReview = expertReviewStatus === STATUS_REQUESTED;
  const isPackageLockedForReview = [
    STATUS_REQUESTED,
    STATUS_APPROVED,
    STATUS_REJECTED,
  ].includes(expertReviewStatus);

  const handleDeployPackage = async () => {
    if (!currentReviewPackage) return;
    try {
      const response = await deployDeploymentPackage(
        id,
        currentReviewPackage.packageVersion
      );
      toast.success(response.message || "Package deployed successfully");
      await fetchFrameworkDetails(true);
    } catch (error) {
      console.error("Error deploying package:", error);
      toast.error(error?.message || "Failed to deploy package");
      throw error;
    }
  };

  const runningStatuses = useMemo(
    () =>
      new Set([
        STATUS_CONNECTED,
        STATUS_STARTED,
        STATUS_PROCESSING,
        STATUS_RUNNING,
      ]),
    []
  );

  const isMergeCurrentlyRunning = useMemo(() => {
    const mergeStatus = currentPackage?.mergeDocument?.status?.toLowerCase();
    return runningStatuses.has(mergeStatus);
  }, [currentPackage, runningStatuses]);

  const isAnalysisCurrentlyRunning = useMemo(() => {
    const comparisonStatus = currentPackage?.comparison?.status?.toLowerCase();
    const gapStatus = currentPackage?.gapAnalysis?.status?.toLowerCase();
    return (
      runningStatuses.has(comparisonStatus) || runningStatuses.has(gapStatus)
    );
  }, [currentPackage, runningStatuses]);

  useEffect(() => {
    if (!framework) return;
    const docs = preReleasePackage?.documents || [];
    setActivelyExtractingFileIds((prev) => {
      let changed = false;
      const next = new Set(prev);
      for (const fileId of prev) {
        const doc = docs.find((d) => d.fileId === fileId);
        if (
          doc &&
          (doc.aiExtraction?.status === STATUS_EXTRACTED ||
            doc.aiExtraction?.status === STATUS_FAILED)
        ) {
          next.delete(fileId);
          changed = true;
        }
      }
      return changed ? next : prev;
    });
  }, [framework, preReleasePackage]);

  const hasDocumentsProcessing = useMemo(() => {
    const docs = preReleasePackage?.documents || [];
    return (
      docs.some(
        (doc) =>
          [STATUS_UPLOADED, STATUS_PROCESSING].includes(
            doc.aiExtraction?.status
          ) || activelyExtractingFileIds.has(doc.fileId)
      ) ?? false
    );
  }, [preReleasePackage, activelyExtractingFileIds]);

  const shouldListen =
    hasDocumentsProcessing ||
    isAnalysisCurrentlyRunning ||
    isMergeCurrentlyRunning;

  const getWsClient = useCallback(
    () => getDeploymentFrameworkDetailWS(id),
    [id]
  );

  useWebSocket(getWsClient, {
    enabled: shouldListen,
    onMessage: (data) => {
      setFramework(data);
    },
  });

  const { handleDeletePackage, handleDeleteConfirm } =
    useDeploymentFrameworkActions({
      id,
      packageToDelete,
      setPackageToDelete,
      frameworkToDelete,
      setFrameworkToDelete,
      fetchFrameworkDetails,
      navigate,
    });

  const canDelete = useMemo(() => {
    const userRole = user?.role;
    const isAuthorized = isOrgAuditor(userRole) || isOrgAdmin(userRole);
    return isAuthorized && framework?.requestReview?.status !== STATUS_APPROVED;
  }, [user, framework]);

  const subscriptionInfo = useSubscriptionStatus(assignedFramework);
  const isSubscriptionExpired = subscriptionInfo.isExpired;

  if (loading) {
    return <LoadingSpinner className={"min-h-[calc(100vh-100px)]"} />;
  }

  if (!framework) {
    return (
      <ErrorFallback
        error="Framework not found."
        onBack={() => void navigate(-1)}
        title="Framework Not Found"
        description="We couldn't find the requested deployment framework."
        badgeLabel="Not Found"
        variant="page"
      />
    );
  }

  const fallbackExpert = framework?.assignedFramework?.primaryExpert || null;
  const gateSteps = buildGateSteps(
    currentReviewPackage,
    fallbackExpert,
    user?.role,
    isSubscriptionExpired
  );

  const isAssignedFrameworkRevoked =
    assignedFramework?.status === STATUS_REVOKED;
  const isAssignedFrameworkFinalized =
    assignedFramework?.finalization?.isFinalized === true;

  return (
    <div className="space-y-2 my-2">
      <PageTitle title="Deployment Framework Details" />
      {/* ── Revoked Banner ── */}
      <DeploymentFrameworkBanner assignedFramework={assignedFramework} />

      {/* ── 3 stat cards ── */}
      <CardWrapper
        left={
          assignedFramework?.isOwned ? (
            <Link
              to={ROUTES.assignedFrameworks.details(
                framework?.assignedFramework?.id
              )}
            >
              <div className="flex items-center gap-2">
                <div className="flex items-center justify-center h-10 w-10 rounded bg-primary/12 text-primary">
                  <Icon name="security" size="24px" />
                </div>
                <div className="flex flex-col">
                  <span className="text-base font-bold text-foreground hover:underline hover:text-primary">
                    {framework?.frameworkName}
                  </span>
                  <p className="text-[11px] text-muted-foreground">
                    {framework?.frameworkVersion} · Active Standard
                  </p>
                </div>
              </div>
            </Link>
          ) : (
            <div className="flex items-center gap-2">
              <div className="flex items-center justify-center h-10 w-10 rounded bg-primary/12 text-primary">
                <Icon name="security" size="24px" />
              </div>
              <div className="flex flex-col">
                <span className="text-base font-bold text-foreground hover:underline hover:text-primary">
                  {framework?.frameworkName}
                </span>
                <p className="text-[11px] text-muted-foreground">
                  {framework?.frameworkVersion} · Active Standard
                </p>
              </div>
            </div>
          )
        }
        right={
          <div className="flex items-center gap-2">
            {showInternalAuditorActions && (
              <>
                <Button
                  size="xs"
                  onClick={handleOpenMinorPatchModal}
                  disabled={
                    isAssignedFrameworkRevoked ||
                    !isAssignedFrameworkFinalized ||
                    isAwaitingExpertReview ||
                    refreshingForMinorPatch ||
                    isSubscriptionExpired
                  }
                >
                  <Icon name="git-alt" size={13} /> Minor Patch
                </Button>
                <Button
                  size="xs"
                  onClick={() => setMajorPatchModalOpen(true)}
                  disabled={
                    isAssignedFrameworkRevoked ||
                    !isAssignedFrameworkFinalized ||
                    isAwaitingExpertReview ||
                    isSubscriptionExpired
                  }
                >
                  <Icon name="rocket" size={13} /> Major Version
                </Button>
              </>
            )}
            {canDelete && (
              <Button
                variant="destructive"
                size="xs"
                onClick={() => setFrameworkToDelete(framework)}
                className="gap-2"
              >
                <Icon name="delete" size={13} /> Delete Framework
              </Button>
            )}
            <Button
              variant="default"
              size="xs"
              onClick={() => void navigate(-1)}
              className="gap-2"
            >
              <Icon name="chevron-left" size={13} /> Back
            </Button>
          </div>
        }
      >
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {/* current version */}
          <StatCard
            title="Current Package Version"
            icon="tag"
            iconColor="text-amber-500"
            iconBg="bg-amber-500/10"
            borderColor="border-amber-500/40"
          >
            <div className="flex items-center gap-2 flex-wrap mt-0.5">
              <span className="text-base font-bold text-foreground">
                v{preReleasePackage?.packageVersion}
              </span>
              <Badge
                variant={typeVariantMap[preReleasePackage?.type] || "default"}
                className="capitalize"
              >
                {preReleasePackage?.type}
              </Badge>
            </div>
          </StatCard>

          {/* last deployed */}
          <StatCard
            title="Last Deployed Version"
            icon="rocket"
            iconColor="text-green-500"
            iconBg="bg-green-500/10"
            borderColor="border-green-500/40"
          >
            {livePackage?.createdAt ? (
              <>
                <div className="flex items-center gap-2 flex-wrap mt-0.5">
                  <span className="text-base font-bold text-foreground">
                    v{livePackage?.packageVersion}
                  </span>
                  <Badge variant="green">Live</Badge>
                </div>
                <p className="text-[11px] text-muted-foreground mt-1">
                  Deployed on{" "}
                  {formatDateWithMonthNameAndTime(livePackage?.createdAt)}
                </p>
              </>
            ) : (
              <Badge variant="amber" className="mt-1">
                Not deployed yet
              </Badge>
            )}
          </StatCard>

          {/* uploaded by */}
          <StatCard
            title="Uploaded By"
            icon="user"
            iconColor="text-primary"
            iconBg="bg-primary/10"
            borderColor="border-primary/40"
          >
            <div className="flex items-center gap-3">
              <UserAvatar user={framework?.uploadedBy} className="h-9 w-9" />
              <div className="flex flex-col overflow-hidden">
                <span className="text-sm font-bold text-foreground truncate">
                  {framework?.uploadedBy?.name}
                </span>
                <span className="text-[11px] text-muted-foreground truncate">
                  {framework?.uploadedBy?.email}
                </span>
              </div>
            </div>
          </StatCard>
        </div>
      </CardWrapper>

      {/* ── deployment package table and sign off ── */}
      <CardWrapper
        left={
          <div>
            <h2 className="text-sm font-semibold text-foreground flex items-center gap-2">
              <Icon name="folder" size="16px" className="text-primary" />
              Deployment Package
            </h2>
            <p className="text-[11px] text-muted-foreground mt-0.5">
              {preReleasePackage?.documents?.length || 0} documents · Current
              version:{" "}
              <strong>v{preReleasePackage?.packageVersion || "N/A"}</strong>
            </p>
          </div>
        }
        right={
          <div className="flex flex-col gap-0">
            <p className="text-xs text-muted-foreground text-right">
              Last updated:{" "}
              {preReleasePackage?.updatedAt
                ? formatDateWithMonthNameAndTime(preReleasePackage.updatedAt)
                : "N/A"}
            </p>
            {showInternalAuditorActions && (
              <Button
                variant="link"
                size="xs"
                onClick={handleOpenMinorPatchModal}
                className="flex items-center gap-1.5 text-[12px] text-primary"
                disabled={
                  isAssignedFrameworkRevoked ||
                  !isAssignedFrameworkFinalized ||
                  isAwaitingExpertReview ||
                  refreshingForMinorPatch ||
                  isSubscriptionExpired
                }
              >
                <Icon name="plus" size={13} /> Upload another document
              </Button>
            )}
          </div>
        }
      >
        <div className="grid grid-cols-2 gap-2">
          <DeploymentFrameworkPackageTable
            preReleasePackage={preReleasePackage}
            frameworkId={framework?.id}
            showActions={
              showInternalAuditorActions &&
              !isPackageLockedForReview &&
              !isSubscriptionExpired
            }
            showViewAction={false}
            isReadOnly={isPackageLockedForReview || isSubscriptionExpired}
            onExtractionTriggered={handleExtractionTriggered}
            onSuccess={() => fetchFrameworkDetails(true)}
            documentWidth="max-w-65"
            tableMaxHeight="320px"
          />
          <CardWrapper
            left={
              <h2 className="text-sm font-semibold text-foreground flex items-center gap-2">
                🏅 Deployment Framework Progress
              </h2>
            }
            right={
              <AnalysisActions
                frameworkId={id}
                currentPackage={currentReviewPackage}
                isAssignedFrameworkRevoked={
                  isAssignedFrameworkRevoked || isSubscriptionExpired
                }
                isAssignedFrameworkFinalized={isAssignedFrameworkFinalized}
                viewContext="detail"
                onRefresh={() => fetchFrameworkDetails(true)}
                setRequestReviewModalOpen={setRequestReviewModalOpen}
                setExpertReviewModal={setExpertReviewModal}
                setDeployModalOpen={setDeployModalOpen}
              />
            }
          >
            {(() => {
              const lastCompletedIndex = [...gateSteps]
                .reverse()
                .findIndex((s) => s.status === STATUS_DONE);
              const activeIndex =
                lastCompletedIndex === -1
                  ? -1
                  : gateSteps.length - 1 - lastCompletedIndex;
              const activeStep =
                gateSteps.find(
                  (s) =>
                    s.status === STATUS_PENDING || s.status === STATUS_FAILED
                ) ||
                gateSteps.find(
                  (s) =>
                    s.status === STATUS_DONE &&
                    s.title.toLowerCase().includes("deploy")
                ) ||
                gateSteps[0];

              return (
                <div className="space-y-3">
                  {/* Stepper container */}
                  <div className="relative flex items-center justify-between w-full px-2 py-3 bg-muted/10 dark:bg-muted/5 border border-border/50 rounded">
                    {/* Progress lines container */}
                    <div className="absolute left-0 w-full top-6 h-0.5 z-0">
                      {/* Background gray line */}
                      <div
                        className="absolute top-0 h-full bg-muted dark:bg-muted/30 rounded"
                        style={{
                          left: "30px",
                          width: `calc( (100% - 16px) * ${(2 * gateSteps.length - 1) / (2 * gateSteps.length)} + 8px - 30px )`,
                        }}
                      />
                      {/* Foreground green line */}
                      <div
                        className="absolute top-0 h-full bg-green-500 rounded transition-all duration-500 ease-in-out"
                        style={{
                          left: "30px",
                          width:
                            activeIndex === -1
                              ? "0px"
                              : `calc( (100% - 16px) * ${(2 * activeIndex + 1) / (2 * gateSteps.length)} + 8px - 30px )`,
                        }}
                      />
                    </div>

                    {gateSteps.map((step, i) => {
                      const cleanTitle = step.title
                        .replace("AI ", "")
                        .replace(" Completed", "")
                        .replace(" Running", "")
                        .replace(" Pending", "");

                      return (
                        <div
                          key={step.title}
                          className="flex flex-col items-center relative z-10 flex-1"
                        >
                          <div
                            className={`w-6 h-6 rounded flex items-center justify-center text-[10px] font-semibold border-2 border-background dark:border-card transition-all duration-200 shadow-sm
                              ${step.status === STATUS_DONE ? "bg-green-500 text-white" : ""}
                              ${step.status === STATUS_RUNNING || step.isLoading ? "bg-amber-500 text-white" : ""}
                              ${step.status === STATUS_PENDING && !step.isLoading ? "bg-amber-400 text-white animate-pulse" : ""}
                              ${step.status === STATUS_FAILED ? "bg-rose-500 text-white animate-bounce" : ""}
                              ${step.status === STATUS_LOCKED ? "bg-muted text-muted-foreground border-border" : ""}
                            `}
                          >
                            {step.status === STATUS_DONE && (
                              <Icon name="check" size={10} />
                            )}
                            {(step.status === STATUS_RUNNING ||
                              step.isLoading) && (
                              <Icon
                                name="loader"
                                size={10}
                                className="animate-spin text-white"
                              />
                            )}
                            {step.status === STATUS_PENDING &&
                              !step.isLoading && (
                                <Icon name="clock" size={10} />
                              )}
                            {step.status === STATUS_FAILED && (
                              <Icon name="close" size={10} />
                            )}
                            {step.status === STATUS_LOCKED && i + 1}
                          </div>

                          <span
                            className={`text-[9px] font-semibold text-center mt-1.5 leading-tight block truncate px-0.5
                              ${step.status === STATUS_LOCKED ? "text-muted-foreground/80" : "text-foreground"}
                            `}
                            title={cleanTitle}
                          >
                            {cleanTitle}
                          </span>
                        </div>
                      );
                    })}
                  </div>

                  {/* Active step details box */}
                  {activeStep && (
                    <div
                      className={`p-2.5 rounded border text-[11px] flex items-start gap-2.5 transition-all duration-300
                        ${activeStep.status === STATUS_DONE ? "bg-green-500/5 border-green-500/25 text-foreground" : ""}
                        ${activeStep.status === STATUS_PENDING ? "bg-amber-500/5 border-amber-500/25 text-foreground shadow-xs" : ""}
                        ${activeStep.status === STATUS_FAILED ? "bg-rose-500/5 border-rose-500/25 text-foreground" : ""}
                      `}
                    >
                      <div className="shrink-0 mt-0.5">
                        {activeStep.status === STATUS_DONE && (
                          <Icon
                            name="check"
                            size={13}
                            className="text-green-500"
                          />
                        )}
                        {activeStep.status === STATUS_PENDING && (
                          <Icon
                            name="clock"
                            size={13}
                            className="text-amber-500 animate-pulse"
                          />
                        )}
                        {activeStep.status === STATUS_FAILED && (
                          <Icon
                            name="close"
                            size={13}
                            className="text-rose-500"
                          />
                        )}
                      </div>
                      <div className="flex-1 min-w-0">
                        <span className="font-semibold text-foreground">
                          {activeStep.title}
                        </span>
                        <span className="text-muted-foreground ml-1.5">
                          — {activeStep.desc}
                        </span>
                        {activeStep.meta && (
                          <p className="text-muted-foreground text-[10px] font-medium mt-0.5">
                            {activeStep.meta}
                          </p>
                        )}
                        {activeStep.comment && (
                          <div
                            className={`mt-2 p-2 border rounded ${
                              activeStep.status === STATUS_FAILED
                                ? "bg-rose-500/10 border-rose-500/20 text-rose-800 dark:text-rose-300"
                                : "bg-emerald-500/10 border-emerald-500/20 text-emerald-800 dark:text-emerald-300"
                            }`}
                          >
                            <span className="font-semibold block mb-0.5">
                              Expert Comment:
                            </span>
                            <span className="italic">{activeStep.comment}</span>
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              );
            })()}
          </CardWrapper>
        </div>
      </CardWrapper>

      {/* ── version history ── */}
      <CardWrapper
        left={
          <div className="flex flex-col">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-semibold text-foreground flex items-center gap-2">
                <Icon name="history" size={15} /> Version History
              </h2>
              <Badge variant="blue">
                {framework?.packages?.length || 0} versions
              </Badge>
            </div>
            <p className="text-[11px] text-muted-foreground">
              Review and manage previous versions of this deployment framework.
              Statuses: <span className="text-primary font-bold">Pending</span>{" "}
              (under review),{" "}
              <span className="text-primary font-bold">Returned</span> (changes
              requested), <span className="text-primary font-bold">Live</span>{" "}
              (currently active), and{" "}
              <span className="text-primary font-bold">Superseded</span>{" "}
              (replaced by a newer version).
            </p>
          </div>
        }
      >
        <div className="">
          <DeploymentFrameworkVersionHistoryTable
            framework={framework}
            setPackageToDelete={setPackageToDelete}
            currentPackage={currentPackage}
          />
        </div>
      </CardWrapper>

      <DeploymentFrameworkDetailModals
        minorPatchModalOpen={minorPatchModalOpen}
        setMinorPatchModalOpen={setMinorPatchModalOpen}
        majorPatchModalOpen={majorPatchModalOpen}
        setMajorPatchModalOpen={setMajorPatchModalOpen}
        packageToDelete={packageToDelete}
        setPackageToDelete={setPackageToDelete}
        frameworkToDelete={frameworkToDelete}
        setFrameworkToDelete={setFrameworkToDelete}
        requestReviewModalOpen={requestReviewModalOpen}
        setRequestReviewModalOpen={setRequestReviewModalOpen}
        currentPackage={currentPackage}
        currentReviewPackage={currentReviewPackage}
        framework={framework}
        fetchFrameworkDetails={fetchFrameworkDetails}
        handleDeletePackage={handleDeletePackage}
        handleDeleteConfirm={handleDeleteConfirm}
      />

      {expertReviewModal.open && (
        <LazyBoundary fallback={null}>
          <ExpertReviewModal
            isOpen={expertReviewModal.open}
            onClose={() => setExpertReviewModal({ open: false, action: null })}
            action={expertReviewModal.action}
            frameworkId={framework?.id}
            packageVersion={currentReviewPackage?.packageVersion}
            packageData={currentReviewPackage}
            onSuccess={() => fetchFrameworkDetails(false)}
          />
        </LazyBoundary>
      )}
      <ConfirmModal
        open={deployModalOpen}
        onCancel={() => setDeployModalOpen(false)}
        onConfirm={handleDeployPackage}
        title="Deploy Package"
        description="Confirm deployment to the live environment."
        actionLabel="Deploy Package"
        savingLabel="Deploying..."
        actionIcon="rocket"
        actionVariant="default"
        icon="rocket"
      >
        <div className="text-sm text-foreground">
          Are you sure you want to deploy package{" "}
          <strong>v{currentReviewPackage?.packageVersion}</strong>?
          <div className="mt-1 text-muted-foreground text-xs">
            This will make it the live active version for this framework.
          </div>
        </div>
      </ConfirmModal>
    </div>
  );
};

export default DeploymentFrameworkDetail;
