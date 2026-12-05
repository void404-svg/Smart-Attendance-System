export const MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024;
export const ALLOWED_IMAGE_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp']);

/**
 * Validates an uploaded image file against backend constraints (JPEG/PNG/WebP, <= 5 MB).
 * Returns an error string if invalid, or null if valid.
 */
export function validateImageFile(file) {
  if (!file) {
    return 'Please select an image file.';
  }
  if (!ALLOWED_IMAGE_TYPES.has(file.type)) {
    return `Unsupported format "${file.type || 'unknown'}". Please upload JPEG, PNG, or WebP.`;
  }
  if (file.size > MAX_IMAGE_SIZE_BYTES) {
    const mb = (file.size / (1024 * 1024)).toFixed(2);
    return `Image size (${mb} MB) exceeds the 5 MB limit.`;
  }
  return null;
}

export function extractApiError(err, fallback) {
  const detail = err?.response?.data?.detail || err?.message || fallback;
  return typeof detail === 'string' ? detail : JSON.stringify(detail);
}
