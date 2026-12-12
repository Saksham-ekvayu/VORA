import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import {
  LABELS,
  ROLE_GLOBAL_EXPERT,
  ROLE_ORG_ADMIN,
  ROLE_ORG_AUDITOR,
  ROLE_ORG_EXPERT,
  STATUS_APPROVED,
  STATUS_COMPLETED,
  STATUS_CONNECTED,
  STATUS_DONE,
  STATUS_EXTRACTED,
  STATUS_FAILED,
  STATUS_LIVE,
  STATUS_LOCKED,
  STATUS_MERGED,
  STATUS_PENDING,
  STATUS_PROCESSING,
  STATUS_REJECTED,
  STATUS_REQUESTED,
  STATUS_RUNNING,
  STATUS_STARTED,
} from "@/utils/commonUtils";

export const getPackageViewModel = (framework) => {
  const packages = framework?.packages || [];
  const currentPackage =
    packages.find(
      (pkg) => pkg.packageVersion === framework?.currentPackageVersion
    ) || packages[0];

  // preReleasePackage represents the current active/working package shown in
  // the Deployment Package section. It is always the currentPackage regardless
  // of type — the badge on the card reflects the actual type (pre-release /
  // in-review / deployed).
  const preReleasePackage = currentPackage ?? null;

  return {
    currentPackage,
    preReleasePackage,
    livePackage: packages.find(
      (pkg) => pkg.status?.toLowerCase() === STATUS_LIVE
    ),
    // currentReviewPackage is used for the Expert Sign-off Gate steps.
    // After approval the current package is live — we still want to show its
    // gate steps, so fall back to currentPackage when no non-live match exists.
    currentReviewPackage:
      packages.find(
        (pkg) =>
          pkg.packageVersion === framework?.currentPackageVersion &&
          pkg.status !== STATUS_LIVE
      ) ?? currentPackage,
  };
};

export const getUploadMeta = (createdAt) =>
  createdAt ? `${formatDateWithMonthNameAndTime(createdAt)}` : "";

export const getComparisonStep = (comparison, isPreviousCompleted = true) => {
  const status = comparison?.status?.toLowerCase();
  const isCompleted = comparison === true || status === STATUS_COMPLETED;
  const isRunning =
    status === STATUS_CONNECTED ||
    status === STATUS_STARTED ||
    status === STATUS_PROCESSING ||
    status === STATUS_RUNNING;
  const isFailed = status === STATUS_FAILED;

  if (isCompleted) {
    return {
      status: STATUS_DONE,
      title: "AI Comparison Completed",
      desc: "Document comparison completed successfully.",
      meta: "Automated",
    };
  }
  if (isRunning) {
    return {
      status: STATUS_RUNNING,
      title: "AI Comparison Running",
      desc: "AI comparison is currently in progress.",
      meta: "Processing in background...",
      isLoading: true,
    };
  }
  if (isFailed) {
    return {
      status: STATUS_FAILED,
      title: "AI Comparison Failed",
      desc: comparison?.message || "AI comparison failed to complete.",
      meta: LABELS[STATUS_FAILED],
    };
  }
  if (!isPreviousCompleted) {
    return {
      status: STATUS_LOCKED,
      title: "AI Comparison",
      desc: "Comparison will be available after controls merge.",
      meta: "",
    };
  }
  return {
    status: STATUS_PENDING,
    title: "AI Comparison Pending",
    desc: "AI comparison is ready to run.",
    meta: "Waiting for analysis",
  };
};

export const getGapAnalysisStep = (gapAnalysis, isPreviousCompleted = true) => {
  const status = gapAnalysis?.status?.toLowerCase();
  const isCompleted = gapAnalysis === true || status === STATUS_COMPLETED;
  const isRunning =
    status === STATUS_CONNECTED ||
    status === STATUS_STARTED ||
    status === STATUS_PROCESSING ||
    status === STATUS_RUNNING;
  const isFailed = status === STATUS_FAILED;

  if (isCompleted) {
    return {
      status: STATUS_DONE,
      title: "AI Gap Analysis Completed",
      desc: "Gap analysis report generated successfully.",
      meta: "Automated",
    };
  }
  if (isRunning) {
    return {
      status: STATUS_RUNNING,
      title: "AI Gap Analysis Running",
      desc: "AI gap analysis is currently in progress.",
      meta: "Processing in background...",
      isLoading: true,
    };
  }
  if (isFailed) {
    return {
      status: STATUS_FAILED,
      title: "AI Gap Analysis Failed",
      desc: gapAnalysis?.message || "AI gap analysis failed to complete.",
      meta: LABELS[STATUS_FAILED],
    };
  }
  if (!isPreviousCompleted) {
    return {
      status: STATUS_LOCKED,
      title: "AI Gap Analysis",
      desc: "Gap analysis will be available after comparison.",
      meta: "",
    };
  }
  return {
    status: STATUS_PENDING,
    title: "AI Gap Analysis Pending",
    desc: "AI gap analysis is ready to run.",
    meta: "Waiting for analysis",
  };
};

