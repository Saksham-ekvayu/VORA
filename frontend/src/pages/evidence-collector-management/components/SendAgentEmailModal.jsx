/* eslint-disable react/prop-types */
import { useState, useRef, useImperativeHandle, forwardRef } from "react";
import { toast } from "sonner";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import Icon from "@/components/custom/icon/Icon";
import { cn } from "@/lib/utils";
import {
  sendAgentEmail,
  sendAgentEmailBulkCsv,
} from "@/services/evidenceCollectorService";
import { ModalHeader } from "@/components/custom/modal";
import {
  validateFile,
  validateRequiredValue,
  validateAgentEmailForm,
} from "@/utils/formValidation";

const RECIPIENT_FILE_VALIDATION = {
  allowedExtensions: [".csv", ".xlsx", ".xls"],
  label: "Recipients file",
};

// ── Single Email Form ─────────────────────────────────────────────────────────

const SingleEmailForm = forwardRef(
  ({ onSuccess, onBtnState, mergeId }, ref) => {
    const [form, setForm] = useState({ reciever_email: "", reciever_name: "" });

    const update = (key, val) => {
      const next = { ...form, [key]: val };
      setForm(next);
      const canSubmit = !validateAgentEmailForm(next);
      onBtnState({ loading: false, disabled: !canSubmit });
    };

    const handleSubmit = async () => {
      const validationError = validateAgentEmailForm(form);
      if (validationError) {
        toast.error(validationError);
        return;
      }

      onBtnState({ loading: true, disabled: true });

      try {
        const res = await sendAgentEmail({
          reciever_email: form.reciever_email.trim(),
          reciever_name: form.reciever_name.trim(),
          merge_id: mergeId,
        });

        toast.success(res?.message || "Email sent successfully");
        const empty = { reciever_email: "", reciever_name: "" };
        setForm(empty);
        onBtnState({ loading: false, disabled: true });
        onSuccess?.();
      } catch (err) {
        toast.error(err.message || "Failed to send email");
        onBtnState({ loading: false, disabled: false });
      }
    };

    useImperativeHandle(ref, () => ({ submit: handleSubmit }));

    return (
      <div className="grid grid-cols-2 gap-4">
        <div className="space-y-1.5">
          <Label htmlFor="modal_reciever_name">
            Recipient Name <span className="text-red-500">*</span>
          </Label>
          <Input
            id="modal_reciever_name"
            leftIcon="user"
            placeholder="e.g. Saksham Kamboj"
            value={form.reciever_name}
            onChange={(e) => update("reciever_name", e.target.value)}
            className="h-9 text-sm"
            autoComplete="off"
          />
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="modal_reciever_email">
            Recipient Email <span className="text-red-500">*</span>
          </Label>
          <Input
            id="modal_reciever_email"
            type="email"
            leftIcon="mail"
            placeholder="e.g. agent@ekvayu.com"
            value={form.reciever_email}
            onChange={(e) => update("reciever_email", e.target.value)}
            className="h-9 text-sm"
            autoComplete="off"
          />
        </div>
      </div>
    );
  }
);

// ── Bulk File Form (CSV / Excel) ──────────────────────────────────────────────

const BulkCsvForm = forwardRef(({ onSuccess, onBtnState, mergeId }, ref) => {
  const [csvFile, setCsvFile] = useState(null);
  const fileRef = useRef(null);
  const handleFileChange = (file) => {
    const validationError = file
      ? validateFile(file, RECIPIENT_FILE_VALIDATION)
      : validateRequiredValue(file, "Recipients file");
    if (validationError) {
      toast.error(validationError);
      setCsvFile(null);
      onBtnState({ loading: false, disabled: true });
      if (fileRef.current) fileRef.current.value = "";
      return;
    }

    setCsvFile(file);
    onBtnState({ loading: false, disabled: false });
  };

  const handleDownloadSample = () => {
    const link = document.createElement("a");
    link.href = "/sample_agents.xlsx";
    link.download = "sample_agents.xlsx";
    link.style.visibility = "hidden";
    document.body.appendChild(link);
    link.click();
    link.remove();
  };

  const handleSubmit = async () => {
    const validationError = validateFile(csvFile, RECIPIENT_FILE_VALIDATION);
    if (validationError) {
      toast.error(validationError);
      return;
    }

    onBtnState({ loading: true, disabled: true });

    try {
      const formData = new FormData();
      formData.append("file", csvFile);
      if (mergeId) formData.append("merge_id", mergeId);
      const res = await sendAgentEmailBulkCsv(formData);
      toast.success(res?.message || "Bulk emails sent successfully");
      setCsvFile(null);
      if (fileRef.current) fileRef.current.value = "";
      onBtnState({ loading: false, disabled: true });
      onSuccess?.();
    } catch (err) {
      toast.error(err.message || "Failed to send bulk emails");
      onBtnState({ loading: false, disabled: false });
    }
  };

  useImperativeHandle(ref, () => ({ submit: handleSubmit }));

  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between">
        <Label htmlFor="modal_recipients_file">
          Upload Recipients File <span className="text-red-500">*</span>
        </Label>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={handleDownloadSample}
          className="h-7 text-xs gap-1.5 text-primary hover:text-primary"
        >
          <Icon name="download" size="12px" />
          Check Template
        </Button>
      </div>
      <button
        type="button"
        className={cn(
          "w-full border-2 border-dashed rounded p-6 text-center cursor-pointer transition-colors",
          csvFile
            ? "border-primary/60 bg-primary/5"
            : "border-border hover:border-primary/40 hover:bg-accent/40"
        )}
        onClick={() => fileRef.current?.click()}
      >
        <Icon
          name={csvFile ? "file-check" : "upload"}
          size="28px"
          className={cn(
            "mx-auto mb-2",
            csvFile ? "text-primary" : "text-muted-foreground"
          )}
        />
        {csvFile ? (
          <div>
            <p className="text-sm font-medium text-primary">{csvFile.name}</p>
            <p className="text-xs text-muted-foreground mt-0.5">
              {(csvFile.size / 1024).toFixed(1)} KB — Click to change
            </p>
          </div>
        ) : (
          <div>
            <p className="text-sm text-foreground font-medium">
              Click to upload CSV or Excel
            </p>
          </div>
        )}
        <input
          ref={fileRef}
          id="modal_recipients_file"
          type="file"
          accept=".csv,.xlsx,.xls"
          className="hidden"
          onChange={(e) => handleFileChange(e.target.files?.[0] || null)}
        />
      </button>
    </div>
  );
});

