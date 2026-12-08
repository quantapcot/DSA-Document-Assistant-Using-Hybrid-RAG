import { createContext, useContext, useEffect, useState, useSyncExternalStore, type ReactNode } from "react";
import { AuthStore } from "./store";

const AuthContext = createContext<AuthStore | null>(null);

export function AuthProvider({ children, store }: { children: ReactNode; store?: AuthStore }) {
  const [auth] = useState(() => store ?? new AuthStore());
  useEffect(() => auth.connect(), [auth]);
  return <AuthContext.Provider value={auth}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const auth = useContext(AuthContext);
  if (!auth) throw new Error("AuthProvider is required");
  const state = useSyncExternalStore(auth.subscribe, auth.getSnapshot);
  return { ...state, auth };
}
