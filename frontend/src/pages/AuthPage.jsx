import { useState } from "react";
import { useAuth } from "../AuthContext";
import { Btn, Card, ErrorBox } from "../components/ui";

export default function AuthPage() {
  const { login, register } = useAuth();
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));

  async function submit(event) {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      if (mode === "login") await login(form.email, form.password);
      else await register(form.name, form.email, form.password);
      window.location.href = "/dashboard";
    } catch (error) {
      setError(error.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-wrap">
      <Card className="login-card">
        <div className="brand" style={{ marginBottom: 18 }}>
          <img className="brand-logo" src="/stratiq-logo.png" alt="STRATIQ" />
          <span>
            STRATIQ
            <div className="tiny muted">
              Think Beyond Data.
              <br />
              AI-Powered Business Decision Intelligence Platform
            </div>
          </span>
        </div>
        <h1 style={{ fontSize: 24, marginBottom: 6 }}>
          {mode === "login" ? "Welcome back" : "Create your workspace"}
        </h1>
        <p className="muted small" style={{ marginBottom: 18 }}>
          {mode === "login"
            ? "Sign in to your STRATIQ workspace."
            : "Upload a business dataset and turn it into decisions with STRATIQ."}
        </p>
        <ErrorBox message={error} />
        <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          {mode === "register" && (
            <div>
              <label htmlFor="name">Name</label>
              <input id="name" value={form.name} onChange={update("name")} required minLength={2} />
            </div>
          )}
          <div>
            <label htmlFor="email">Email</label>
            <input id="email" type="email" value={form.email} onChange={update("email")} required />
          </div>
          <div>
            <label htmlFor="password">Password</label>
            <input id="password" type="password" value={form.password} onChange={update("password")} required minLength={8} />
          </div>
          <Btn className="primary" type="submit" disabled={loading} style={{ marginTop: 6 }}>
            {loading ? "Working..." : mode === "login" ? "Sign in" : "Create account"}
          </Btn>
        </form>
        <p className="small muted" style={{ marginTop: 16 }}>
          {mode === "login" ? "No account yet? " : "Already registered? "}
          <button
            className="small link-action"
            style={{ background: "none", border: "none", padding: 0 }}
            onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}
          >
            {mode === "login" ? "Create one" : "Sign in"}
          </button>
        </p>
      </Card>
    </div>
  );
}
