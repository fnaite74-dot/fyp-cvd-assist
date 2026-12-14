// Load an image in the browser and, if it is larger than needed, shrink it before upload
// (low-bandwidth requirement). Approved rule: max 1600 px on the longest side, only when
// larger; transparency is preserved.

export const UPLOAD_MAX_SIDE = 1600;

export type PreparedImage = {
  image: HTMLImageElement; // decoded original, used to draw the picker canvas
  upload: Blob; // what is sent to the server
  width: number; // size of the uploaded image
  height: number;
  resized: boolean;
};

export function loadImage(file: Blob): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      resolve(img);
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      // Also reached by a non-image file renamed to .jpg/.png, so the message covers both cases.
      reject(new Error("This file could not be opened as an image. It may be damaged, or it may not be a real JPG, PNG or WEBP file."));
    };
    img.src = url;
  });
}

export async function prepareImage(file: File): Promise<PreparedImage> {
  const image = await loadImage(file);
  // Modern browsers apply the photo's EXIF rotation, so these are the upright dimensions.
  const w = image.naturalWidth;
  const h = image.naturalHeight;
  const scale = UPLOAD_MAX_SIDE / Math.max(w, h);
  if (scale >= 1) {
    // Small enough: send the original file untouched (the server fixes rotation itself).
    return { image, upload: file, width: w, height: h, resized: false };
  }

  const canvas = document.createElement("canvas");
  canvas.width = Math.round(w * scale);
  canvas.height = Math.round(h * scale);
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("This browser cannot resize images.");
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(image, 0, 0, canvas.width, canvas.height);

  // JPEG has no transparency, so JPEGs stay JPEG; anything else becomes PNG to keep transparency.
  const type = file.type === "image/jpeg" ? "image/jpeg" : "image/png";
  const upload = await new Promise<Blob>((resolve, reject) =>
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("Resizing failed."))), type, 0.92),
  );
  return { image, upload, width: canvas.width, height: canvas.height, resized: true };
}
