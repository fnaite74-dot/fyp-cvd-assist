"""Safe, in-memory image reading shared by all services.

Privacy (images are processed in memory and never stored): the upload is read as the raw request
body straight into memory.
Nothing is written to disk. (FastAPI's multipart UploadFile would spill files over 1 MB to a
temporary file on disk, which is why multipart is not used.)
"""

import io

import numpy as np
from fastapi import HTTPException, Request
from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError

from app.config import ALLOWED_IMAGE_FORMATS, MAX_IMAGE_PIXELS, MAX_UPLOAD_BYTES

# Pillow's own guard raises an error above 2x this value; our explicit check below is stricter.
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
_SRGB = ImageCms.createProfile("sRGB")

TOO_LARGE = f"The image is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB. Please choose a smaller file."
NOT_AN_IMAGE = "This file is not a supported image. Please choose a JPG, PNG or WEBP file."
UNREADABLE = "The image could not be read. It may be damaged or incomplete."


async def read_body_limited(request: Request, max_bytes: int = MAX_UPLOAD_BYTES) -> bytes:
    """Read the request body into memory, stopping as soon as it exceeds max_bytes."""
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > max_bytes:
        raise HTTPException(status_code=413, detail=TOO_LARGE)  # reject before reading anything
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > max_bytes:  # also catches a missing or false Content-Length
            raise HTTPException(status_code=413, detail=TOO_LARGE)
    if not body:
        raise HTTPException(status_code=400, detail="The file is empty. Please choose an image.")
    return bytes(body)


def decode_image(data: bytes) -> np.ndarray:
    """Bytes -> uint8 array (H, W, 3) RGB or (H, W, 4) RGBA, upright and in sRGB.

    Raises HTTPException 415 (not JPEG/PNG/WEBP), 413 (too many pixels) or 400 (damaged).
    """
    try:
        img = Image.open(io.BytesIO(data))  # reads the header only; pixels are not decoded yet
    except UnidentifiedImageError:
        raise HTTPException(status_code=415, detail=NOT_AN_IMAGE)
    except Image.DecompressionBombError:
        raise HTTPException(status_code=413, detail="The image has too many pixels.")

    # The real format from the file content, not the file name or browser-reported type.
    if img.format not in ALLOWED_IMAGE_FORMATS:
        raise HTTPException(status_code=415, detail=NOT_AN_IMAGE)
    if img.width * img.height > MAX_IMAGE_PIXELS:
        raise HTTPException(status_code=413, detail="The image has too many pixels.")

    try:
        img.load()  # decodes the first frame (animated files: first frame only)
        img = ImageOps.exif_transpose(img)  # phone photos store rotation in EXIF
    except (OSError, ValueError, SyntaxError):
        raise HTTPException(status_code=400, detail=UNREADABLE)

    has_alpha = img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info)
    target = "RGBA" if has_alpha else "RGB"

    # Convert embedded colour profiles (e.g. iPhone Display P3) to sRGB, so names are right.
    icc = img.info.get("icc_profile")
    if icc:
        try:
            if img.mode not in ("RGB", "RGBA", "CMYK"):
                img = img.convert(target)
            out_mode = "RGB" if img.mode == "CMYK" else img.mode
            img = ImageCms.profileToProfile(img, ImageCms.ImageCmsProfile(io.BytesIO(icc)), _SRGB, outputMode=out_mode)
        except (ImageCms.PyCMSError, OSError, ValueError):
            pass  # unusable profile: treat the pixels as sRGB, the web default

    return np.asarray(img.convert(target))
