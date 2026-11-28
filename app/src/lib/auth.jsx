import { createContext, useContext, useEffect, useState, useCallback } from "react";
import { authApi, getAccessToken, setAccessToken } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(getAccessToken()));

  useEffect(() => {
    if (!getAccessToken()) { setLoading(false); return undefined; }
    let active = true;
    authApi.me().then((record) => { if (active) setUser(record); }).catch(() => { setAccessToken(""); if (active) setUser(null); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const login = useCallback(async (email, password) => {
    const result = await authApi.login(email, password);
    setAccessToken(result.access_token);
    setUser({ id: result.id, email: result.email, name: result.display_name, display_name: result.display_name });
    return result;
  }, []);

  const signup = useCallback(async ({ name, email, password }) => {
    const result = await authApi.signup({ name, email, password });
    setAccessToken(result.access_token);
    setUser({ id: result.id, email: result.email, name: result.display_name, display_name: result.display_name });
    return result;
  }, []);

  const logout = useCallback(() => { setAccessToken(""); setUser(null); }, []);
  return <AuthContext.Provider value={{ user, loading, login, signup, logout }}>{children}</AuthContext.Provider>;
}

export function useAuth() { return useContext(AuthContext); }
