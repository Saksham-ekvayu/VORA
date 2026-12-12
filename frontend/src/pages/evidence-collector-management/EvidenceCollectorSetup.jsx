/* eslint-disable react/prop-types */
import { lazy, useState, useEffect, useCallback, useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";

import { useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "@/context/authContext/useAuth";
import { ROUTES } from "@/routes/constants/route.constant";
import Icon from "@/components/custom/icon/Icon";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Badge } from "@/components/ui/badge";
import SearchInput from "@/components/custom/SearchInput";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { cn } from "@/lib/utils";
import {
  getDeploymentFrameworkClientControls,
  updateDeploymentPointPath,
  bulkUpdateDeploymentPointPaths,
} from "@/services/deploymentFrameworkService";
import { getEvidenceCollectorAccessStatus } from "@/services/evidenceCollectorService";
import {
  getSubscriptionInfo,
  useSubscriptionStatus,
} from "@/hooks/useSubscriptionStatus";
import EvidenceLockBanner from "./components/EvidenceLockBanner";
import { toast } from "sonner";
import { canManageEvidenceCollector } from "@/utils/commonUtils";
import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";
import { capitalizeFirstLetter } from "@/utils/stringUtils";
import LazyBoundary from "@/components/custom/LazyBoundary";
import EmailInvitationTable from "./components/EmailInvitationTable";

const BulkSetupModal = lazy(() => import("./components/BulkSetupModal"));
const SendAgentEmailModal = lazy(
  () => import("./components/SendAgentEmailModal")
);
const SecurityMonitoringInfoModal = lazy(
  () => import("./components/SecurityMonitoringInfoModal")
);
import CardWrapper from "../../components/custom/CardWrapper";
import PageTitle from "@/components/custom/PageTitle";
import SelectDropdown from "@/components/custom/SelectDropdown";
import {
  validateRequiredValue,
  validateEvidencePathSourceForm,
} from "@/utils/formValidation";

// ─── Pure helpers ─────────────────────────────────────────────────────────────

const SOURCE_OPTIONS = [
  { value: "local", label: "Local" },
  { value: "aws", label: "AWS" },
];

/**
 * Flatten all documents' sections into a single list.
 * Sections are kept as-is per document — no merging by id,
 * because different documents can have the same section ids.
 * A stable unique key (docIndex + section.id) is added for React rendering.
 */
function normalizePoint(point) {
  return {
    ...point,
    path: point?.path ?? "",
    source: point?.source ?? "",
  };
}

function normalizeControl(control) {
  return {
    ...control,
    dps: (control?.deployment_points ?? control?.dps ?? []).map(normalizePoint),
  };
}

function normalizeSection(section, sectionIndex = 0) {
  return {
    ...section,
    _key: `${sectionIndex}-${section?.id ?? section?.name}`,
    controls: (section?.controls ?? []).map(normalizeControl),
  };
}

function normalizeFramework(framework) {
  const sections =
    framework?.controls ??
    framework?.package?.documents?.flatMap((doc) => doc.sections ?? []) ??
    [];

  return {
    ...framework,
    id: framework?.frameworkId ?? framework?.id,
    sections: sections.map(normalizeSection),
    package: {
      ...framework?.package,
      packageVersion:
        framework?.packageVersion ?? framework?.package?.packageVersion ?? null,
    },
  };
}

function normalizeClientControlsResponse(data = []) {
  return data.map(normalizeFramework);
}

function extractInitialSelection(data, targetFwId) {
  let firstFw = data[0] ?? null;
  if (targetFwId) {
    const found = data.find((f) => f.id === targetFwId);
    if (found) firstFw = found;
  }
  const sections = firstFw?.sections ?? [];
  const firstSection = sections[0] ?? null;
  const firstControl = firstSection?.controls?.[0] ?? null;
  return { firstFw, firstSection, firstControl };
}

function getPathKey(frameworkId, sectionKey, controlId, dpId) {
  return `${frameworkId}-${sectionKey}-${controlId}-${dpId}`;
}

function collectDpPaths(ctrl, accPaths, accSources, frameworkId, sectionKey) {
  for (const dp of ctrl?.dps ?? []) {
    const key = getPathKey(frameworkId, sectionKey, ctrl.id, dp.id);
    if (dp.path) accPaths[key] = dp.path;
    if (dp.source) accSources[key] = dp.source;
  }
}

function collectSectionPaths(section, accPaths, accSources, frameworkId) {
  for (const ctrl of section?.controls ?? [])
    collectDpPaths(ctrl, accPaths, accSources, frameworkId, section._key);
}

function buildSavedPaths(data) {
  const savedPaths = {};
  const savedSources = {};
  for (const fw of data) {
    for (const section of fw?.sections ?? [])
      collectSectionPaths(section, savedPaths, savedSources, fw.id);
  }
  return { savedPaths, savedSources };
}

function getBulkSetupValidationError(
  bulkPath,
  bulkSource,
  isLocked,
  statusMessage
) {
  if (isLocked) {
    return (
      statusMessage || "Framework assignment or subscription is not active."
    );
  }

  const pathError = validateRequiredValue(bulkPath, "Path");
  const sourceError = validateRequiredValue(bulkSource, "Source");
  if (pathError || sourceError) {
    return "Both path and source are required before saving";
  }

  const { path: pathTextError, source: sourceTextError } =
    validateEvidencePathSourceForm(bulkPath, bulkSource);
  return pathTextError || sourceTextError || null;
}

function updateBulkSetupState(
  selectedFw,
  payload,
  paths,
  sources,
  savedPaths,
  savedSources
) {
  const nextState = {
    paths: { ...paths },
    sources: { ...sources },
    savedPaths: { ...savedPaths },
    savedSources: { ...savedSources },
  };

  for (const section of selectedFw.sections || []) {
    for (const control of section.controls || []) {
      for (const point of control.dps || []) {
        const pointKey = getPathKey(
          selectedFw.id,
          section._key,
          control.id,
          point.id
        );
        nextState.savedPaths[pointKey] = payload.path;
        nextState.savedSources[pointKey] = payload.source;
        nextState.paths[pointKey] = payload.path;
        nextState.sources[pointKey] = payload.source;
      }
    }
  }

  return nextState;
}

// ─── Column Panel ─────────────────────────────────────────────────────────────

function ColPanel({ title, badge, children, className = "" }) {
  return (
    <Card
      className={`flex flex-col h-full rounded border border-border bg-linear-to-br from-background to-card overflow-hidden gap-0 py-0 shadow-sm ${className}`}
    >
      <CardHeader className="flex flex-row items-center justify-between border-b border-border px-3 py-2 pb-2! shrink-0">
        <CardTitle className="text-xs font-semibold text-foreground">
          {title}
        </CardTitle>
        {badge !== undefined && (
          <Badge
            variant="default"
            className="w-4 h-4 p-0 flex items-center justify-center text-[9px] font-bold"
          >
            {badge}
          </Badge>
        )}
      </CardHeader>
      <CardContent className="flex-1 p-0 overflow-hidden">
        <ScrollArea className="h-full">
          <div className="p-2 space-y-1">{children}</div>
        </ScrollArea>
      </CardContent>
    </Card>
  );
}

// ─── Shared Components ────────────────────────────────────────────────────────

const FILTER_OPTIONS = [
  { label: "All Points", value: "all" },
  { label: "Configured", value: "configured" },
  { label: "Unconfigured", value: "unconfigured" },
];

function FilterDropdown({ value, onChange, counts }) {
  const [open, setOpen] = useState(false);
  const selectedOption =
    FILTER_OPTIONS.find((opt) => opt.value === value) || FILTER_OPTIONS[0];

  const handleSelect = (val) => {
    onChange(val);
    setOpen(false);
  };

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          variant="outline"
          size="sm"
          className={cn(
            "relative flex items-center gap-2 text-xs font-medium justify-between h-8",
            "border-border bg-accent hover:border-primary hover:bg-primary/10",
            open && "border-primary bg-primary/10"
          )}
        >
          <div className="flex items-center gap-1.5 min-w-0">
            <Icon
              name="filter"
              size="16px"
              className="size-4 text-primary shrink-0"
            />
            <span className="truncate">{selectedOption.label}</span>
          </div>
          <Icon
            name="chevron-down"
            size="14px"
            className="size-3.5 text-muted-foreground shrink-0 ml-1"
          />
          {counts && (
            <span className="absolute -top-2 -right-2 bg-primary text-primary-foreground text-[10px] font-bold px-1.5 py-0.5 rounded shadow-sm leading-none border border-background">
              {counts[value]}
            </span>
          )}
        </Button>
      </PopoverTrigger>
      <PopoverContent
        align="end"
        sideOffset={8}
        className="w-36 p-1 shadow-2xl"
      >
        <div className="space-y-0.5">
          {FILTER_OPTIONS.map((opt) => {
            const active = value === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => handleSelect(opt.value)}
                className={cn(
                  "w-full flex items-center justify-between rounded px-2 py-2 text-xs text-left transition-colors cursor-pointer",
                  active
                    ? "bg-primary/15 text-primary font-medium"
                    : "text-foreground hover:bg-accent"
                )}
              >
                <span className="font-medium">{opt.label}</span>
                {active && (
                  <Icon
                    name="check"
                    size="14px"
                    className="size-3.5 shrink-0"
                  />
                )}
              </button>
            );
          })}
        </div>
      </PopoverContent>
    </Popover>
  );
}

