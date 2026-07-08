// Reads backend URL from environment variables via Vite.
// Default to http://localhost:8000 if not defined.
const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

/**
 * Helper to handle fetch responses and throw detailed errors.
 */
async function handleResponse(response) {
  if (!response.ok) {
    let message = 'An error occurred';
    try {
      const errorData = await response.json();
      message = errorData.detail || message;
    } catch {
      // Non-JSON response or empty body
    }
    throw new Error(message);
  }
  if (response.status === 204) {
    return null;
  }
  return response.json();
}

export async function fetchUrls() {
  const response = await fetch(`${API_BASE_URL}/urls`);
  return handleResponse(response);
}

export async function addUrl(name, url) {
  const response = await fetch(`${API_BASE_URL}/urls`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ name, url }),
  });
  return handleResponse(response);
}

export async function deleteUrl(id) {
  const response = await fetch(`${API_BASE_URL}/urls/${id}`, {
    method: 'DELETE',
  });
  return handleResponse(response);
}

export async function fetchHistory(id) {
  const response = await fetch(`${API_BASE_URL}/urls/${id}/history`);
  return handleResponse(response);
}
