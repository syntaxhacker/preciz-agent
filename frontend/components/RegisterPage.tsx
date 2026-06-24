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
      background: "var(--background)",
      fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
    }}>
      <form onSubmit={handleSubmit} style={{
        background: "var(--sidebar)",
        padding: "44px 36px 36px",
        borderRadius: 16,
        width: 380,
        display: "flex", flexDirection: "column", gap: 22,
        border: "1px solid var(--sidebar-border)",
        boxShadow: "var(--shadow-card)",
        animation: "fade-up 0.3s cubic-bezier(0.22, 1, 0.36, 1) both",
      }}>
        <div style={{ textAlign: "center", marginBottom: 4 }}>
          <div style={{
            width: 48, height: 48, borderRadius: 14,
            background: "var(--secondary)",
            display: "flex", alignItems: "center", justifyContent: "center",
            margin: "0 auto 18px", fontSize: 22, fontWeight: 700,
            color: "var(--foreground)",
          }}>
            P
          </div>
          <h1 style={{
            margin: 0, fontSize: 24, fontWeight: 700,
            letterSpacing: "-0.025em",
            color: "var(--foreground)",
          }}>
            Create account
          </h1>
          <p style={{
            margin: "8px 0 0",
            color: "var(--muted-foreground)",
            fontSize: 14, fontWeight: 400,
          }}>
            Get started with Preciz
          </p>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <label style={{
            fontSize: 11, fontWeight: 500,
            color: "var(--muted-foreground)",
            textTransform: "uppercase",
            letterSpacing: "0.06em",
          }}>
            Username
          </label>
          <input
            value={username}
            onChange={e => setUsername(e.target.value)}
            placeholder="Choose a username"
            required
            style={{
              padding: "11px 13px", borderRadius: 10,
              border: "1px solid var(--border)",
              background: "var(--background)",
              color: "var(--foreground)",
              fontSize: 14, outline: "none",
              transition: "border-color 0.15s, box-shadow 0.15s",
            }}
            onFocus={e => {
              e.target.style.borderColor = "var(--ring)";
              e.target.style.boxShadow = "0 0 0 3px oklch(0.55 0.12 250 / 0.15)";
            }}
            onBlur={e => {
              e.target.style.borderColor = "var(--border)";
              e.target.style.boxShadow = "none";
            }}
          />
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <label style={{
            fontSize: 11, fontWeight: 500,
            color: "var(--muted-foreground)",
            textTransform: "uppercase",
            letterSpacing: "0.06em",
          }}>
            Password
          </label>
          <input
            type="password"
            value={password}
            onChange={e => setPassword(e.target.value)}
            placeholder="Create a password"
            required
            style={{
              padding: "11px 13px", borderRadius: 10,
              border: "1px solid var(--border)",
              background: "var(--background)",
              color: "var(--foreground)",
              fontSize: 14, outline: "none",
              transition: "border-color 0.15s, box-shadow 0.15s",
            }}
            onFocus={e => {
              e.target.style.borderColor = "var(--ring)";
              e.target.style.boxShadow = "0 0 0 3px oklch(0.55 0.12 250 / 0.15)";
            }}
            onBlur={e => {
              e.target.style.borderColor = "var(--border)";
              e.target.style.boxShadow = "none";
            }}
          />
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <label style={{
            fontSize: 11, fontWeight: 500,
            color: "var(--muted-foreground)",
            textTransform: "uppercase",
            letterSpacing: "0.06em",
          }}>
            Confirm Password
          </label>
          <input
            type="password"
            value={confirmPassword}
            onChange={e => setConfirmPassword(e.target.value)}
            placeholder="Confirm your password"
            required
            style={{
              padding: "11px 13px", borderRadius: 10,
              border: "1px solid var(--border)",
              background: "var(--background)",
              color: "var(--foreground)",
              fontSize: 14, outline: "none",
              transition: "border-color 0.15s, box-shadow 0.15s",
            }}
            onFocus={e => {
              e.target.style.borderColor = "var(--ring)";
              e.target.style.boxShadow = "0 0 0 3px oklch(0.55 0.12 250 / 0.15)";
            }}
            onBlur={e => {
              e.target.style.borderColor = "var(--border)";
              e.target.style.boxShadow = "none";
            }}
          />
        </div>

        {error && (
          <p style={{
            color: "var(--destructive)",
            fontSize: 13, margin: 0,
            padding: "10px 12px",
            background: "oklch(0.7 0.15 25 / 0.1)",
            borderRadius: 8,
            border: "1px solid oklch(0.7 0.15 25 / 0.2)",
          }}>
            {error}
          </p>
        )}

        <button type="submit" disabled={loading} style={{
          padding: "12px 0", borderRadius: 10, border: "none",
          cursor: loading ? "not-allowed" : "pointer",
          background: loading ? "var(--secondary)" : "#3b82f6",
          color: "#fff", fontWeight: 600, fontSize: 14,
          transition: "background 0.15s, transform 0.1s",
          marginTop: 4,
        }}
          onMouseEnter={e => {
            if (!loading) (e.target as HTMLButtonElement).style.background = "#2563eb";
          }}
          onMouseLeave={e => {
            if (!loading) (e.target as HTMLButtonElement).style.background = "#3b82f6";
          }}
          onMouseDown={e => {
            if (!loading) (e.target as HTMLButtonElement).style.background = "#1d4ed8";
          }}
          onMouseUp={e => {
            if (!loading) (e.target as HTMLButtonElement).style.background = "#2563eb";
          }}
        >
          {loading ? "Creating account..." : "Create account"}
        </button>

        <div style={{ textAlign: "center", marginTop: 2 }}>
          <button type="button" onClick={onSwitchToLogin} style={{
            background: "none", border: "none",
            color: "var(--muted-foreground)",
            cursor: "pointer",
            fontSize: 13, padding: 0,
          }}>
            Already have an account?{" "}
            <span style={{ color: "#3b82f6", fontWeight: 500 }}>Sign in</span>
          </button>
        </div>
      </form>
    </div>
  );
}
