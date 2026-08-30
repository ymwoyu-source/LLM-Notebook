import { create } from "zustand";
import { api, clearToken, getToken, setToken } from "@/api/client";
import type { PublicSiteInfo } from "@/api/types";

export interface User {
  id: number;
  username: string;
  display_name: string;
  avatar_url: string;
  bio: string;
}

interface AuthState {
  token: string | null;
  user: User | null;
  siteInfo: PublicSiteInfo | null;
  ready: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  restore: () => Promise<void>;
  loadSiteInfo: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  token: getToken(),
  user: null,
  siteInfo: null,
  ready: false,

  async login(username, password) {
    const data = await api.post<{ access_token: string; user: User }>("/auth/login", {
      username,
      password,
    });
    setToken(data.access_token);
    set({ token: data.access_token, user: data.user });
    await get().loadSiteInfo();
  },

  logout() {
    clearToken();
    set({ token: null, user: null });
  },

  async restore() {
    const token = getToken();
    if (!token) {
      set({ ready: true });
      await get().loadSiteInfo();
      return;
    }
    try {
      const user = await api.get<User>("/auth/me");
      set({ user });
    } catch {
      clearToken();
      set({ token: null });
    }
    set({ ready: true });
    await get().loadSiteInfo();
  },

  async loadSiteInfo() {
    try {
      const info = await api.get<PublicSiteInfo>("/site-info");
      set({ siteInfo: info });
    } catch {
      /* ignore */
    }
  },
}));
