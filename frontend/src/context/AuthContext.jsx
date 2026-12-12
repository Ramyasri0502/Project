import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, setCsrfToken } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [expiresAt, setExpiresAt] = useState(null);
  const [loading, setLoading] = useState(true);

  const refreshSession = useCallback(async () => {
    try {
      const data = await apiFetch("/api/auth/me");
      setUser(data.user);
      setExpiresAt(data.expires_at);
      setCsrfToken(data.csrf_token);
    } catch {
      setUser(null);
      setExpiresAt(null);
      setCsrfToken("");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshSession();
  }, [refreshSession]);

  const login = async (email, password) => {
    const data = await apiFetch("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setUser(data.user);
    setExpiresAt(data.expires_at);
    setCsrfToken(data.csrf_token);
    return data.user;
  };

  const register = async (fullName, email, password) => {
    const data = await apiFetch("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ full_name: fullName, email, password }),
    });
    setUser(data.user);
    setExpiresAt(data.expires_at);
    setCsrfToken(data.csrf_token);
    return data.user;
  };

  const logout = async () => {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } finally {
      setUser(null);
      setExpiresAt(null);
      setCsrfToken("");
    }
  };

  return (
    <AuthContext.Provider
      value={{ user, expiresAt, loading, login, register, logout, refreshSession }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
