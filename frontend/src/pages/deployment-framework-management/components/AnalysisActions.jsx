import { useState, useMemo } from "react";
import { Button } from "@/components/ui/button";
import Icon from "@/components/custom/icon/Icon";
import { toast } from "sonner";
import { useNavigate } from "react-router-dom";
import useDeploymentFrameworkRoutes from "@/hooks/useDeploymentFrameworkRoutes";
import { useAuth } from "@/context/authContext/useAuth";
import {
  isOrgAdmin,
  isOrgAuditor,
  isOrgExpert,
  STATUS_EXTRACTED,
  STATUS_PENDING,
  STATUS_APPROVED,
  STATUS_MERGED,
  STATUS_COMPLETED,
  STATUS_FAILED,
  STATUS_LIVE,
  STATUS_PROCESSING,
  STATUS_REQUESTED,
  STATUS_REJECTED,
} from "@/utils/commonUtils";
import {
  mergeDeploymentFrameworkControls,
  runAnalysis,
  runComparison,
  runGapAnalysis,
} from "@/services/deploymentFrameworkService";

// --- Hook for API calls ---
const useAnalysisOperations = (frameworkId, packageVersion, onRefresh) => {
  const [mergeRunning, setMergeRunning] = useState(false);
  const [analysisRunning, setAnalysisRunning] = useState(false);
  const [comparisonRunning, setComparisonRunning] = useState(false);
  const [gapAnalysisRunning, setGapAnalysisRunning] = useState(false);

  const handleMergeControls = async () => {
    try {
      setMergeRunning(true);
      const response = await mergeDeploymentFrameworkControls(
        frameworkId,
        packageVersion
      );
      if (response.success) {
        toast.success(response.message || "Controls merged successfully");
        if (onRefresh) onRefresh();
      } else {
        toast.error(response.message || "Failed to merge controls");
      }
    } catch (error) {
      toast.error(error.message || "An error occurred");
    } finally {
      setMergeRunning(false);
    }
  };

  const handleRunAnalysis = async () => {
    try {
      setAnalysisRunning(true);
      const response = await runAnalysis(frameworkId, packageVersion);
      if (response.success) {
        toast.success(response.message);
        if (onRefresh) onRefresh();
      } else {
        toast.error(response.message);
      }
    } catch (error) {
      toast.error(error.message);
    } finally {
      setAnalysisRunning(false);
    }
  };

  const handleRunComparison = async () => {
    try {
      setComparisonRunning(true);
      const response = await runComparison(frameworkId, packageVersion);
      if (response.success) {
        toast.success(response.message);
        if (onRefresh) onRefresh();
      } else {
        toast.error(response.message);
      }
    } catch (error) {
      toast.error(error.message);
    } finally {
      setComparisonRunning(false);
    }
  };

  const handleRunGapAnalysis = async () => {
    try {
      setGapAnalysisRunning(true);
      const response = await runGapAnalysis(frameworkId, packageVersion);
      if (response.success) {
        toast.success(response.message);
        if (onRefresh) onRefresh();
      } else {
        toast.error(response.message);
      }
    } catch (error) {
      toast.error(error.message);
    } finally {
      setGapAnalysisRunning(false);
    }
  };

  return {
    mergeRunning,
    analysisRunning,
    comparisonRunning,
    gapAnalysisRunning,
    handleMergeControls,
    handleRunAnalysis,
    handleRunComparison,
    handleRunGapAnalysis,
  };
};

// --- Sub-components for specific views ---

