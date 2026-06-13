import { useState, type FormEvent } from "react";
import { registerAPI, setToken } from "../lib/api";

type Props = {
  onLogin: (token: string, username: string, role: string) => void;
  onSwitchToLogin: () => void;
};

export default function RegisterPage({ onLogin, onSwitchToLogin }: Props) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    if (password !== confirmPassword) {
      setError("Passwords do not match");
      return;
    }
    setLoading(true);
    try {
      const res = await registerAPI(username, password);
      setToken(res.token);
      onLogin(res.token, res.username, res.role);
    } catch (err: any) {
      setError(err.message || "Registration failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{
      display: "flex", alignItems: "center", justifyContent: "center",
      minHeight: "100vh",
      background: "var(--background, #0f0f0f)",
      fontFamily: "sans-serif",
    }}>
      <form onSubmit={handleSubmit} style={{
        background: "var(--sidebar-bg, #1a1a1a)", padding: "40px 36px", borderRadius: 12,
        width: 360, display: "flex", flexDirection: "column", gap: 20,
        border: "1px solid var(--border, #2a2a2a)",
      }}>
        <div style={{ textAlign: "center", marginBottom: 4 }}>
          <div style={{
            width: 44, height: 44, borderRadius: 12,
            background: "var(--foreground, #e0e0e0)",
            display: "flex", alignItems: "center", justifyContent: "center",
            margin: "0 auto 16px", fontSize: 20, fontWeight: 700, color: "var(--background, #0f0f0f)",
          }}>
            P
          </div>
          <h1 style={{ margin: 0, fontSize: 22, fontWeight: 600, letterSpacing: "-0.02em", color: "var(--foreground, #e0e0e0)" }}>
            Create account
          </h1>
          <p style={{ margin: "6px 0 0", color: "var(--muted, #888)", fontSize: 14, fontWeight: 400 }}>
            Get started with Preciz
          </p>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <label style={{ fontSize: 12, fontWeight: 500, color: "var(--muted, #888)", textTransform: "uppercase", letterSpacing: "0.05em" }}>
            Username
          </label>
          <input
            value={username} onChange={e => setUsername(e.target.value)}
            placeholder="Choose a username" required
            style={{
              padding: "11px 13px", borderRadius: 8, border: "1px solid #555",
              background: "#222", color: "inherit", fontSize: 14, outline: "none",
            }}
            onFocus={e => { e.target.style.borderColor = "#888"; }}
            onBlur={e => { e.target.style.borderColor = "#555"; }}
          />
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <label style={{ fontSize: 12, fontWeight: 500, color: "var(--muted, #888)", textTransform: "uppercase", letterSpacing: "0.05em" }}>
            Password
          </label>
          <input
            type="password" value={password} onChange={e => setPassword(e.target.value)}
            placeholder="Create a password" required
            style={{
              padding: "11px 13px", borderRadius: 8, border: "1px solid #555",
              background: "#222", color: "inherit", fontSize: 14, outline: "none",
            }}
            onFocus={e => { e.target.style.borderColor = "#888"; }}
            onBlur={e => { e.target.style.borderColor = "#555"; }}
          />
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <label style={{ fontSize: 12, fontWeight: 500, color: "var(--muted, #888)", textTransform: "uppercase", letterSpacing: "0.05em" }}>
            Confirm Password
          </label>
          <input
            type="password" value={confirmPassword} onChange={e => setConfirmPassword(e.target.value)}
            placeholder="Confirm your password" required
            style={{
              padding: "11px 13px", borderRadius: 8, border: "1px solid #555",
              background: "#222", color: "inherit", fontSize: 14, outline: "none",
            }}
            onFocus={e => { e.target.style.borderColor = "#888"; }}
            onBlur={e => { e.target.style.borderColor = "#555"; }}
          />
        </div>

        {error && <p style={{ color: "var(--destructive, #e5484d)", fontSize: 13, margin: 0 }}>{error}</p>}

        <button type="submit" disabled={loading} style={{
          padding: "11px 0", borderRadius: 8, border: "none",
          cursor: loading ? "not-allowed" : "pointer",
          background: loading ? "#555" : "var(--accent, #3b82f6)",
          color: "#fff", fontWeight: 600, fontSize: 14,
        }}>
          {loading ? "Creating account..." : "Create account"}
        </button>

        <div style={{ textAlign: "center", marginTop: 4 }}>
          <button type="button" onClick={onSwitchToLogin} style={{
            background: "none", border: "none", color: "var(--muted, #888)", cursor: "pointer",
            fontSize: 13, padding: 0, textDecoration: "none",
          }}>
            Already have an account? <span style={{ color: "var(--accent, #3b82f6)" }}>Sign in</span>
          </button>
        </div>
      </form>
    </div>
  );
}
