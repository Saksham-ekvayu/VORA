const SUPPORTED_EXPORT_TYPES = new Set([
  "image/jpeg",
  "image/png",
  "image/webp",
]);

export function getOutputMimeType(originalType) {
  if (SUPPORTED_EXPORT_TYPES.has(originalType)) {
    return originalType;
  }
  return "image/png";
}

export function buildCroppedFileName(originalName, outputMime) {
  const baseName = (originalName || "avatar").replace(/\.[^/.]+$/, "");
  const extMap = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
  };
  const ext = extMap[outputMime] || "png";
  return `${baseName}-cropped.${ext}`;
}

export function loadImageElement(src) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("Failed to load selected image."));
    img.src = src;
  });
}

export function computeRotatedDimensions(width, height, rotationDeg) {
  const normalized = ((rotationDeg % 360) + 360) % 360;
  if (normalized === 90 || normalized === 270) {
    return { width: height, height: width };
  }
  return { width, height };
}

export function computeBaseScale(
  imageWidth,
  imageHeight,
  rotationDeg,
  cropSize
) {
  if (!imageWidth || !imageHeight || !cropSize) return 1;
  const { width, height } = computeRotatedDimensions(
    imageWidth,
    imageHeight,
    rotationDeg
  );
  return Math.max(cropSize / width, cropSize / height);
}

export function clampPanOffset({
  x,
  y,
  imageWidth,
  imageHeight,
  rotationDeg,
  zoom,
  cropSize,
}) {
  if (!imageWidth || !imageHeight || !cropSize) {
    return { x: 0, y: 0 };
  }
  const { width: rotW, height: rotH } = computeRotatedDimensions(
    imageWidth,
    imageHeight,
    rotationDeg
  );
  const baseScale = computeBaseScale(
    imageWidth,
    imageHeight,
    rotationDeg,
    cropSize
  );
  const renderedW = rotW * baseScale * zoom;
  const renderedH = rotH * baseScale * zoom;
  const maxOffsetX = Math.max(0, (renderedW - cropSize) / 2);
  const maxOffsetY = Math.max(0, (renderedH - cropSize) / 2);

  return {
    x: Math.min(maxOffsetX, Math.max(-maxOffsetX, x)),
    y: Math.min(maxOffsetY, Math.max(-maxOffsetY, y)),
  };
}

export async function exportCroppedImage({
  imageSrc,
  cropSize = 280,
  outputSize = 512,
  zoom = 1,
  rotation = 0,
  offset = { x: 0, y: 0 },
  originalFileName = "avatar.png",
  originalMimeType = "image/png",
}) {
  const img = await loadImageElement(imageSrc);
  const natW = img.naturalWidth || img.width;
  const natH = img.naturalHeight || img.height;

  const canvas = document.createElement("canvas");
  canvas.width = outputSize;
  canvas.height = outputSize;
  const ctx = canvas.getContext("2d");
  if (!ctx) {
    throw new Error("Canvas 2D context is unavailable.");
  }

  const outputMime = getOutputMimeType(originalMimeType);
  if (outputMime === "image/jpeg") {
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, outputSize, outputSize);
  }

  const ratio = outputSize / cropSize;
  const baseScale = computeBaseScale(natW, natH, rotation, cropSize);
  const totalScale = baseScale * zoom * ratio;

  ctx.save();
  ctx.translate(
    outputSize / 2 + offset.x * ratio,
    outputSize / 2 + offset.y * ratio
  );
  ctx.rotate((rotation * Math.PI) / 180);
  ctx.scale(totalScale, totalScale);
  ctx.drawImage(img, -natW / 2, -natH / 2, natW, natH);
  ctx.restore();

  const blob = await new Promise((resolve, reject) => {
    canvas.toBlob(
      (result) => {
        if (result) resolve(result);
        else reject(new Error("Failed to export cropped image."));
      },
      outputMime,
      0.92
    );
  });

  const fileName = buildCroppedFileName(originalFileName, outputMime);
  return new File([blob], fileName, { type: outputMime });
}
