import axios from 'axios';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '') || 'http://localhost:8000';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    Accept: 'application/json',
  },
});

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
    if (typeof data?.message === 'string') return data.message;
    return `Server returned an error (${error.response.status}).`;
  }
  if (error?.request) {
    return `Unable to reach the Andaaz Se server at ${API_BASE_URL}. Please ensure the backend is running.`;
  }
  return error?.message || 'An unexpected error occurred.';
}

/**
 * Upload a cooking video/audio recording to FastAPI to start recipe extraction.
 * Expected response: { job_id: string, video_url?: string, status?: string }
 */
export async function uploadCookingRecording(
  { file, recipeName, cookName, language },
  onUploadProgress
) {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('recipe_name', recipeName.trim());
  formData.append('cook_name', cookName.trim());
  formData.append('language', language);

  const response = await apiClient.post('/api/recipes/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 0, // Allow large video uploads without premature client timeout
    onUploadProgress: (progressEvent) => {
      if (!onUploadProgress || !progressEvent.total) return;
      const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
      onUploadProgress(percent);
    },
  });

  return response.data;
}

/**
 * Poll backend for the current processing job status.
 * Expected response:
 * {
 *   job_id: string,
 *   stage: 'uploading' | 'transcribing' | 'understanding_visuals' | 'generating_recipe' | 'completed' | 'failed',
 *   progress?: number,
 *   message?: string,
 *   recipe_id?: string,
 *   video_url?: string,
 *   recipe_name?: string,
 *   cook_name?: string,
 *   error?: string
 * }
 */
export async function getProcessingJobStatus(jobId) {
  const response = await apiClient.get(`/api/jobs/${encodeURIComponent(jobId)}`);
  return response.data;
}

/**
 * Fetch a structured recipe by ID.
 */
export async function getRecipeById(recipeId) {
  const response = await apiClient.get(`/api/recipes/${encodeURIComponent(recipeId)}`);
  return response.data;
}

/**
 * Update an existing recipe's fields.
 */
export async function updateRecipe(recipeId, recipePayload) {
  const response = await apiClient.put(
    `/api/recipes/${encodeURIComponent(recipeId)}`,
    recipePayload
  );
  return response.data;
}

/**
 * Save / bookmark a recipe into the family library.
 */
export async function saveRecipeToLibrary(recipeId, recipePayload) {
  const response = await apiClient.post(
    `/api/recipes/${encodeURIComponent(recipeId)}/save`,
    recipePayload
  );
  return response.data;
}

/**
 * List saved recipes from the family library with optional search & language filters.
 */
export async function listLibraryRecipes({ search = '', language = 'all' } = {}) {
  const params = {};
  if (search.trim()) params.search = search.trim();
  if (language && language !== 'all') params.language = language;

  const response = await apiClient.get('/api/recipes', { params });
  return response.data;
}

export { API_BASE_URL };