const formatExpertDetails = (assignedExpert) => {
  if (!assignedExpert) return "Expert not assigned";
  const expertName = assignedExpert.name || assignedExpert;
  const expertEmail =
    assignedExpert.email && assignedExpert.email !== "N/A"
      ? ` (${assignedExpert.email})`
      : "";
  return `Assigned to: ${expertName}${expertEmail}`;
};

const getRequestedReviewStep = (userRole, meta) => {
  const isExpert =
    userRole === ROLE_ORG_EXPERT || userRole === ROLE_GLOBAL_EXPERT;
  return {
    status: STATUS_PENDING,
    title: isExpert ? "Review Required" : "Awaiting Expert Review",
    desc: isExpert
      ? "Package submitted for your review. Please review gap findings and approve or return."
      : "Package submitted for review. Waiting for assigned Org Expert decision.",
    meta,
  };
};

const getUnsubmittedReviewStep = (isAnalysisCompleted, userRole, meta) => {
  if (isAnalysisCompleted) {
    const isAuditor = userRole === ROLE_ORG_AUDITOR;
    return {
      status: STATUS_PENDING,
      title: isAuditor ? "Submit for Review" : "Pending Auditor Submission",
      desc: isAuditor
        ? "Analysis completed. Auditor must review gap findings and submit to assigned Org Expert."
        : "Analysis completed. Waiting for assigned Auditor to submit package for expert review.",
      meta,
    };
  }

  return {
    status: STATUS_LOCKED,
    title: "Expert Review",
    desc: "Available after AI controls merge, comparison, and gap analysis are completed.",
    meta,
  };
};

const resolveExpertReviewState = ({
  status,
  meta,
  comment,
  isAnalysisCompleted,
  userRole,
}) => {
  if (status === STATUS_APPROVED) {
    return {
      status: STATUS_DONE,
      title: "Expert Review Approved",
      desc: "Assigned Org Expert has approved this deployment package.",
      meta,
      comment,
    };
  }
  if (status === STATUS_REJECTED) {
    return {
      status: STATUS_FAILED,
      title: "Expert Review Returned",
      desc: "Assigned Org Expert has returned the package with feedback.",
      meta,
      comment,
    };
  }
  if (status === STATUS_REQUESTED) {
    return getRequestedReviewStep(userRole, meta);
  }

  return getUnsubmittedReviewStep(isAnalysisCompleted, userRole, meta);
};

export const getExpertReviewStep = (
  expertReview,
  isAnalysisCompleted = false,
  fallbackExpert = null,
  userRole = null
) => {
  const status = expertReview?.status?.toLowerCase();
  const assignedExpert = expertReview?.assignedExpert || fallbackExpert;
  const meta = formatExpertDetails(assignedExpert);

  return resolveExpertReviewState({
    status,
    meta,
    comment: expertReview?.comments,
    isAnalysisCompleted,
    userRole,
  });
};

export const getDeployStep = (
  isLive,
  isApproved,
  version,
  userRole = null,
  expertComment = null
) => {
  if (isLive) {
    const isAdmin = userRole === ROLE_ORG_ADMIN;
    return {
      status: STATUS_DONE,
      title: `Deploy as v${version}`,
      desc: isAdmin
        ? "Package deployed successfully. To continue compliance monitoring, please configure the evidence paths, source, and agent in Evidence Collector."
        : "Package deployed successfully.",
      meta: "",
      comment: expertComment,
    };
  }
  if (isApproved) {
    const isAdmin = userRole === ROLE_ORG_ADMIN;
    return {
      status: STATUS_PENDING,
      title: `Deploy as v${version}`,
      desc: isAdmin
        ? "Package has been approved. Organization Administrator can now deploy this package."
        : "Package has been approved. Awaiting Organization Administrator to deploy.",
      meta: isAdmin
        ? "Ready for Deployment"
        : "Waiting for Org Admin deployment",
      comment: expertComment,
    };
  }
  return {
    status: STATUS_LOCKED,
    title: `Deploy as v${version}`,
    desc: "Deployment will be available after expert approval.",
    meta: "",
  };
};

