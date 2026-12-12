/* eslint-disable react/prop-types */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import Icon from "@/components/custom/icon/Icon";
import { ModalFooter, ModalHeader } from "@/components/custom/modal";
import {
  clampPanOffset,
  computeBaseScale,
  exportCroppedImage,
} from "@/utils/imageCropUtils";

const DEFAULT_CROP_VIEWPORT_SIZE = 380;
const MIN_ZOOM = 1;
const MAX_ZOOM = 3;
const ZOOM_STEP = 0.05;
const ZOOM_BUTTON_STEP = 0.15;

export default function ImageCropModal({
  isOpen,
  imageSrc,
  originalFile,
  isSaving = false,
  onCancel,
  onConfirm,
}) {
  const [naturalSize, setNaturalSize] = useState({ width: 0, height: 0 });
  const [zoom, setZoom] = useState(1);
  const [rotation, setRotation] = useState(0);
  const [offset, setOffset] = useState({ x: 0, y: 0 });
  const [cropSize, setCropSize] = useState(DEFAULT_CROP_VIEWPORT_SIZE);
  const [isExporting, setIsExporting] = useState(false);
  const viewportRef = useRef(null);
  const dragRef = useRef({
    active: false,
    startX: 0,
    startY: 0,
    originX: 0,
    originY: 0,
  });

  useEffect(() => {
    if (!isOpen) return;
    setZoom(1);
    setRotation(0);
    setOffset({ x: 0, y: 0 });
    setNaturalSize({ width: 0, height: 0 });
  }, [isOpen, imageSrc]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const node = viewportRef.current;
    if (!node) return undefined;

    const updateSize = () => {
      const nextSize = Math.round(node.clientWidth);
      if (nextSize > 0) {
        setCropSize(nextSize);
      }
    };

    updateSize();
    if (typeof ResizeObserver === "undefined") return undefined;

    const observer = new ResizeObserver(updateSize);
    observer.observe(node);
    return () => observer.disconnect();
  }, [isOpen]);

  const baseScale = useMemo(
    () =>
      computeBaseScale(
        naturalSize.width,
        naturalSize.height,
        rotation,
        cropSize
      ),
    [naturalSize.width, naturalSize.height, rotation, cropSize]
  );

  const clampOffset = useCallback(
    (nextOffset, nextZoom = zoom, nextRotation = rotation) =>
      clampPanOffset({
        x: nextOffset.x,
        y: nextOffset.y,
        imageWidth: naturalSize.width,
        imageHeight: naturalSize.height,
        rotationDeg: nextRotation,
        zoom: nextZoom,
        cropSize,
      }),
    [naturalSize.width, naturalSize.height, zoom, rotation, cropSize]
  );

  const handleImageLoad = (e) => {
    const img = e.currentTarget;
    setNaturalSize({
      width: img.naturalWidth || img.width,
      height: img.naturalHeight || img.height,
    });
  };

  const handleZoomChange = (nextZoomValue) => {
    const clampedZoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, nextZoomValue));
    setZoom(clampedZoom);
    setOffset((prev) => clampOffset(prev, clampedZoom, rotation));
  };

  const handleRotate = (deltaDeg) => {
    const nextRotation = (rotation + deltaDeg + 360) % 360;
    setRotation(nextRotation);
    setOffset((prev) => clampOffset(prev, zoom, nextRotation));
  };

  const handleReset = () => {
    setZoom(1);
    setRotation(0);
    setOffset({ x: 0, y: 0 });
  };

  const handlePointerDown = (e) => {
    if (isSaving || isExporting) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    dragRef.current = {
      active: true,
      startX: e.clientX,
      startY: e.clientY,
      originX: offset.x,
      originY: offset.y,
    };
  };

  const handlePointerMove = (e) => {
    if (!dragRef.current.active) return;
    const dx = e.clientX - dragRef.current.startX;
    const dy = e.clientY - dragRef.current.startY;
    setOffset(
      clampOffset({
        x: dragRef.current.originX + dx,
        y: dragRef.current.originY + dy,
      })
    );
  };

  const handlePointerUp = (e) => {
    if (!dragRef.current.active) return;
    dragRef.current.active = false;
    if (e.currentTarget.hasPointerCapture?.(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId);
    }
  };

  const handleWheel = (e) => {
    e.preventDefault();
    const delta = e.deltaY < 0 ? ZOOM_STEP : -ZOOM_STEP;
    handleZoomChange(Number((zoom + delta).toFixed(2)));
  };

  const handleSave = async () => {
    if (!imageSrc || isSaving || isExporting) return;
    setIsExporting(true);
    try {
      const croppedFile = await exportCroppedImage({
        imageSrc,
        cropSize,
        zoom,
        rotation,
        offset,
        originalFileName: originalFile?.name || "avatar.png",
        originalMimeType: originalFile?.type || "image/png",
      });
      await onConfirm?.(croppedFile);
    } finally {
      setIsExporting(false);
    }
  };

  const busy = isSaving || isExporting;
  const effectiveScale = baseScale * zoom;

  return (
    <Dialog
      open={isOpen}
      onOpenChange={(open) => !open && !busy && onCancel?.()}
    >
      <DialogContent className="sm:max-w-md overflow-hidden">
        <ModalHeader
          icon="crop-rotate"
          title="Crop & Rotate Photo"
          description="Drag to reposition, zoom, or rotate before uploading."
        />

        <div className="flex flex-col items-center gap-3 p-2">
          {/* Interactive Crop Viewport */}
          <div
            ref={viewportRef}
            role="application"
            aria-label="Image crop area"
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerUp}
            onPointerCancel={handlePointerUp}
            onWheel={handleWheel}
            className="relative w-full aspect-square overflow-hidden rounded bg-neutral-900 select-none touch-none cursor-grab active:cursor-grabbing border border-border"
          >
            {imageSrc && (
              <img
                src={imageSrc}
                alt="Crop preview"
                onLoad={handleImageLoad}
                draggable={false}
                style={{
                  transform: `translate(-50%, -50%) translate3d(${offset.x}px, ${offset.y}px, 0) rotate(${rotation}deg) scale(${effectiveScale})`,
                }}
                className="absolute top-1/2 left-1/2 max-w-none pointer-events-none select-none will-change-transform"
              />
            )}

            {/* Circular Crop Mask Overlay */}
            <div
              className="pointer-events-none absolute inset-0 rounded-full border-2 border-white/80"
              style={{ boxShadow: "0 0 0 260px rgba(0, 0, 0, 0.55)" }}
            />
          </div>

          <div className="flex items-center justify-between gap-2 w-full">
            {/* Zoom Slider */}
            <div className="flex w-full max-w-95 items-center gap-2">
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label="Zoom out"
                disabled={busy || zoom <= MIN_ZOOM}
                onClick={() =>
                  handleZoomChange(Number((zoom - ZOOM_BUTTON_STEP).toFixed(2)))
                }
                className="h-7 w-7 shrink-0 text-muted-foreground hover:text-foreground"
              >
                <Icon name="zoom-out" size="16px" />
              </Button>
              <input
                type="range"
                aria-label="Zoom image"
                min={MIN_ZOOM}
                max={MAX_ZOOM}
                step={ZOOM_STEP}
                value={zoom}
                disabled={busy}
                onChange={(e) => handleZoomChange(Number(e.target.value))}
                className="h-1.5 w-full cursor-pointer accent-primary"
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label="Zoom in"
                disabled={busy || zoom >= MAX_ZOOM}
                onClick={() =>
                  handleZoomChange(Number((zoom + ZOOM_BUTTON_STEP).toFixed(2)))
                }
                className="h-7 w-7 shrink-0 text-muted-foreground hover:text-foreground"
              >
                <Icon name="zoom-in" size="16px" />
              </Button>
            </div>

            {/* Rotate & Reset Controls */}
            <div className="flex items-center gap-1.5 shrink-0">
              <Button
                type="button"
                variant="outline"
                size="icon"
                aria-label="Rotate 90 degrees"
                title="Rotate 90°"
                disabled={busy}
                onClick={() => handleRotate(90)}
                className="h-8 w-8"
              >
                <Icon name="rotate-cw" size="14px" />
              </Button>
              <Button
                type="button"
                variant="outline"
                size="icon"
                aria-label="Reset crop"
                title="Reset"
                disabled={busy}
                onClick={handleReset}
                className="h-8 w-8 text-muted-foreground"
              >
                <Icon name="refresh-ccw" size="13px" />
              </Button>
            </div>
          </div>
        </div>

        <ModalFooter
          onCancel={onCancel}
          onSubmit={handleSave}
          cancelLabel="Cancel"
          actionLabel="Save & Upload"
          savingLabel="Uploading..."
          isSaving={busy}
          isActionDisabled={!naturalSize.width || busy}
        />
      </DialogContent>
    </Dialog>
  );
}
