/* eslint-disable react/prop-types */

import { useState, useEffect } from "react";
import FileTypeCard from "@/components/custom/FileTypeCard";
import Icon from "@/components/custom/icon/Icon";
import { Button } from "@/components/ui/button";
import {
  downloadDeploymentFrameworkFile,
  extractDeploymentFramework,
} from "@/services/deploymentFrameworkService";
import { toast } from "sonner";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import {
  aiExtractionConfig,
  STATUS_EXTRACTED,
  STATUS_PENDING,
  STATUS_PROCESSING,
} from "@/utils/commonUtils";
import DataTable from "@/components/data-table/DataTable";
import DocumentControlsModal from "./DocumentControlsModal";

export default function DeploymentFrameworkPackageTable({
  preReleasePackage,
  frameworkId,
  documentWidth = "max-w-62",
  showAllColumns = false,
  showActions = true,
  showViewAction = true,
  isReadOnly = false,
  onExtractionTriggered,
  onSuccess,
  tableMaxHeight = "36.25rem",
}) {
  const [uploadingFileId, setUploadingFileId] = useState(null);
  const [viewingDocument, setViewingDocument] = useState(null);
  const hasActionsColumn = showActions || showViewAction;

  useEffect(() => {
    if (viewingDocument && preReleasePackage?.documents) {
      const updatedDoc = preReleasePackage.documents.find(
        (d) => d.fileId === viewingDocument.fileId
      );
      if (updatedDoc) {
        setViewingDocument(updatedDoc);
      }
    }
  }, [preReleasePackage, viewingDocument?.fileId, viewingDocument]);

  const handleDownload = async (fileId, fileName) => {
    try {
      await downloadDeploymentFrameworkFile(frameworkId, fileId, fileName);
    } catch (error) {
      toast.error(error.message || "Failed to download file");
    }
  };

  const handleAiExtraction = async (fileId) => {
    if (!preReleasePackage?.packageVersion) {
      toast.error("Package version is missing");
      return;
    }
    try {
      setUploadingFileId(fileId);
      if (onExtractionTriggered) {
        onExtractionTriggered(fileId);
      }
      const response = await extractDeploymentFramework(
        frameworkId,
        preReleasePackage.packageVersion,
        fileId
      );
      if (response.success) {
        toast.success(response.message);
        if (onSuccess) {
          await onSuccess();
        }
      } else {
        toast.error(response.message);
      }
    } catch (error) {
      toast.error(error.message);
    } finally {
      setUploadingFileId(null);
    }
  };

  const documents = preReleasePackage?.documents || [];
  const columns = [
    {
      key: "originalFileName",
      label: "Document",
      sortable: false,
      render: (_, doc) => (
        <div className={documentWidth}>
          <FileTypeCard
            fileName={doc.originalFileName}
            fileType={doc.fileType}
            fileSize={doc.fileSize}
            fileVersion={doc.fileVersion}
            fileId={doc.fileId}
            onDownload={() => handleDownload(doc.fileId, doc.originalFileName)}
            serviceType="deployment-framework"
            frameworkId={frameworkId}
            size="sm"
          />
        </div>
      ),
    },
    ...(showAllColumns
      ? [
          {
            key: "replicated",
            label: "Replicated",
            align: "center",
            sortable: false,
            render: (replicated) => (
              <div className="flex items-center justify-center gap-1.5">
                <span
                  className={`w-1.5 h-1.5 rounded shrink-0 ${
                    replicated ? "bg-blue-500" : "bg-green-500"
                  }`}
                />
                <span
                  className={`text-[11px] font-medium ${
                    replicated
                      ? "text-blue-600 dark:text-blue-400"
                      : "text-green-600 dark:text-green-400"
                  }`}
                >
                  {replicated ? "Yes" : "No"}
                </span>
              </div>
            ),
          },
          {
            key: "uploadedAt",
            label: "Uploaded At",
            align: "center",
            sortable: false,
            render: (uploadedAt) =>
              uploadedAt ? formatDateWithMonthNameAndTime(uploadedAt) : "N/A",
          },
        ]
      : []),
    {
      key: "aiExtraction",
      label: "AI Extraction",
      align: "center",
      sortable: false,
      render: (_, doc) => {
        const status =
          aiExtractionConfig[doc.aiExtraction?.status || STATUS_PENDING];
        const isUploading = uploadingFileId === doc.fileId;
        return (
          <span
            className={`flex items-center justify-center gap-1 text-[11px] font-medium ${
              isUploading
                ? "text-blue-600 dark:text-blue-400"
                : status.textClass
            }`}
          >
            <Icon
              name={isUploading ? "loader" : status.icon}
              size={12}
              className={
                isUploading || doc.aiExtraction?.status === STATUS_PROCESSING
                  ? "animate-spin"
                  : ""
              }
            />
            {isUploading ? "Extracting..." : status.label}
          </span>
        );
      },
    },
    ...(hasActionsColumn
      ? [
          {
            key: "actions",
            label: "Actions",
            align: "right",
            sortable: false,
            render: (_, doc) => {
              const status =
                aiExtractionConfig[doc.aiExtraction?.status || STATUS_PENDING];
              return (
                <div className="flex items-center justify-end gap-1.5">
                  {showViewAction && (
                    <Button
                      size="xs"
                      variant="outline"
                      disabled={doc.aiExtraction?.status !== STATUS_EXTRACTED}
                      className="text-primary border-primary/30 hover:bg-primary/10 hover:text-primary/90"
                      onClick={() => setViewingDocument(doc)}
                    >
                      <Icon name="eye" size={11} className="mr-1" />
                      View
                    </Button>
                  )}
                  {showActions && (
                    <Button
                      size="xs"
                      disabled={
                        status.buttonDisabled || uploadingFileId === doc.fileId
                      }
                      onClick={() => handleAiExtraction(doc.fileId)}
                    >
                      <Icon name={status.buttonIcon} size={11} />
                      {status.buttonText}
                    </Button>
                  )}
                </div>
              );
            },
          },
        ]
      : []),
  ];

  return (
    <div className="min-w-0">
      <DataTable
        columns={columns}
        data={documents}
        rowKey={(doc, index) =>
          doc.fileId || doc.id || `${doc.originalFileName}-${index}`
        }
        hideToolbar
        hideSearch
        emptyMessage="No documents in this package"
        entityName="Documents"
        className="rounded"
        tableMaxHeight={tableMaxHeight}
      />
      {viewingDocument && (
        <DocumentControlsModal
          isOpen={!!viewingDocument}
          onClose={() => setViewingDocument(null)}
          document={viewingDocument}
          frameworkId={frameworkId}
          packageVersion={preReleasePackage?.packageVersion}
          onSuccess={onSuccess}
          packageStatus={preReleasePackage?.status}
          isReadOnly={isReadOnly}
        />
      )}
    </div>
  );
}