const getDocumentPlural = (count) => (count === 1 ? "" : "s");

const buildExtractionDetails = (pendingCount, failedCount) => {
  const details = [];
  if (pendingCount > 0) {
    details.push(`${pendingCount} pending AI processing`);
  }
  if (failedCount > 0) {
    details.push(`${failedCount} failed extraction`);
  }
  return details;
};

const getExtractionDescription = (
  totalDocs,
  extractedCount,
  failedCount,
  pendingCount
) => {
  if (totalDocs === 0) {
    return "No documents uploaded in this package.";
  }
  if (extractedCount === totalDocs) {
    const plural = getDocumentPlural(totalDocs);
    return `All ${totalDocs} document${plural} successfully processed and extracted.`;
  }
  const details = buildExtractionDetails(pendingCount, failedCount);
  const plural = getDocumentPlural(totalDocs);
  let desc = `${extractedCount}/${totalDocs} document${plural} extracted`;
  if (details.length > 0) {
    desc += ` (${details.join(", ")})`;
  }
  return desc + ".";
};

const getExtractionStatus = (totalDocs, extractedCount, failedCount) => {
  if (totalDocs === 0) {
    return STATUS_PENDING;
  }
  if (extractedCount === totalDocs) {
    return STATUS_DONE;
  }
  return failedCount > 0 ? STATUS_FAILED : STATUS_PENDING;
};

export const getMergeDocumentStep = (
  mergeDocument,
  isPreviousCompleted = true
) => {
  const status = mergeDocument?.status?.toLowerCase();
  const isCompleted = status === STATUS_MERGED;
  const isRunning =
    status === STATUS_CONNECTED ||
    status === STATUS_STARTED ||
    status === STATUS_PROCESSING ||
    status === STATUS_RUNNING;
  const isFailed = status === STATUS_FAILED;

  if (isCompleted) {
    return {
      status: STATUS_DONE,
      title: "AI Controls Merge Completed",
      desc: "Controls merge completed successfully.",
      meta: mergeDocument.timestamp
        ? formatDateWithMonthNameAndTime(mergeDocument.timestamp)
        : "Automated",
    };
  }
  if (isRunning) {
    return {
      status: STATUS_RUNNING,
      title: "AI Controls Merge Running",
      desc: "AI controls merge is currently in progress.",
      meta: "Processing in background...",
      isLoading: true,
    };
  }
  if (isFailed) {
    return {
      status: STATUS_FAILED,
      title: "AI Controls Merge Failed",
      desc: mergeDocument?.message || "AI controls merge failed to complete.",
      meta: LABELS[STATUS_FAILED],
    };
  }
  if (!isPreviousCompleted) {
    return {
      status: STATUS_LOCKED,
      title: "AI Controls Merge",
      desc: "Controls merge will be available after document extraction.",
      meta: "",
    };
  }
  return {
    status: STATUS_PENDING,
    title: "AI Controls Merge Pending",
    desc: "AI controls merge is ready to run.",
    meta: "Waiting for merge action",
  };
};

