import { createContext, useCallback, useContext, useEffect, useState } from "react";
import api, {
  clearAuthStorage,
  extractErrorMessage,
  getStoredAccessToken,
  registerUnauthorizedHandler,
  setAuthStorage,
} from "../services/api";
import { useToast } from "./ToastContext";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const { showToast } = useToast();
  const [user, setUser] = useState(() => {
    try {
      const raw = localStorage.getItem("medicare_user");
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(true);

  const logout = useCallback(
    async (silent = false) => {
      try {
        await api.post("/api/auth/logout");
      } catch {
        // Ignore network errors during logout cleanup
      }
      clearAuthStorage();
      setUser(null);
      if (!silent) {
        showToast("You have been logged out.", "info");
      }
    },
    [showToast]
  );

  useEffect(() => {
    registerUnauthorizedHandler(() => {
      clearAuthStorage();
      setUser(null);
      showToast("Session expired. Please log in again.", "error");
    });
  }, [showToast]);

  useEffect(() => {
    async function verifySession() {
      const token = getStoredAccessToken();
      if (!token) {
        setLoading(false);
        return;
      }
      try {
        const res = await api.get("/api/auth/me");
        setUser(res.data);
        localStorage.setItem("medicare_user", JSON.stringify(res.data));
      } catch (err) {
        // Only a real auth failure ends the session. If the server is unreachable or erroring,
        // keep the cached user so a backend restart or flaky network doesn't log people out.
        const status = err?.response?.status;
        if (status === 401 || status === 403) {
          clearAuthStorage();
          setUser(null);
        } else {
          try {
            const cached = JSON.parse(localStorage.getItem("medicare_user"));
            if (cached) setUser(cached);
          } catch {
            /* ignore malformed cache */
          }
        }
      } finally {
        setLoading(false);
      }
    }
    verifySession();
  }, []);

  const login = useCallback(async (email, password) => {
    const res = await api.post("/api/auth/login", { email, password });
    setAuthStorage(res.data);
    setUser(res.data.user);
    return res.data.user;
  }, []);

  const register = useCallback(async (payload) => {
    const res = await api.post("/api/auth/register", payload);
    setAuthStorage(res.data);
    setUser(res.data.user);
    return res.data.user;
  }, []);

  const updateProfile = useCallback(async (payload) => {
    try {
      const res = await api.put("/api/auth/me", payload);
      setUser(res.data);
      localStorage.setItem("medicare_user", JSON.stringify(res.data));
      return res.data;
    } catch (err) {
      throw new Error(extractErrorMessage(err, "Failed to update profile."));
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        isAuthenticated: Boolean(user),
        login,
        register,
        logout,
        updateProfile,
        setUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return ctx;
}
