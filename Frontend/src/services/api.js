import axios from 'axios';
import { getFreshIdToken } from './firebase';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '') || 'http://localhost:8000';

const AUTH_STORAGE_KEY = 'andaaz_se_auth_token';

export function getAuthToken() {
  try {
    return (
      window.localStorage.getItem(AUTH_STORAGE_KEY) ||
      import.meta.env.VITE_AUTH_TOKEN ||
      ''
    );
  } catch {
    return import.meta.env.VITE_AUTH_TOKEN || '';
  }
}

export function setAuthToken(token) {
  try {
    if (token) {
      window.localStorage.setItem(AUTH_STORAGE_KEY, token.trim());
    } else {
      window.localStorage.removeItem(AUTH_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors in restricted environments
  }
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    Accept: 'application/json',
  },
});

apiClient.interceptors.request.use(async (config) => {
  const freshToken = await getFreshIdToken().catch(() => '');
  const token = freshToken || getAuthToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export async function getCurrentUserProfile() {
  const response = await apiClient.get('/api/auth/me');
  return response.data;
}

/**
 * Extracts a human-readable error message from an Axios error.
 */
export function normalizeApiError(error) {
  if (axios.isCancel(error)) {
    return 'Request was cancelled.';
  }
  if (error?.response) {
    const data = error.response.data;
    if (typeof data?.detail === 'string') return data.detail;
    if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
      return data.detail[0].msg;
    }
    if (typeof data?.error?.message === 'string') return data.error.message;
    if (typeof data?.message === 'string') return data.message;
    return `Server returned an error (${error.response.status}).`;
  }
  if (error?.request) {
    const requestUrl = String(error?.config?.url || '');
    if (requestUrl.startsWith('http') && !requestUrl.startsWith(API_BASE_URL)) {
      return 'Direct upload to S3 storage failed. Please verify your S3 bucket CORS configuration allows PUT requests from this origin.';
    }
    return `Unable to reach the Andaaz Se server at ${API_BASE_URL}. Please ensure the backend is running.`;
  }
  return error?.message || 'An unexpected error occurred.';
}

async function readFileHeaderBase64(file) {
  const slice = file.slice(0, 32);
  const buffer = await slice.arrayBuffer();
  const bytes = new Uint8Array(buffer);
  let binary = '';
  for (let i = 0; i < bytes.length; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  return window.btoa(binary);
}

/**
 * 1. Request presigned S3 upload URL from FastAPI
 * 2. Upload recording directly to private S3 bucket
 * 3. Create recipe record with selected visibility ('public' | 'private')
 */
export async function uploadCookingRecording(
  { file, recipeName, cookName, language, visibility = 'private' },
  onUploadProgress
) {
  const fileHeaderBase64 = await readFileHeaderBase64(file);

  const presignRes = await apiClient.post('/api/recipes/upload-url', {
    file_name: file.name,
    content_type: file.type || 'video/mp4',
    file_size: file.size,
    file_header_base64: fileHeaderBase64,
  });

  const {
    recipe_id,
    video_s3_key,
    upload_mode,
    upload_url,
    part_urls,
    part_size_bytes,
  } = presignRes.data;

  if (upload_mode === 'single' && upload_url) {
    await axios.put(upload_url, file, {
      headers: { 'Content-Type': file.type || 'video/mp4' },
      timeout: 0,
      onUploadProgress: (progressEvent) => {
        if (!onUploadProgress || !progressEvent.total) return;
        const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
        onUploadProgress(percent);
      },
    });
  } else if (upload_mode === 'multipart' && Array.isArray(part_urls)) {
    const chunkSize = part_size_bytes || 10 * 1024 * 1024;
    for (let i = 0; i < part_urls.length; i += 1) {
      const part = part_urls[i];
      const start = (part.part_number - 1) * chunkSize;
      const end = Math.min(start + chunkSize, file.size);
      const blob = file.slice(start, end);
      await axios.put(part.upload_url, blob, { timeout: 0 });
      if (onUploadProgress) {
        onUploadProgress(Math.round(((i + 1) * 100) / part_urls.length));
      }
    }
  }

  const createRes = await apiClient.post('/api/recipes', {
    recipe_id,
    recipe_name: recipeName.trim(),
    cook_name: cookName.trim(),
    language,
    visibility,
    video_s3_key,
  });

  return {
    ...createRes.data,
    job_id: createRes.data.recipe_id,
  };
}

/**
 * Poll backend for the current processing status of a recipe job.
 */
export async function getProcessingJobStatus(recipeId) {
  const response = await apiClient.get(
    `/api/recipes/${encodeURIComponent(recipeId)}/status`
  );
  return response.data;
}

/**
 * Fetch a structured recipe + authorized playback URL by ID.
 */
export async function getRecipeById(recipeId) {
  const response = await apiClient.get(`/api/recipes/${encodeURIComponent(recipeId)}`);
  return response.data;
}

/**
 * Update an existing owned recipe's content fields.
 */
export async function updateRecipe(recipeId, recipePayload) {
  const response = await apiClient.put(
    `/api/recipes/${encodeURIComponent(recipeId)}`,
    recipePayload
  );
  return response.data;
}

/**
 * Approve an owned recipe currently in 'review' status.
 */
export async function approveRecipe(recipeId) {
  const response = await apiClient.post(
    `/api/recipes/${encodeURIComponent(recipeId)}/approve`
  );
  return response.data;
}

/**
 * Toggle recipe visibility ('public' | 'private') as the owner.
 */
export async function updateRecipeVisibility(recipeId, visibility) {
  const response = await apiClient.patch(
    `/api/recipes/${encodeURIComponent(recipeId)}/visibility`,
    { visibility }
  );
  return response.data;
}

/**
 * Delete an owned recipe and its associated S3 recording & reviews.
 */
export async function deleteRecipe(recipeId) {
  await apiClient.delete(`/api/recipes/${encodeURIComponent(recipeId)}`);
}

/**
 * List the authenticated user's own recipes (including private).
 */
export async function listLibraryRecipes({
  search = '',
  language = 'all',
  visibility = 'all',
  limit = 20,
  offset = 0,
} = {}) {
  const params = { limit, offset };
  if (search.trim()) params.search = search.trim();
  if (language && language !== 'all') params.language = language;
  if (visibility && visibility !== 'all') params.visibility = visibility;

  const response = await apiClient.get('/api/recipes', { params });
  return response.data;
}

/**
 * Discover approved public recipes from all creators.
 */
export async function listPublicRecipes({
  search = '',
  language = 'all',
  limit = 12,
  offset = 0,
} = {}) {
  const params = { limit, offset };
  if (search.trim()) params.search = search.trim();
  if (language && language !== 'all') params.language = language;

  const response = await apiClient.get('/api/recipes/public', { params });
  return response.data;
}

/**
 * Recipe Reviews API
 */
export async function listRecipeReviews(recipeId) {
  const response = await apiClient.get(
    `/api/recipes/${encodeURIComponent(recipeId)}/reviews`
  );
  return response.data;
}

export async function createRecipeReview(recipeId, { rating, comment }) {
  const response = await apiClient.post(
    `/api/recipes/${encodeURIComponent(recipeId)}/reviews`,
    { rating, comment }
  );
  return response.data;
}

export async function updateRecipeReview(recipeId, reviewId, { rating, comment }) {
  const response = await apiClient.put(
    `/api/recipes/${encodeURIComponent(recipeId)}/reviews/${encodeURIComponent(reviewId)}`,
    { rating, comment }
  );
  return response.data;
}

export async function deleteRecipeReview(recipeId, reviewId) {
  await apiClient.delete(
    `/api/recipes/${encodeURIComponent(recipeId)}/reviews/${encodeURIComponent(reviewId)}`
  );
}

export { API_BASE_URL };