const MergeButton = ({ state, onMerge }) => {
  if (state.isCurrentPackageLive || state.isPackageLockedForReview) return null;

  let mergeBtnText = "Merge Controls";
  if (state.isMergeCurrentlyRunning) mergeBtnText = "Merging...";
  else if (state.isMergeCompleted || state.isMergeFailed)
    mergeBtnText = "Re-run Merge";

  const isDisabled =
    state.isSubscriptionExpired ||
    state.isAssignedFrameworkRevoked ||
    !state.isAssignedFrameworkFinalized ||
    state.isMergeCurrentlyRunning ||
    !state.areAllDocumentsExtracted;

  let buttonTitle = mergeBtnText;
  if (state.isSubscriptionExpired) {
    buttonTitle = "Subscription expired. Action locked.";
  } else if (!state.areAllDocumentsExtracted) {
    buttonTitle =
      "All uploaded documents must be successfully AI extracted first.";
  }

  return (
    <Button
      size="xs"
      onClick={onMerge}
      disabled={isDisabled}
      title={buttonTitle}
      className="mr-1"
    >
      <Icon
        name={state.isMergeCurrentlyRunning ? "loader" : "git-merge"}
        size={11}
        className={`animate-${state.isMergeCurrentlyRunning ? "spin" : ""}`}
      />{" "}
      {mergeBtnText}
    </Button>
  );
};

const DetailViewActions = ({ state, actions, userRole }) => {
  const showInternalAuditorActions = isOrgAuditor(userRole);
  const isGlobalExpert = isOrgExpert(userRole);
  const isAdministrator = isOrgAdmin(userRole);
  const showApproveReturn =
    isGlobalExpert && state.expertReviewStatus === STATUS_REQUESTED;

  let analysisButtonText = "Run Analysis";
  if (state.isAnalysisCurrentlyRunning) {
    analysisButtonText = "Analysis Running...";
  } else if (state.isAnalysisCompleted || state.isAnalysisFailed) {
    analysisButtonText = "Re-run Analysis";
  }

  const canRequestOrChangeReview =
    state.isAnalysisCompleted &&
    !state.isCurrentPackageLive &&
    (!state.expertReviewStatus || state.expertReviewStatus === STATUS_PENDING);

  const requestReviewButtonText = "Submit for Review";
  const requestReviewTitle =
    "Submit this package to the assigned Org Expert for review";

  // Determine the single next primary action for the Auditor:
  // Step 1: Controls Merge (if not completed)
  const isMergeNext =
    showInternalAuditorActions &&
    !state.isPackageLockedForReview &&
    !state.isCurrentPackageLive &&
    !state.isMergeCompleted;

  // Step 2: Run Analysis (if merge is completed but comparison or gap analysis is not completed)
  const isAnalysisNext =
    showInternalAuditorActions &&
    !state.isPackageLockedForReview &&
    !state.isCurrentPackageLive &&
    state.isMergeCompleted &&
    !state.isAnalysisCompleted;

  // Step 3: Submit for Review (if all analyses are completed and review is not yet requested/locked)
  const isSubmitReviewNext =
    showInternalAuditorActions && canRequestOrChangeReview;

  // Step 4: Deploy Package - exclusively for Org Admin once approved by Expert
  const canDeploy =
    isAdministrator &&
    !state.isSubscriptionExpired &&
    state.isAssignedFrameworkFinalized &&
    !state.isAssignedFrameworkRevoked &&
    state.isGlobalExpertReviewApproved &&
    !state.isCurrentPackageLive;

  return (
    <div className="flex items-center gap-2">
      {showApproveReturn && state.setExpertReviewModal && (
        <>
          <Button
            variant="default"
            size="xs"
            disabled={state.isSubscriptionExpired}
            onClick={() =>
              state.setExpertReviewModal({ open: true, action: "approve" })
            }
          >
            <Icon name="check" size={12} className="mr-1" /> Approve
          </Button>
          <Button
            variant="destructive"
            size="xs"
            disabled={state.isSubscriptionExpired}
            onClick={() =>
              state.setExpertReviewModal({ open: true, action: "return" })
            }
          >
            <Icon name="close" size={12} className="mr-1" /> Return
          </Button>
        </>
      )}

      {showInternalAuditorActions && (
        <>
          {isMergeNext && (
            <MergeButton state={state} onMerge={actions.handleMergeControls} />
          )}

          {isAnalysisNext && (
            <Button
              size="xs"
              onClick={actions.handleRunAnalysis}
              disabled={
                state.isSubscriptionExpired ||
                state.isAssignedFrameworkRevoked ||
                !state.isAssignedFrameworkFinalized ||
                state.isAnalysisCurrentlyRunning
              }
              title="Run AI gap analysis and comparison."
            >
              <Icon
                name={state.isAnalysisCurrentlyRunning ? "loader" : "play"}
                size={11}
                className={`animate-${state.isAnalysisCurrentlyRunning ? "spin" : ""}`}
              />{" "}
              {analysisButtonText}
            </Button>
          )}

          {isSubmitReviewNext && state.setRequestReviewModalOpen && (
            <Button
              size="xs"
              onClick={() => state.setRequestReviewModalOpen(true)}
              disabled={
                state.isAssignedFrameworkRevoked ||
                !state.isAssignedFrameworkFinalized ||
                state.isAnalysisCurrentlyRunning
              }
              title={requestReviewTitle}
            >
              <Icon name="verified" size={11} /> {requestReviewButtonText}
            </Button>
          )}
        </>
      )}

      {canDeploy && state.setDeployModalOpen && (
        <Button
          size="xs"
          onClick={() => state.setDeployModalOpen(true)}
          className="bg-green-600 hover:bg-green-700 text-white"
          title="Deploy this package version"
        >
          <Icon name="rocket" size={11} /> Deploy Package
        </Button>
      )}

      <Button
        size="xs"
        onClick={() => {
          void actions.navigate(
            actions.deploymentFrameworkRoutes.packageAnalysis(
              state.frameworkId,
              { "package-version": state.packageVersion }
            )
          );
        }}
      >
        <Icon name="eye" size={11} /> View Analysis
      </Button>
    </div>
  );
};