function getFrameworkVersionSubtitle(fw) {
  if (!fw) return "";
  const version = fw.frameworkVersion || "";
  const pkgVersion = fw.packageVersion || fw.package?.packageVersion || "";
  if (version && pkgVersion) {
    return `${version} (v${pkgVersion})`;
  }
  if (version) return version;
  if (pkgVersion) return `v${pkgVersion}`;
  return "";
}

// ─── Framework Dropdown ───────────────────────────────────────────────────────
function FrameworkDropdown({ frameworks = [], selectedFw, onSelect }) {
  const [open, setOpen] = useState(false);

  const handleSelect = (fw) => {
    onSelect(fw);
    setOpen(false);
  };

  const selectedSubtitle = getFrameworkVersionSubtitle(selectedFw);

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          variant="outline"
          size="sm"
          className={cn(
            "flex items-center gap-2 text-xs font-medium max-w-65 justify-between h-8",
            "border-border bg-accent hover:border-primary hover:bg-primary/10",
            open && "border-primary bg-primary/10"
          )}
        >
          <div className="flex items-center gap-1.5 min-w-0">
            <Icon
              name="security"
              size="20px"
              className="text-primary shrink-0"
            />
            <div className="flex flex-col items-start min-w-0">
              <span className="truncate max-w-45 leading-tight">
                {selectedFw ? selectedFw.frameworkName : "Select Framework"}
              </span>
              {selectedSubtitle && (
                <span className="text-2.5 text-muted-foreground leading-tight">
                  {selectedSubtitle}
                </span>
              )}
            </div>
          </div>
          <Icon
            name="chevron-down"
            size="14px"
            className="size-3.5 text-muted-foreground shrink-0 ml-1"
          />
        </Button>
      </PopoverTrigger>
      <PopoverContent
        align="end"
        sideOffset={8}
        className="w-auto min-w-65 p-1 shadow-2xl"
      >
        <div className="space-y-0.5">
          {frameworks.map((fw) => {
            const active = selectedFw?.id === fw.id;
            const subtitle = getFrameworkVersionSubtitle(fw);
            return (
              <button
                key={fw.id}
                type="button"
                onClick={() => handleSelect(fw)}
                className={cn(
                  "w-full flex items-center justify-between rounded px-2 py-2 text-xs text-left transition-colors cursor-pointer",
                  active
                    ? "bg-primary/15 text-primary font-medium"
                    : "text-foreground hover:bg-accent"
                )}
              >
                <div className="flex flex-col items-start pr-4">
                  <span className="font-medium whitespace-nowrap">
                    {fw.frameworkName}
                  </span>
                  {subtitle && (
                    <span className="text-2.5 text-muted-foreground mt-0.5">
                      {subtitle}
                    </span>
                  )}
                </div>
                {active && (
                  <Icon
                    name="check"
                    size="14px"
                    className="size-3.5 shrink-0"
                  />
                )}
              </button>
            );
          })}
          {frameworks.length === 0 && (
            <p className="text-xs text-muted-foreground text-center py-3">
              No frameworks available
            </p>
          )}
        </div>
      </PopoverContent>
    </Popover>
  );
}

