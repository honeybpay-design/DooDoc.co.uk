import { createContext, useContext, useEffect, useState, useCallback } from "react";
import { pb } from "./pb";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(pb.authStore.isValid ? pb.authStore.record : null);

  useEffect(() => {
    const off = pb.authStore.onChange(() => {
      setUser(pb.authStore.isValid ? pb.authStore.record : null);
    });
    if (pb.authStore.isValid) {
      pb.collection("members").authRefresh({ requestKey: null }).catch(() => pb.authStore.clear());
    }
    return off;
  }, []);

  const login = useCallback((email, password) => pb.collection("members").authWithPassword(email, password, { requestKey: null }), []);
  const signup = useCallback(async ({ name, email, password }) => {
    await pb.collection("members").create({ name, email, password, passwordConfirm: password }, { requestKey: null });
    return pb.collection("members").authWithPassword(email, password, { requestKey: null });
  }, []);
  const logout = useCallback(() => pb.authStore.clear(), []);

  return <AuthContext.Provider value={{ user, login, signup, logout }}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
