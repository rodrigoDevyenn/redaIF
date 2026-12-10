// Cliente HTTP da API RedaIF. Ajuste a URL se o backend estiver em outro endereço.
const API_BASE = "http://127.0.0.1:8000";

const Api = {
  token: () => localStorage.getItem("redaif_token"),
  headers(json = true) {
    const h = {};
    if (json) h["Content-Type"] = "application/json";
    const token = this.token();
    if (token) h.Authorization = `Bearer ${token}`;
    return h;
  },
  async request(path, options = {}) {
    const response = await fetch(`${API_BASE}${path}`, options);
    if (response.status === 204) return null;
    const type = response.headers.get("content-type") || "";
    const data = type.includes("application/json") ? await response.json() : await response.blob();
    if (!response.ok) {
      const message = data && data.detail ? data.detail : `Erro HTTP ${response.status}`;
      throw new Error(message);
    }
    return data;
  },
  get(path) { return this.request(path, { headers: this.headers(false) }); },
  post(path, body) {
    return this.request(path, { method: "POST", headers: this.headers(), body: JSON.stringify(body) });
  },
  patch(path, body) {
    return this.request(path, { method: "PATCH", headers: this.headers(), body: JSON.stringify(body) });
  },
  async login(email, senha) {
    const body = new URLSearchParams({ username: email, password: senha });
    return this.request("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body
    });
  },
  async upload(path, formData) {
    return this.request(path, { method: "POST", headers: this.headers(false), body: formData });
  },
  async download(path, filename) {
    const response = await fetch(`${API_BASE}${path}`, { headers: this.headers(false) });
    if (!response.ok) {
      let message = `Erro HTTP ${response.status}`;
      try { message = (await response.json()).detail || message; } catch {}
      throw new Error(message);
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = filename; a.click();
    URL.revokeObjectURL(url);
  }
};