// ── Submit Button ─────────────────────────────────────────────────────────────

function SubmitButton({ activeTab, btnState, onSubmit }) {
  const { loading, disabled } = btnState;

  const labelMap = {
    single: {
      idle: "Send Installation Link",
      busy: "Sending...",
      icon: "send",
    },
    "bulk-csv": {
      idle: "Send Bulk Links",
      busy: "Uploading...",
      icon: "upload",
    },
  };

  const { idle, busy, icon } = labelMap[activeTab] ?? labelMap.single;

  return (
    <Button
      type="button"
      disabled={loading || disabled}
      className="gap-2 min-w-32 h-9 text-xs"
      onClick={onSubmit}
    >
      {loading ? (
        <>
          <Icon name="loader" size="14px" className="animate-spin" />
          {busy}
        </>
      ) : (
        <>
          <Icon name={icon} size="14px" />
          {idle}
        </>
      )}
    </Button>
  );
}

// ── Default btn state per tab ─────────────────────────────────────────────────

const DEFAULT_BTN_STATE = { loading: false, disabled: true };

// ── Main Modal ────────────────────────────────────────────────────────────────

export default function SendAgentEmailModal({
  isOpen,
  onClose,
  onSuccess,
  mergeId,
}) {
  const [activeTab, setActiveTab] = useState("single");
  const [btnStates, setBtnStates] = useState({
    single: DEFAULT_BTN_STATE,
    "bulk-csv": DEFAULT_BTN_STATE,
  });

  const singleRef = useRef(null);
  const csvRef = useRef(null);

  const formRefs = {
    single: singleRef,
    "bulk-csv": csvRef,
  };

  const handleBtnState = (tab) => (state) =>
    setBtnStates((prev) => ({ ...prev, [tab]: { ...prev[tab], ...state } }));

  const handleTabChange = (tab) => {
    setActiveTab(tab);
  };

  const handleSubmit = () => {
    const currentRef = formRefs[activeTab];
    if (currentRef?.current) {
      currentRef.current.submit();
    }
  };

  const handleSuccess = () => {
    onSuccess?.();
    onClose();
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="p-0 overflow-hidden sm:max-w-xl">
        <ModalHeader
          icon="mail"
          title="Deploy Evidence Collector Agent"
          description="Send installer links to target recipients via direct email or bulk."
        />
        <Tabs value={activeTab} onValueChange={handleTabChange} className="p-2">
          {/* Header row: tabs left, action button right */}
          <div className="flex items-center justify-between gap-2 mb-2">
            <TabsList className="h-9">
              <TabsTrigger value="single" className="text-xs gap-1.5">
                <Icon name="mail" size="13px" />
                Direct Invite
              </TabsTrigger>
              <TabsTrigger value="bulk-csv" className="text-xs gap-1.5">
                <Icon name="file-text" size="13px" />
                Bulk Invite
              </TabsTrigger>
            </TabsList>
            <SubmitButton
              activeTab={activeTab}
              btnState={btnStates[activeTab]}
              onSubmit={handleSubmit}
            />
          </div>

          {/* Tab Contents */}
          <TabsContent value="single" className="">
            <SingleEmailForm
              ref={singleRef}
              onSuccess={handleSuccess}
              onBtnState={handleBtnState("single")}
              mergeId={mergeId}
            />
          </TabsContent>

          <TabsContent value="bulk-csv" className="">
            <BulkCsvForm
              ref={csvRef}
              onSuccess={handleSuccess}
              onBtnState={handleBtnState("bulk-csv")}
              mergeId={mergeId}
            />
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  );
}