export const buildGateSteps = (
  currentReviewPackage,
  fallbackExpert = null,
  userRole = null,
  isSubscriptionExpired = false
) => {
  if (!currentReviewPackage) return [];

  const isLive = currentReviewPackage.status?.toLowerCase() === STATUS_LIVE;
  const documents = currentReviewPackage.documents || [];
  const totalDocs = documents.length;
  const extractedCount = documents.filter(
    (doc) => doc.aiExtraction?.status === STATUS_EXTRACTED
  ).length;
  const failedCount = documents.filter(
    (doc) => doc.aiExtraction?.status === STATUS_FAILED
  ).length;
  const pendingCount = totalDocs - extractedCount - failedCount;

  const firstStepStatus = getExtractionStatus(
    totalDocs,
    extractedCount,
    failedCount
  );
  const firstStepDesc = getExtractionDescription(
    totalDocs,
    extractedCount,
    failedCount,
    pendingCount
  );

  const isMergeCompleted =
    currentReviewPackage.mergeDocument?.status?.toLowerCase() === STATUS_MERGED;
  const isComparisonCompleted =
    currentReviewPackage.comparison?.status?.toLowerCase() === STATUS_COMPLETED;
  const isGapAnalysisCompleted =
    currentReviewPackage.gapAnalysis?.status?.toLowerCase() ===
    STATUS_COMPLETED;
  const isAnalysisCompleted =
    isMergeCompleted && isComparisonCompleted && isGapAnalysisCompleted;

  const isExtractionDone = firstStepStatus === STATUS_DONE;

  const steps = [
    {
      status: firstStepStatus,
      title: "AI Document Extraction",
      desc: firstStepDesc,
      meta: getUploadMeta(currentReviewPackage.createdAt),
      isLoading: firstStepStatus === STATUS_PENDING && pendingCount > 0,
    },
    getMergeDocumentStep(currentReviewPackage.mergeDocument, isExtractionDone),
    getComparisonStep(currentReviewPackage.comparison, isMergeCompleted),
    getGapAnalysisStep(currentReviewPackage.gapAnalysis, isComparisonCompleted),
    getExpertReviewStep(
      currentReviewPackage.expertReview,
      isAnalysisCompleted,
      fallbackExpert,
      userRole
    ),
    getDeployStep(
      isLive,
      currentReviewPackage.expertReview?.status === STATUS_APPROVED,
      currentReviewPackage.packageVersion,
      userRole,
      currentReviewPackage.expertReview?.comments
    ),
  ];

  if (isSubscriptionExpired && !isLive) {
    return steps.map((step) =>
      step.status === STATUS_PENDING
        ? {
            ...step,
            status: STATUS_LOCKED,
            desc: "Suspended: Framework subscription has expired.",
            isLoading: false,
          }
        : step
    );
  }

  return steps;
};

export const transformAssignedFrameworks = (
  assignedFrameworks,
  framework,
  loadingAssignedFramework
) => {
  if (loadingAssignedFramework || !framework?.assignedFramework) {
    return null;
  }

  const f = assignedFrameworks.find(
    (item) => item.id === framework.assignedFramework.id
  );

  const source = f || framework.assignedFramework;
  if (!source) {
    return null;
  }

  return {
    assignedFrameworkId: source.id,
    id: source.id,
    frameworkName: source.frameworkName,
    frameworkVersion: source.frameworkVersion,
    finalization: source.finalization,
    assignment: source.assignment,
    revocation: source.revocation,
    status: source.status,
    subscriptionStartsAt: source.subscriptionStartsAt,
    subscriptionEndsAt: source.subscriptionEndsAt,
    subscriptionStatus: source.subscriptionStatus,
    effectiveSubscriptionStatus: source.effectiveSubscriptionStatus,
    isSubscriptionExpired: source.isSubscriptionExpired,
    assignmentHistory:
      source.assignmentHistory?.length > 0 ? source.assignmentHistory : [],
    isOwned: Boolean(f),
  };
};

export const getStatusBadgeProps = (status, type) => {
  const normalized = status?.toLowerCase() || "not started";
  let displayType = "Gap Analysis";
  if (type === "comparison") {
    displayType = "Comparison";
  } else if (type === "merge") {
    displayType = "Controls Merge";
  }

  switch (normalized) {
    case STATUS_COMPLETED:
    case STATUS_MERGED:
      return {
        className:
          "px-3 py-1 rounded text-xs font-semibold bg-emerald-50 text-teal-600 border border-emerald-200",
        label: `${displayType} Completed`,
      };
    case STATUS_CONNECTED:
    case STATUS_STARTED:
    case STATUS_RUNNING:
    case STATUS_PROCESSING:
      return {
        className:
          "px-3 py-1 rounded text-xs font-semibold bg-amber-50 text-amber-600 border border-amber-200 animate-pulse",
        label: `${displayType} Running...`,
      };
    case STATUS_FAILED:
      return {
        className:
          "px-3 py-1 rounded text-xs font-semibold bg-rose-50 text-rose-600 border border-rose-200",
        label: `${displayType} Failed`,
      };
    default:
      return {
        className:
          "px-3 py-1 rounded text-xs font-semibold bg-slate-50 text-slate-500 border border-slate-200",
        label: `${displayType} Not Started`,
      };
  }
};