const ComparisonTabActions = ({ state, actions }) => {
  if (state.isCurrentPackageLive || state.isPackageLockedForReview) return null;
  let comparisonBtnText = "Run Comparison";
  if (state.isComparisonCurrentlyRunning) comparisonBtnText = "Running...";
  else if (state.isComparisonCompleted || state.isComparisonFailed)
    comparisonBtnText = "Re-run Comparison";

  return (
    <div className="flex items-center gap-2">
      <Button
        size="xs"
        onClick={actions.handleRunComparison}
        disabled={
          state.isSubscriptionExpired ||
          state.isAssignedFrameworkRevoked ||
          !state.isAssignedFrameworkFinalized ||
          state.isComparisonCurrentlyRunning
        }
        title="Run Comparison"
      >
        <Icon
          name={state.isComparisonCurrentlyRunning ? "loader" : "play"}
          size={11}
          className={`animate-${state.isComparisonCurrentlyRunning ? "spin" : ""}`}
        />{" "}
        {comparisonBtnText}
      </Button>
    </div>
  );
};

const GapTabActions = ({ state, actions }) => {
  if (state.isCurrentPackageLive || state.isPackageLockedForReview) return null;
  let gapBtnText = "Run Gap Analysis";
  if (state.isGapAnalysisCurrentlyRunning) gapBtnText = "Running...";
  else if (state.isGapAnalysisCompleted || state.isGapAnalysisFailed)
    gapBtnText = "Re-run Gap Analysis";

  return (
    <div className="flex items-center gap-2">
      <Button
        size="xs"
        onClick={actions.handleRunGapAnalysis}
        disabled={
          state.isSubscriptionExpired ||
          state.isAssignedFrameworkRevoked ||
          !state.isAssignedFrameworkFinalized ||
          state.isGapAnalysisCurrentlyRunning
        }
        title="Run Gap Analysis"
      >
        <Icon
          name={state.isGapAnalysisCurrentlyRunning ? "loader" : "play"}
          size={11}
          className={`animate-${state.isGapAnalysisCurrentlyRunning ? "spin" : ""}`}
        />{" "}
        {gapBtnText}
      </Button>
    </div>
  );
};