// ─── Main Page ────────────────────────────────────────────────────────────────

export default function EvidenceCollectorSetup() {
  const { user } = useAuth();
  const canManage = canManageEvidenceCollector(user?.role);
  const navigate = useNavigate();

  const [frameworks, setFrameworks] = useState([]);

  const [searchParams, setSearchParams] = useSearchParams();

  const [selectedFw, setSelectedFw] = useState(null);
  const [selectedSection, setSelectedSection] = useState(null);
  const [selectedControl, setSelectedControl] = useState(null);
  const [globalSearch, setGlobalSearch] = useState("");
  const [dpFilter, setDpFilter] = useState(searchParams.get("filter") || "all");
  const [paths, setPaths] = useState({});
  const [savedPaths, setSavedPaths] = useState({});
  const [sources, setSources] = useState({});
  const [savedSources, setSavedSources] = useState({});
  const [savingDp, setSavingDp] = useState(null);
  const [isBulkSetupOpen, setIsBulkSetupOpen] = useState(false);
  const [isEmailModalOpen, setIsEmailModalOpen] = useState(false);
  const [isInfoModalOpen, setIsInfoModalOpen] = useState(false);
  const [emailRefreshTrigger, setEmailRefreshTrigger] = useState(0);
  const [accessStatus, setAccessStatus] = useState(null);

  const subscriptionInfo = useSubscriptionStatus(selectedFw);
  const isSelectedFrameworkLocked = Boolean(
    selectedFw && !subscriptionInfo.isActive
  );
  const isAnyFrameworkActive = useMemo(() => {
    if (frameworks.length > 0) {
      return frameworks.some((fw) => getSubscriptionInfo(fw).isActive);
    }
    return Boolean(accessStatus?.hasActiveFramework);
  }, [frameworks, accessStatus?.hasActiveFramework]);

  let selectedLockTitle = "Framework Operations Locked";
  if (subscriptionInfo.isExpired) {
    selectedLockTitle = "Subscription Expired — Operations Locked";
  } else if (subscriptionInfo.isRevoked) {
    selectedLockTitle = "Framework Assignment Revoked — Operations Locked";
  }

  // ── Fetch ─────────────────────────────────────────────────────────────────
  const { data: clientControlsPayload, isPending: loading } = useQuery({
    queryKey: queryKeys.evidenceCollector.devices({ scope: "client-controls" }),
    queryFn: async () => {
      try {
        const [res, accessRes] = await Promise.all([
          getDeploymentFrameworkClientControls(),
          getEvidenceCollectorAccessStatus().catch(() => null),
        ]);
        return { res, accessRes };
      } catch (err) {
        toast.error(err.message || "Failed to load client controls");
        throw err;
      }
    },
  });

  useEffect(() => {
    if (!clientControlsPayload) return;
    const { res, accessRes } = clientControlsPayload;
    if (accessRes?.data) {
      setAccessStatus(accessRes.data);
    }
    if (!res?.success || !Array.isArray(res.data)) return;

    const frameworksData = normalizeClientControlsResponse(res.data);
    const fwIdFromUrl = new URLSearchParams(globalThis.location.search).get(
      "frameworkId"
    );
    const { firstFw, firstSection, firstControl } = extractInitialSelection(
      frameworksData,
      fwIdFromUrl
    );

    setFrameworks(frameworksData);
    setSelectedFw(firstFw);
    setSelectedSection(firstSection);
    setSelectedControl(firstControl);
    const { savedPaths: sp, savedSources: ss } =
      buildSavedPaths(frameworksData);
    setPaths(sp);
    setSavedPaths(sp);
    setSources(ss);
    setSavedSources(ss);
  }, [clientControlsPayload]);

  // Sync state to URL
  useEffect(() => {
    if (!selectedFw) return;
    setSearchParams(
      (prev) => {
        const currentFw = prev.get("frameworkId");
        const currentFilter = prev.get("filter") || "all";
        if (currentFw !== selectedFw.id || currentFilter !== dpFilter) {
          const next = new URLSearchParams(prev);
          next.set("frameworkId", selectedFw.id);
          if (dpFilter === "all") next.delete("filter");
          else next.set("filter", dpFilter);
          return next;
        }
        return prev;
      },
      { replace: true }
    );
  }, [selectedFw, dpFilter, setSearchParams]);

  // ── Derived data ──────────────────────────────────────────────────────────
  const sections = useMemo(
    () => selectedFw?.sections ?? [],
    [selectedFw?.sections]
  );
  const controls = useMemo(
    () => selectedSection?.controls ?? [],
    [selectedSection?.controls]
  );
  const points = useMemo(
    () => selectedControl?.dps ?? [],
    [selectedControl?.dps]
  );

  const dpCounts = useMemo(() => {
    let all = 0;
    let configured = 0;
    let unconfigured = 0;

    for (const s of sections) {
      for (const c of s.controls || []) {
        for (const dp of c.dps || []) {
          all++;
          const pathKey = getPathKey(selectedFw?.id, s._key, c.id, dp.id);
          const dpPath = savedPaths[pathKey] ?? "";
          const dpSource = savedSources[pathKey] ?? "";
          if (dpPath.trim().length > 0 && dpSource.trim().length > 0)
            configured++;
          else unconfigured++;
        }
      }
    }
    return { all, configured, unconfigured };
  }, [sections, savedPaths, savedSources, selectedFw?.id]);

  const getCurrentPathKey = (dpId) =>
    getPathKey(
      selectedFw?.id,
      selectedSection?._key,
      selectedControl?.id,
      dpId
    );
  const getPath = (dpId) => paths[getCurrentPathKey(dpId)] ?? "";
  const setPath = (dpId, val) =>
    setPaths((prev) => ({ ...prev, [getCurrentPathKey(dpId)]: val }));

  const getSource = (dpId) => sources[getCurrentPathKey(dpId)] ?? "";
  const setSource = (dpId, val) =>
    setSources((prev) => ({ ...prev, [getCurrentPathKey(dpId)]: val }));

  const pointMatches = (dp, sKey, c) => {
    const pathKey = getPathKey(selectedFw?.id, sKey, c.id, dp.id);
    const dpPath = savedPaths[pathKey] ?? "";
    const dpSource = savedSources[pathKey] ?? "";
    const isConfigured = dpPath.trim().length > 0 && dpSource.trim().length > 0;

    if (dpFilter === "configured" && !isConfigured) return false;
    if (dpFilter === "unconfigured" && isConfigured) return false;

    return true;
  };

  const sectionHasMatchingPoint = (s) => {
    if (dpFilter === "all") return true;
    return (s.controls || []).some((c) =>
      (c.dps || []).some((dp) => pointMatches(dp, s._key, c))
    );
  };

  const getMatchingControlsCount = (sec) => {
    if (dpFilter === "all") return sec.controls?.length ?? 0;
    return (sec.controls || []).filter((c) =>
      (c.dps || []).some((dp) => pointMatches(dp, sec._key, c))
    ).length;
  };

  const controlHasMatchingPoint = (c) => {
    if (dpFilter === "all") return true;
    return (c.dps || []).some((dp) =>
      pointMatches(dp, selectedSection?._key, c)
    );
  };

  const getMatchingDpCount = (ctrl) => {
    if (dpFilter === "all") return ctrl.dps?.length ?? 0;
    return (ctrl.dps || []).filter((dp) =>
      pointMatches(dp, selectedSection?._key, ctrl)
    ).length;
  };

  const lowerSearch = globalSearch.toLowerCase();

  const filteredSections = sections.filter((s) => {
    const matchesSearch =
      !lowerSearch ||
      s.name.toLowerCase().includes(lowerSearch) ||
      String(s.id).toLowerCase().includes(lowerSearch) ||
      (s.controls || []).some(
        (c) =>
          c.name.toLowerCase().includes(lowerSearch) ||
          String(c.id).toLowerCase().includes(lowerSearch) ||
          (c.dps || []).some((dp) =>
            dp.name?.toLowerCase().includes(lowerSearch)
          )
      );
    const matchesGlobal = sectionHasMatchingPoint(s);
    return matchesSearch && matchesGlobal;
  });

  const filteredControls = controls.filter((c) => {
    const matchesSearch =
      !lowerSearch ||
      c.name.toLowerCase().includes(lowerSearch) ||
      String(c.id).toLowerCase().includes(lowerSearch) ||
      (c.dps || []).some((dp) =>
        dp.name?.toLowerCase().includes(lowerSearch)
      ) ||
      selectedSection?.name.toLowerCase().includes(lowerSearch) ||
      String(selectedSection?.id).toLowerCase().includes(lowerSearch);
    const matchesGlobal = controlHasMatchingPoint(c);
    return matchesSearch && matchesGlobal;
  });

  const filteredPoints = points.filter((dp) => {
    const matchesSearch =
      !lowerSearch ||
      dp.name?.toLowerCase().includes(lowerSearch) ||
      selectedControl?.name.toLowerCase().includes(lowerSearch) ||
      String(selectedControl?.id).toLowerCase().includes(lowerSearch) ||
      selectedSection?.name.toLowerCase().includes(lowerSearch) ||
      String(selectedSection?.id).toLowerCase().includes(lowerSearch);
    return (
      matchesSearch && pointMatches(dp, selectedSection?._key, selectedControl)
    );
  });

  // ── Save path ─────────────────────────────────────────────────────────────
  const handleSavePath = useCallback(
    async (dpId) => {
      if (!canManage) return;
      if (isSelectedFrameworkLocked) {
        toast.error(
          subscriptionInfo.statusMessage ||
            "Framework assignment or subscription is not active."
        );
        return;
      }
      const pathKey = getPathKey(
        selectedFw.id,
        selectedSection._key,
        selectedControl.id,
        dpId
      );
      const pathVal = (paths[pathKey] ?? "").trim();
      const sourceVal = (sources[pathKey] ?? "").trim();

      const pathError = validateRequiredValue(pathVal, "Path");
      const sourceError = validateRequiredValue(sourceVal, "Source");
      if (pathError || sourceError) {
        toast.error("Both path and source are required before saving");
        return;
      }
      const { path: pathTextError, source: sourceTextError } =
        validateEvidencePathSourceForm(pathVal, sourceVal);
      if (pathTextError || sourceTextError) {
        toast.error(pathTextError || sourceTextError);
        return;
      }

      setSavingDp(pathKey);
      try {
        const res = await updateDeploymentPointPath(selectedFw.id, {
          packageVersion:
            selectedFw.packageVersion ?? selectedFw.package?.packageVersion,
          sectionId: selectedSection.id,
          controlId: selectedControl.id,
          pointId: dpId,
          path: pathVal,
          source: sourceVal,
        });

        if (res.success) {
          toast.success(res.message);
          setSavedPaths((prev) => ({ ...prev, [pathKey]: pathVal }));
          setSavedSources((prev) => ({ ...prev, [pathKey]: sourceVal }));
        }
      } catch (err) {
        console.error("Failed to save path:", err);
        toast.error(err.message);
      } finally {
        setSavingDp(null);
      }
    },
    [
      selectedFw,
      selectedSection,
      selectedControl,
      paths,
      sources,
      isSelectedFrameworkLocked,
      canManage,
      subscriptionInfo.statusMessage,
    ]
  );

  const handleBulkApply = useCallback(
    async (bulkPath, bulkSource) => {
      if (!canManage || !selectedFw) return;

      const validationError = getBulkSetupValidationError(
        bulkPath,
        bulkSource,
        isSelectedFrameworkLocked,
        subscriptionInfo.statusMessage
      );
      if (validationError) {
        toast.error(validationError);
        return;
      }

      try {
        const payload = {
          frameworkId: selectedFw.id || selectedFw.frameworkId,
          frameworkVersion: selectedFw.frameworkVersion,
          packageVersion:
            selectedFw.packageVersion ?? selectedFw.package?.packageVersion,
          path: bulkPath.trim(),
          source: bulkSource.trim(),
        };

        const res = await bulkUpdateDeploymentPointPaths(
          selectedFw.id,
          payload
        );

        if (res.success) {
          toast.success(res.message);
          const nextState = updateBulkSetupState(
            selectedFw,
            payload,
            paths,
            sources,
            savedPaths,
            savedSources
          );
          setSavedPaths(nextState.savedPaths);
          setSavedSources(nextState.savedSources);
          setPaths(nextState.paths);
          setSources(nextState.sources);
        }
      } catch (err) {
        console.error("Failed to bulk update paths:", err);
        toast.error(err.message || "Failed to apply bulk update");
      }
    },
    [
      selectedFw,
      paths,
      sources,
      savedPaths,
      savedSources,
      isSelectedFrameworkLocked,
      canManage,
      subscriptionInfo.statusMessage,
    ]
  );

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[60vh]">
        <LoadingSpinner />
      </div>
    );
  }

  return (
    <div className="space-y-4 my-2">
      <PageTitle title="Evidence Collector Setup" />

      {/* ── Step 1 Card ─────────────────────────────────────────────── */}
      <CardWrapper
        left={
          <div className="flex items-center gap-2 py-0.5">
            <div className="relative shrink-0">
              <div className="w-8 h-8 rounded bg-primary/10 flex items-center justify-center">
                <Icon name="settings" size="18px" className="text-primary" />
              </div>
              <span className="absolute -top-1 -left-1 w-3.5 h-3.5 rounded bg-primary flex items-center justify-center text-[8px] font-bold text-primary-foreground shadow-sm">
                1
              </span>
            </div>
            <div className="flex flex-col min-w-0">
              <h2 className="text-sm font-semibold text-foreground whitespace-nowrap">
                Evidence Collector Setup
              </h2>
              <p className="text-[11px] text-muted-foreground whitespace-nowrap truncate max-w-72 2xl:max-w-md">
                Configure control monitoring paths and sources.
              </p>
            </div>
          </div>
        }
        right={
          <div className="flex items-center gap-2 flex-nowrap">
            {/* Info Button */}
            <Button
              variant="outline"
              size="sm"
              onClick={() => setIsInfoModalOpen(true)}
              className="text-xs font-medium h-8 border-border bg-accent hover:border-primary hover:bg-primary/10 gap-1.5 px-2.5 shrink-0"
            >
              <Icon
                name="info"
                size="14px"
                className="size-3.5 text-primary shrink-0"
              />
              Setup Info
            </Button>

            {/* Global Search */}
            <SearchInput
              value={globalSearch}
              onChange={setGlobalSearch}
              onClear={() => setGlobalSearch("")}
              placeholder="Search Sections, Controls & DPs..."
              className="w-50 h-8 text-xs bg-muted rounded border-border border"
            />

            {/* Global DP Filter */}
            <FilterDropdown
              value={dpFilter}
              onChange={setDpFilter}
              counts={dpCounts}
            />

            {/* Framework selector dropdown */}
            <FrameworkDropdown
              frameworks={frameworks}
              selectedFw={selectedFw}
              onSelect={(fw) => {
                setSelectedFw(fw);
                const nextSection = fw.sections?.[0] ?? null;
                setSelectedSection(nextSection);
                setSelectedControl(nextSection?.controls?.[0] ?? null);
              }}
            />

            {canManage && (
              <Button
                variant="outline"
                size="sm"
                disabled={!selectedFw || isSelectedFrameworkLocked}
                title={
                  isSelectedFrameworkLocked
                    ? subscriptionInfo.statusMessage
                    : undefined
                }
                onClick={() => {
                  if (!isSelectedFrameworkLocked) setIsBulkSetupOpen(true);
                }}
                className="text-xs font-medium h-8 border-border bg-accent hover:border-primary hover:bg-primary/10 gap-1.5 px-2.5 shrink-0"
              >
                <Icon
                  name="layers"
                  size="14px"
                  className="size-3.5 text-primary shrink-0"
                />
                Bulk Setup
              </Button>
            )}

            {canManage && isBulkSetupOpen && (
              <LazyBoundary fallback={null}>
                <BulkSetupModal
                  isOpen={isBulkSetupOpen}
                  onClose={() => setIsBulkSetupOpen(false)}
                  selectedFw={selectedFw}
                  onApply={handleBulkApply}
                />
              </LazyBoundary>
            )}

            <Button
              variant="outline"
              size="sm"
              onClick={() => void navigate(ROUTES.evidenceCollector.monitoring)}
              className="text-xs font-medium h-8 border-border bg-accent hover:border-primary hover:bg-primary/10 px-2.5 shrink-0"
            >
              <Icon name="chevron-left" size="14px" className="mr-1" /> Back
            </Button>
          </div>
        }
      >
        {isSelectedFrameworkLocked && (
          <EvidenceLockBanner
            title={selectedLockTitle}
            message={subscriptionInfo.statusMessage}
            endsAt={subscriptionInfo.endsAt}
            className="mb-3"
          />
        )}
        {frameworks.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded border border-dashed border-border bg-muted/20 px-6 py-12 text-center">
            <div className="mb-3 flex h-10 w-10 items-center justify-center rounded bg-muted">
              <Icon
                name="shield-alert"
                size="20px"
                className="text-muted-foreground"
              />
            </div>
            <h3 className="text-sm font-semibold text-foreground">
              No Assigned LIVE Frameworks Available
            </h3>
            <p className="mt-1 max-w-md text-xs text-muted-foreground">
              {accessStatus?.message ||
                "No active assigned LIVE framework is available for your account. Ask your Organization Admin to assign you as Primary Org IT Admin on an active LIVE framework."}
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-4 gap-3 h-[70vh]">
            {/* ── Col 1: Sections ────────────────────────────────────────────── */}
            <ColPanel
              title="Sections"
              badge={
                filteredSections.length > 0
                  ? filteredSections.length
                  : undefined
              }
            >
              {filteredSections.map((sec) => (
                <button
                  type="button"
                  key={sec._key}
                  onClick={() => {
                    setSelectedSection(sec);
                    setSelectedControl(sec.controls?.[0] ?? null);
                  }}
                  className={`w-full flex items-center justify-between gap-2 rounded p-2 transition-all cursor-pointer ${
                    selectedSection?._key === sec._key
                      ? "bg-primary/10 text-primary"
                      : "hover:bg-accent"
                  }`}
                >
                  <div className="flex gap-2">
                    <span className="text-[10px] font-bold text-primary shrink-0">
                      {sec.id}
                    </span>
                    <p
                      title={sec.name}
                      className={`text-xs font-semibold leading-snug line-clamp-1 text-left ${
                        selectedSection?._key === sec._key
                          ? "text-primary"
                          : "text-foreground"
                      }`}
                    >
                      {capitalizeFirstLetter(sec.name)}
                    </p>
                  </div>
                  <Badge className="min-w-4 h-4 px-1 rounded flex items-center justify-center text-[9px] font-semibold shrink-0">
                    {getMatchingControlsCount(sec)}
                  </Badge>
                </button>
              ))}
              {filteredSections.length === 0 && (
                <p className="text-xs text-muted-foreground text-center py-6">
                  No sections found
                </p>
              )}
            </ColPanel>

            {/* ── Col 2: Controls ────────────────────────────────────────────── */}
            <ColPanel
              title="Controls"
              badge={filteredControls.length || undefined}
            >
              {filteredControls.length > 0 && (
                <div className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground border-b border-border pb-1 px-1 mb-1">
                  <span className="min-w-12 shrink-0">ID</span>
                  <span>Title</span>
                </div>
              )}
              {filteredControls.map((ctrl) => (
                <button
                  type="button"
                  key={ctrl.id}
                  onClick={() => setSelectedControl(ctrl)}
                  className={`w-full text-left flex items-center justify-between gap-2 rounded px-1 py-1.5 transition-all cursor-pointer ${
                    selectedControl?.id === ctrl.id
                      ? "bg-primary/10"
                      : "hover:bg-accent"
                  }`}
                >
                  <div className="flex items-start gap-2 overflow-hidden flex-1">
                    <span className="text-[10px] font-bold text-primary shrink-0">
                      {ctrl.id}
                    </span>
                    <span
                      className={`text-xs leading-snug line-clamp-1 ${
                        selectedControl?.id === ctrl.id
                          ? "text-primary"
                          : "text-foreground"
                      }`}
                    >
                      {capitalizeFirstLetter(ctrl.name)}
                    </span>
                  </div>
                  <Badge className="min-w-4 h-4 px-1 rounded flex items-center justify-center text-[9px] font-semibold shrink-0">
                    {getMatchingDpCount(ctrl)}
                  </Badge>
                </button>
              ))}
              {!selectedSection && (
                <p className="text-xs text-muted-foreground text-center py-8">
                  Select a section to view controls
                </p>
              )}
              {selectedSection && filteredControls.length === 0 && (
                <p className="text-xs text-muted-foreground text-center py-4">
                  No controls found
                </p>
              )}
            </ColPanel>

            {/* ── Col 3+4: Monitoring Points ─────────────────────────────────── */}
            <ColPanel
              className="col-span-2"
              title={
                selectedControl
                  ? `${selectedControl.id} · ${capitalizeFirstLetter(selectedControl.name)}`
                  : "Monitoring Points"
              }
              badge={selectedControl ? filteredPoints.length : undefined}
            >
              {selectedControl ? (
                <div className="space-y-4 p-1">
                  {filteredPoints.map((dp, idx) => {
                    const dpPath = getPath(dp.id);
                    const dpSource = getSource(dp.id);
                    const currentKey = getCurrentPathKey(dp.id);
                    const { path: pathErr, source: sourceErr } =
                      validateEvidencePathSourceForm(dpPath, dpSource);
                    const showDpPathErr = Boolean(dpPath && pathErr);
                    const showDpSourceErr = Boolean(dpSource && sourceErr);
                    const isUnchanged =
                      dpPath.trim() === (savedPaths[currentKey] ?? "") &&
                      dpSource.trim() === (savedSources[currentKey] ?? "");

                    return (
                      <div key={dp.id}>
                        <p className="text-xs text-foreground mb-1 leading-relaxed">
                          <span className="font-bold text-muted-foreground mr-1">
                            {idx + 1}
                          </span>
                          {capitalizeFirstLetter(dp.name)}
                        </p>
                        <div className="flex items-center gap-2">
                          <Input
                            type="text"
                            leftIcon="folder"
                            placeholder="Enter path..."
                            value={dpPath}
                            disabled={!canManage || isSelectedFrameworkLocked}
                            onChange={(e) => setPath(dp.id, e.target.value)}
                            capitalizeFirstLetter={false}
                            autoCapitalize="none"
                            className={`h-7 text-xs! flex-1 ${
                              showDpPathErr ? "border-destructive" : ""
                            }`}
                          />
                          <SelectDropdown
                            value={dpSource}
                            options={SOURCE_OPTIONS}
                            disabled={!canManage || isSelectedFrameworkLocked}
                            onChange={(val) => setSource(dp.id, val)}
                            placeholder="Source..."
                            matchTriggerWidth={false}
                            className="h-7 text-xs! w-26 shrink-0 px-2 justify-between"
                          />
                          {canManage && (
                            <Button
                              size="xs"
                              className="h-7 text-[10px] font-semibold px-2.5"
                              disabled={
                                isSelectedFrameworkLocked ||
                                savingDp === currentKey ||
                                Boolean(pathErr) ||
                                Boolean(sourceErr) ||
                                isUnchanged
                              }
                              onClick={() => handleSavePath(dp.id)}
                            >
                              {savingDp === currentKey ? "Saving..." : "Save"}
                            </Button>
                          )}
                        </div>
                        {(showDpPathErr || showDpSourceErr) && (
                          <p className="text-[11px] text-destructive mt-1">
                            {showDpPathErr ? pathErr : sourceErr}
                          </p>
                        )}
                      </div>
                    );
                  })}
                  {filteredPoints.length === 0 && (
                    <p className="text-xs text-muted-foreground text-center py-6">
                      No monitoring points found
                    </p>
                  )}
                </div>
              ) : (
                <div className="flex flex-col items-center justify-center h-full text-center py-8">
                  <Icon
                    name="upload"
                    size="40px"
                    className="text-muted-foreground mb-3"
                  />
                  <p className="text-sm text-muted-foreground">
                    Select a control to view monitoring points
                  </p>
                </div>
              )}
            </ColPanel>
          </div>
        )}
      </CardWrapper>

      {/* ── Step 2 Card ─────────────────────────────────────────────── */}
      <EmailInvitationTable
        setIsEmailModalOpen={setIsEmailModalOpen}
        refreshTrigger={emailRefreshTrigger}
        canManage={canManage}
        isOperationsLocked={!isAnyFrameworkActive}
        lockReason={
          accessStatus?.message || subscriptionInfo.statusMessage || ""
        }
        mergeId={selectedFw?.mergeId}
      />

      {/* Send Agent Email Modal */}
      {canManage && isEmailModalOpen && (
        <LazyBoundary fallback={null}>
          <SendAgentEmailModal
            isOpen={isEmailModalOpen}
            onClose={() => setIsEmailModalOpen(false)}
            onSuccess={() => setEmailRefreshTrigger((n) => n + 1)}
            mergeId={selectedFw?.mergeId}
          />
        </LazyBoundary>
      )}

      {/* Security Monitoring Setup Info Modal */}
      {isInfoModalOpen && (
        <LazyBoundary fallback={null}>
          <SecurityMonitoringInfoModal
            isOpen={isInfoModalOpen}
            onClose={() => setIsInfoModalOpen(false)}
          />
        </LazyBoundary>
      )}
    </div>
  );
}
