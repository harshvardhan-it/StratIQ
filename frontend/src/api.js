import { useEffect, useRef, useState } from "react";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export function getToken() {
  return localStorage.getItem("neurosync_token");
}

export function setToken(token) {
  if (token) localStorage.setItem("neurosync_token", token);
  else localStorage.removeItem("neurosync_token");
}

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body && !(options.body instanceof FormData)) headers["Content-Type"] = "application/json";
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const response = await fetch(`${API_URL}${path}`, { ...options, headers });
  if (response.status === 401) {
    setToken(null);
    window.location.href = "/auth";
    throw new Error("Unauthorized");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = data?.error?.message || data?.detail || "Request failed";
    throw new Error(message);
  }
  return data;
}

export const api = {
  register: (body) => request("/auth/register", { method: "POST", body: JSON.stringify(body) }),
  login: (body) => request("/auth/login", { method: "POST", body: JSON.stringify(body) }),
  me: () => request("/auth/me"),
  datasets: () => request("/datasets/"),
  upload: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/datasets/upload", { method: "POST", body: form });
  },
  dataset: (id) => request(`/datasets/${id}`),
  dashboard: (id) => request(`/datasets/${id}/dashboard`),
  evaluate: (id, strategies) =>
    request(`/datasets/${id}/decisions/evaluate`, { method: "POST", body: JSON.stringify({ dataset_id: id, strategies }) }),
  createDecision: (id, payload) => request(`/datasets/${id}/decisions`, { method: "POST", body: JSON.stringify(payload) }),
  decisions: (id) => request(`/datasets/${id}/decisions`),
  approve: (id, rationale = "") => request(`/decisions/${id}/approve`, { method: "POST", body: JSON.stringify({ rationale }) }),
  reject: (id, rationale = "") => request(`/decisions/${id}/reject`, { method: "POST", body: JSON.stringify({ rationale }) }),
  outcome: (id, actuals) => request(`/decisions/${id}/outcome`, { method: "POST", body: JSON.stringify({ actuals }) }),
  scenarios: (id, strategies) =>
    request(`/datasets/${id}/scenarios`, { method: "POST", body: JSON.stringify({ dataset_id: id, strategies }) }),
  scenarioList: (id) => request(`/datasets/${id}/scenarios`),
  chat: (message, datasetId) => request("/ai/chat", { method: "POST", body: JSON.stringify({ message, dataset_id: datasetId }) }),
  chatHistory: (id) => request(`/ai/history/${id}`),
  clearChat: (id) => request(`/ai/history/${id}`, { method: "DELETE" }),
  pdf: (id) => `${API_URL}/datasets/${id}/reports/executive/pdf`,
  downloadPdf: async (id) => {
    const token = getToken();
    const response = await fetch(`${API_URL}/datasets/${id}/reports/executive/pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!response.ok) {
      let message = "Download failed";
      try {
        const data = await response.json();
        message = data?.error?.message || data?.detail || message;
      } catch {
        // keep the default message
      }
      throw new Error(message);
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `stratiq-executive-${id}.pdf`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },
};

export function useNow() {
  const [now, setNow] = useState(new Date());
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 60_000);
    return () => clearInterval(timer);
  }, []);
  return now;
}

export function usePrevious(value) {
  const ref = useRef(value);
  useEffect(() => {
    ref.current = value;
  }, [value]);
  return ref.current;
}
