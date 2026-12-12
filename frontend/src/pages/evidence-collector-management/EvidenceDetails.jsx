/* eslint-disable react/prop-types */

import { lazy, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useAuth } from "@/context/authContext/useAuth";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { queryKeys } from "@/lib/queryKeys";
import { ROUTES } from "@/routes/constants/route.constant";
import {
  downloadDeploymentDocument,
  getDeploymentDocumentById,
} from "@/services/deploymentDocumentService";
import { useHeaderTitle } from "@/hooks/useHeaderTitle";
import PageTitle from "@/components/custom/PageTitle";
import { ErrorFallback } from "@/components/custom/ErrorBoundary";
import CardWrapper from "@/components/custom/CardWrapper";
import CustomBadge from "@/components/custom/CustomBadge";
import FileTypeCard from "@/components/custom/FileTypeCard";
import LazyBoundary from "@/components/custom/LazyBoundary";
import SearchInput from "@/components/custom/SearchInput";

const ControlsPanel = lazy(() => import("@/components/custom/ControlsPanel"));
import UserAvatar from "@/components/custom/UserAvatar";
import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";
import Icon from "@/components/custom/icon/Icon";
import { Button } from "@/components/ui/button";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import { isOrgAdmin } from "@/utils/commonUtils";

function EvidenceOverviewCard({
  evidence,
  doc,
  canOpenDeploymentFramework,
  onDownload,
  isDownloading,
  onBack,
}) {
  const extractionStatus = evidence.extraction?.status;
  const frameworkMeta = [
    evidence.frameworkVersion || evidence.frameworkCode,
    evidence.packageVersion ? `v${evidence.packageVersion}` : null,
  ]
    .filter(Boolean)
    .join(" • ");
  const uploader = evidence.uploadedBy?.name ? evidence.uploadedBy : null;

  return (
    <CardWrapper
      left={
        <div className="flex min-w-0 items-center gap-2">
          <h1
            className="truncate text-lg font-bold text-foreground sm:text-xl"
            title={doc.originalFileName || "Evidence Details"}
          >
            {doc.originalFileName || "Untitled Evidence"}
          </h1>
          {extractionStatus && (
            <CustomBadge status={extractionStatus} size="xs" />
          )}
        </div>
      }
      right={
        <div className="flex flex-wrap items-center justify-end gap-2">
          {doc.fileId && (
            <Button
              size="sm"
              variant="outline"
              onClick={onDownload}
              disabled={isDownloading}
              title="Download evidence file"
            >
              <Icon
                name={isDownloading ? "loader" : "download"}
                size="14px"
                className={isDownloading ? "animate-spin" : ""}
              />
              {isDownloading ? "Downloading..." : "Download"}
            </Button>
          )}
          <Button size="sm" onClick={onBack} title="Go back">
            <Icon name="chevron-left" size="14px" /> Back
          </Button>
        </div>
      }
    >
      <div className="grid grid-cols-1 divide-y divide-border md:grid-cols-[minmax(0,1.2fr)_minmax(0,1.1fr)_minmax(0,1.4fr)_minmax(0,1fr)] md:divide-x md:divide-y-0">
        <div className="min-w-0 px-4 py-4">
          <p className="mb-3 text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
            Evidence File
          </p>
          <FileTypeCard
            fileName={doc.originalFileName || "Untitled Evidence"}
            fileType={doc.fileType}
            fileSize={doc.fileSize}
            fileId={doc.fileId}
            onDownload={onDownload}
            serviceType="deployment-document"
            frameworkId={evidence.id}
            size="md"
          />
        </div>

        <div className="min-w-0 px-4 py-4">
          <p className="mb-3 text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
            Framework
          </p>
          <div className="min-w-0 space-y-1">
            {canOpenDeploymentFramework && evidence.deploymentFrameworkId ? (
              <Link
                to={ROUTES.deploymentFrameworks.details(
                  evidence.deploymentFrameworkId
                )}
                className="block wrap-break-word text-sm font-semibold text-foreground hover:text-primary hover:underline"
              >
                {evidence.frameworkName || "—"}
              </Link>
            ) : (
              <p className="wrap-break-word text-sm font-semibold text-foreground">
                {evidence.frameworkName || "—"}
              </p>
            )}
            <p className="wrap-break-word text-xs font-medium text-muted-foreground">
              {frameworkMeta || "—"}
            </p>
          </div>
        </div>

        <div className="min-w-0 px-4 py-4">
          <p className="mb-3 text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
            Source & Integrity
          </p>
          <div className="min-w-0 space-y-1.5">
            <div className="min-w-0">
              <p className="text-[11px] text-muted-foreground">Source Path</p>
              <p className="break-all text-xs font-medium text-foreground">
                {doc.fileSource || "—"}
              </p>
            </div>
          </div>
        </div>

        <div className="min-w-0 px-4 py-4">
          <p className="mb-3 text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
            Collected By
          </p>
          {uploader ? (
            <div className="flex items-center gap-3 min-w-0">
              <UserAvatar user={uploader} size="lg" className="shrink-0" />
              <div className="min-w-0">
                <p className="wrap-break-word text-sm font-semibold text-foreground">
                  {uploader.name}
                </p>
                {uploader.email && (
                  <p className="break-all text-xs text-muted-foreground">
                    {uploader.email}
                  </p>
                )}
                {evidence.createdAt && (
                  <p className="mt-1 text-[11px] font-medium text-muted-foreground">
                    {formatDateWithMonthNameAndTime(evidence.createdAt)}
                  </p>
                )}
              </div>
            </div>
          ) : (
            <div className="flex items-center gap-3 min-w-0">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary/10 text-primary">
                <Icon name="server" size="16px" />
              </div>
              <div className="min-w-0">
                <p className="wrap-break-word text-sm font-semibold text-foreground">
                  {evidence.uploadedBy?.id || "System"}
                </p>
                {evidence.createdAt && (
                  <p className="mt-0.5 text-[11px] font-medium text-muted-foreground">
                    {formatDateWithMonthNameAndTime(evidence.createdAt)}
                  </p>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </CardWrapper>
  );
}

function ExtractedControlsCard({
  sections,
  extraction,
  globalSearch,
  setGlobalSearch,
}) {
  const hasSections = sections.length > 0;
  const totalControls = sections.reduce(
    (acc, sec) => acc + (sec.controls?.length || 0),
    0
  );

  return (
    <CardWrapper
      left="Extracted Document Controls"
      right={
        hasSections && (
          <SearchInput
            value={globalSearch}
            onChange={setGlobalSearch}
            onClear={() => setGlobalSearch("")}
            placeholder="Search Sections, Controls & DPs..."
            className="w-64 h-8 text-xs"
          />
        )
      }
    >
      {hasSections ? (
        <LazyBoundary>
          <ControlsPanel
            sections={sections}
            totalSections={sections.length}
            totalControls={totalControls}
            canModify={false}
            isDeploymentFramework={true}
            showWeightage={false}
            globalSearch={globalSearch}
          />
        </LazyBoundary>
      ) : (
        <div className="p-8 text-center text-sm text-muted-foreground">
          {extraction?.message ||
            "No extracted controls found for this evidence document."}
        </div>
      )}
    </CardWrapper>
  );
}

function EvidenceDetails() {
  const { user } = useAuth();
  const canOpenDeploymentFramework = isOrgAdmin(user?.role);
  const { id } = useParams();
  const navigate = useNavigate();

  const [isDownloading, setIsDownloading] = useState(false);
  const [globalSearch, setGlobalSearch] = useState("");

  useHeaderTitle(id, "Evidence Details");

  const {
    data: evidence = null,
    isPending,
    isFetching,
    error: queryError,
  } = useQuery({
    queryKey: queryKeys.deploymentDocuments.detail(id),
    enabled: Boolean(id),
    queryFn: async () => {
      try {
        const res = await getDeploymentDocumentById(id);
        return res?.data || null;
      } catch (err) {
        toast.error(err?.message || "Failed to load evidence details");
        throw err;
      }
    },
  });

  const loading = Boolean(id) && (isPending || isFetching);
  const error = queryError
    ? queryError.message || "Failed to load evidence details"
    : null;

  const handleDownload = async () => {
    if (!evidence?.id) {
      toast.error("File information not available");
      return;
    }
    try {
      setIsDownloading(true);
      await downloadDeploymentDocument(
        evidence.id,
        evidence.document?.originalFileName
      );
    } catch (err) {
      toast.error(err.message || "Failed to download file");
    } finally {
      setIsDownloading(false);
    }
  };

  if (loading) {
    return <LoadingSpinner className="min-h-[calc(100vh-140px)]" />;
  }

  if (error || !evidence) {
    const message = error || "Evidence not found.";
    return (
      <div className="my-4 space-y-4">
        <PageTitle title="Evidence Details" />
        <ErrorFallback
          error={message}
          onBack={() => void navigate(ROUTES.evidenceCollector.evidences)}
          backLabel="Back to Evidences"
          title="Error Loading Evidence"
          description={message}
          badgeLabel="Error"
          variant="page"
        />
      </div>
    );
  }

  const doc = evidence.document || {};
  const sections = evidence.sections || [];

  return (
    <div className="my-2">
      <PageTitle title={doc.originalFileName || "Evidence Details"} />
      <div className="space-y-3">
        <EvidenceOverviewCard
          evidence={evidence}
          doc={doc}
          canOpenDeploymentFramework={canOpenDeploymentFramework}
          onDownload={handleDownload}
          isDownloading={isDownloading}
          onBack={() => void navigate(ROUTES.evidenceCollector.evidences)}
        />
        <ExtractedControlsCard
          sections={sections}
          extraction={evidence.extraction}
          globalSearch={globalSearch}
          setGlobalSearch={setGlobalSearch}
        />
      </div>
    </div>
  );
}

export default EvidenceDetails;