function buildAnalysisState({
  viewContext,
  frameworkId,
  currentPackage,
  isAssignedFrameworkRevoked,
  isAssignedFrameworkFinalized,
  isSubscriptionExpired = false,
  setRequestReviewModalOpen,
  setExpertReviewModal,
  setDeployModalOpen,
  ops,
}) {
  const isMergeProcessing =
    currentPackage?.mergeDocument?.status === STATUS_PROCESSING;
  const isComparisonProcessing =
    currentPackage?.comparison?.status === STATUS_PROCESSING;
  const isGapAnalysisProcessing =
    currentPackage?.gapAnalysis?.status === STATUS_PROCESSING;

  const isMergeCurrentlyRunning = ops.mergeRunning || isMergeProcessing;
  const isComparisonCurrentlyRunning =
    ops.comparisonRunning || isComparisonProcessing;
  const isGapAnalysisCurrentlyRunning =
    ops.gapAnalysisRunning || isGapAnalysisProcessing;
  const isAnalysisCurrentlyRunning =
    ops.analysisRunning || isComparisonProcessing || isGapAnalysisProcessing;

  const docs = currentPackage?.documents || [];
  const areAllDocumentsExtracted = docs.every(
    (doc) => doc.aiExtraction?.status === STATUS_EXTRACTED
  );

  const expertReviewStatus = currentPackage?.expertReview?.status;

  const isComparisonCompleted =
    currentPackage?.comparison?.status === STATUS_COMPLETED;
  const isGapAnalysisCompleted =
    currentPackage?.gapAnalysis?.status === STATUS_COMPLETED;
  const isMergeCompleted =
    currentPackage?.mergeDocument?.status === STATUS_MERGED;

  return {
    viewContext,
    frameworkId,
    packageVersion: currentPackage?.packageVersion,
    isAssignedFrameworkRevoked,
    isAssignedFrameworkFinalized,
    isSubscriptionExpired,
    setRequestReviewModalOpen,
    setExpertReviewModal,
    setDeployModalOpen,
    isCurrentPackageLive: currentPackage?.status === STATUS_LIVE,
    isMergeCompleted,
    isMergeFailed: currentPackage?.mergeDocument?.status === STATUS_FAILED,
    isComparisonCompleted,
    isGapAnalysisCompleted,
    isComparisonFailed: currentPackage?.comparison?.status === STATUS_FAILED,
    isGapAnalysisFailed: currentPackage?.gapAnalysis?.status === STATUS_FAILED,
    isAnalysisFailed:
      currentPackage?.comparison?.status === STATUS_FAILED ||
      currentPackage?.gapAnalysis?.status === STATUS_FAILED ||
      currentPackage?.mergeDocument?.status === STATUS_FAILED,
    isMergeCurrentlyRunning,
    isComparisonCurrentlyRunning,
    isGapAnalysisCurrentlyRunning,
    isAnalysisCurrentlyRunning,
    areAllDocumentsExtracted,
    expertReviewStatus,
    isReviewAlreadyRequested:
      Boolean(expertReviewStatus) && expertReviewStatus !== STATUS_PENDING,
    isGlobalExpertReviewApproved: expertReviewStatus === STATUS_APPROVED,
    isPackageLockedForReview: [
      STATUS_REQUESTED,
      STATUS_APPROVED,
      STATUS_REJECTED,
    ].includes(expertReviewStatus),
    isAnalysisCompleted:
      isComparisonCompleted && isGapAnalysisCompleted && isMergeCompleted,
  };
}

