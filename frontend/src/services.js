import axios from "axios";
import React, { useEffect, useState } from "react";
export const api = axios.create({ baseURL: "/api/v1" });
api.interceptors.request.use((c) => {
  const token = sessionStorage.getItem("token");
  if (token) c.headers.Authorization = "Bearer " + token;
  return c;
});
export const Workspace = React.createContext({});
export const useWorkspace = () => React.useContext(Workspace);
export function errorText(e) {
  const d = e.response?.data?.detail;
  return typeof d === "string"
    ? d
    : Array.isArray(d)
      ? d.map((x) => x.loc.join(".") + " " + x.msg).join(" · ")
      : e.message;
}
export function useData(path, interval = 0) {
  const [state, set] = useState({ loading: true }),
    [revision, refresh] = React.useReducer((x) => x + 1, 0);
  useEffect(() => {
    let active = true,
      timer;
    set({ loading: true });
    if (!path) {
      set({ data: [] });
      return;
    }
    async function load() {
      try {
        const { data } = await api.get(path);
        if (active) set({ data });
      } catch (e) {
        if (active) set({ error: errorText(e) });
      } finally {
        if (active && interval) timer = setTimeout(load, interval);
      }
    }
    load();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [path, revision, interval]);
  return { ...state, refresh };
}
export async function download(path) {
  const { data, headers } = await api.get(path, { responseType: "blob" });
  const url = URL.createObjectURL(data);
  const a = document.createElement("a");
  a.href = url;
  a.download =
    headers["content-disposition"]?.match(/filename="([^"]+)"/)?.[1] ||
    "report.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export function fmt(n, d = 1) {
  return n == null
    ? "—"
    : Number(n).toLocaleString(undefined, { maximumFractionDigits: d });
}
