import axios from "axios";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ||
  import.meta.env.VITE_API_URL?.replace(/\/api\/?$/, "") ||
  "http://localhost:8000"
).replace(/\/+$/, "");

const TOKEN_KEYS = {
  ACCESS: "medicare_access_token",
  REFRESH: "medicare_refresh_token",
  USER: "medicare_user",
};

let onUnauthorizedCallback = null;

export function registerUnauthorizedHandler(handler) {
  onUnauthorizedCallback = handler;
}

export function getStoredAccessToken() {
  return localStorage.getItem(TOKEN_KEYS.ACCESS);
}

export function getStoredRefreshToken() {
  return localStorage.getItem(TOKEN_KEYS.REFRESH);
}

export function setAuthStorage({ user, access_token, refresh_token }) {
  if (access_token) localStorage.setItem(TOKEN_KEYS.ACCESS, access_token);
  if (refresh_token) localStorage.setItem(TOKEN_KEYS.REFRESH, refresh_token);
  if (user) localStorage.setItem(TOKEN_KEYS.USER, JSON.stringify(user));
}

export function clearAuthStorage() {
  localStorage.removeItem(TOKEN_KEYS.ACCESS);
  localStorage.removeItem(TOKEN_KEYS.REFRESH);
  localStorage.removeItem(TOKEN_KEYS.USER);
}

const api = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
  },
});

api.interceptors.request.use(
  (config) => {
    const token = getStoredAccessToken();
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

let isRefreshing = false;
let failedQueue = [];

function processQueue(error, token = null) {
  failedQueue.forEach((promise) => {
    if (error) {
      promise.reject(error);
    } else {
      promise.resolve(token);
    }
  });
  failedQueue = [];
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const status = error.response?.status;
    const isAuthEndpoint =
      originalRequest?.url?.includes("/api/auth/login") ||
      originalRequest?.url?.includes("/api/auth/register") ||
      originalRequest?.url?.includes("/api/auth/refresh");

    if (status === 401 && !originalRequest._retry && !isAuthEndpoint) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        }).then((newToken) => {
          originalRequest.headers.Authorization = `Bearer ${newToken}`;
          return api(originalRequest);
        });
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const refreshToken = getStoredRefreshToken();
        const refreshResponse = await axios.post(
          `${API_BASE_URL}/api/auth/refresh`,
          refreshToken ? { refresh_token: refreshToken } : {},
          { withCredentials: true }
        );

        const { access_token, refresh_token: newRefreshToken } = refreshResponse.data;
        setAuthStorage({ access_token, refresh_token: newRefreshToken });
        api.defaults.headers.common.Authorization = `Bearer ${access_token}`;
        processQueue(null, access_token);

        originalRequest.headers.Authorization = `Bearer ${access_token}`;
        return api(originalRequest);
      } catch (refreshError) {
        processQueue(refreshError, null);
        // Log out only when the server rejected the refresh token, not when it was unreachable.
        if (refreshError?.response) {
          clearAuthStorage();
          if (onUnauthorizedCallback) {
            onUnauthorizedCallback();
          }
        }
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

export function extractErrorMessage(error, fallback = "Something went wrong. Please try again.") {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((item) => item.msg || JSON.stringify(item)).join(" ");
  }
  if (error?.code === "ECONNABORTED") return "The server is taking too long to respond. Please try again.";
  if (error?.message === "Network Error" || (error?.request && !error?.response)) {
    return "Can't reach the MediCare AI server. Please check your connection, or start the backend (port 8000) if you're running locally.";
  }
  return error?.message || fallback;
}

export default api;