function renderAnalysisView({
  viewContext,
  state,
  actions,
  userRole,
  showInternalAuditorActions,
  isGlobalExpert,
  expertReviewStatus,
  setExpertReviewModal,
}) {
  switch (viewContext) {
    case "detail":
      return (
        <DetailViewActions
          state={state}
          actions={actions}
          userRole={userRole}
        />
      );
    case "comparison-header": {
      const showApproveReturn =
        isGlobalExpert && expertReviewStatus === STATUS_REQUESTED;
      if (!showApproveReturn) return null;
      return (
        <>
          <Button
            variant="default"
            size="sm"
            onClick={() =>
              setExpertReviewModal({ open: true, action: "approve" })
            }
          >
            <Icon name="check" size={13} className="mr-1" /> Approve
          </Button>
          <Button
            variant="destructive"
            size="sm"
            onClick={() =>
              setExpertReviewModal({ open: true, action: "return" })
            }
          >
            <Icon name="close" size={13} className="mr-1" /> Return
          </Button>
        </>
      );
    }
    case "controls-tab":
      if (!showInternalAuditorActions) return null;
      return (
        <div className="flex items-center gap-2">
          <MergeButton state={state} onMerge={actions.handleMergeControls} />
        </div>
      );
    case "comparison-tab":
      if (!showInternalAuditorActions) return null;
      return <ComparisonTabActions state={state} actions={actions} />;
    case "gap-tab":
      if (!showInternalAuditorActions) return null;
      return <GapTabActions state={state} actions={actions} />;
    default:
      return null;
  }
}

// --- Main Component ---
const AnalysisActions = ({
  frameworkId,
  currentPackage,
  isAssignedFrameworkRevoked,
  isAssignedFrameworkFinalized,
  isSubscriptionExpired = false,
  viewContext,
  onRefresh,
  setRequestReviewModalOpen,
  setExpertReviewModal,
  setDeployModalOpen,
}) => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const deploymentFrameworkRoutes = useDeploymentFrameworkRoutes();
  const showInternalAuditorActions = isOrgAuditor(user?.role);
  const isGlobalExpert = isOrgExpert(user?.role);

  const isAdministrator = isOrgAdmin(user?.role);

  const ops = useAnalysisOperations(
    frameworkId,
    currentPackage?.packageVersion,
    onRefresh
  );

  const state = useMemo(
    () =>
      buildAnalysisState({
        viewContext,
        frameworkId,
        currentPackage,
        isAssignedFrameworkRevoked,
        isAssignedFrameworkFinalized,
        isSubscriptionExpired,
        setRequestReviewModalOpen,
        setExpertReviewModal,
        setDeployModalOpen,
        ops,
      }),
    [
      viewContext,
      frameworkId,
      currentPackage,
      isAssignedFrameworkRevoked,
      isAssignedFrameworkFinalized,
      isSubscriptionExpired,
      setRequestReviewModalOpen,
      setExpertReviewModal,
      setDeployModalOpen,
      ops,
    ]
  );

  const actions = useMemo(
    () => ({ ...ops, navigate, deploymentFrameworkRoutes }),
    [ops, navigate, deploymentFrameworkRoutes]
  );

  if (!showInternalAuditorActions && !isGlobalExpert && !isAdministrator) {
    if (viewContext === "detail") {
      return (
        <div className="flex items-center gap-2">
          <Button
            size="xs"
            onClick={() =>
              void navigate(
                deploymentFrameworkRoutes.packageAnalysis(frameworkId, {
                  "package-version": currentPackage?.packageVersion,
                })
              )
            }
          >
            <Icon name="eye" size={11} /> View Analysis
          </Button>
        </div>
      );
    }
    return null;
  }

  return renderAnalysisView({
    viewContext,
    state,
    actions,
    userRole: user?.role,
    showInternalAuditorActions,
    isGlobalExpert,
    expertReviewStatus: state.expertReviewStatus,
    setExpertReviewModal,
  });
};

export default AnalysisActions;
