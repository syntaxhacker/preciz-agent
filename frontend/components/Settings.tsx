"use client";

import { useEffect, useState, useCallback } from "react";
import {
  getRedditStatus, saveRedditCredentials, disconnectReddit, getUserId,
  getIndmoneyStatus, saveIndmoneyToken, disconnectIndmoney,
  getUpstoxStatus,
} from "@/lib/api";

export default function Settings() {
  const [redditConnected, setRedditConnected] = useState(false);
  const [loading, setLoading] = useState(true);
  const [indmoneyConnected, setIndmoneyConnected] = useState(false);
  const [indmoneyValid, setIndmoneyValid] = useState(false);
  const [indmoneyMsg, setIndmoneyMsg] = useState("");
  const [indmoneyLoading, setIndmoneyLoading] = useState(true);
  const [indmoneySaving, setIndmoneySaving] = useState(false);
  const [indmoneyToken, setIndmoneyToken] = useState("");
  const [indmoneyError, setIndmoneyError] = useState<string | null>(null);
  const [upstoxConnected, setUpstoxConnected] = useState(false);
  const [upstoxLoading, setUpstoxLoading] = useState(true);
  const [upstoxAuthUrl, setUpstoxAuthUrl] = useState("");
  const [upstoxCode, setUpstoxCode] = useState("");
  const [upstoxSaving, setUpstoxSaving] = useState(false);
  const [upstoxError, setUpstoxError] = useState<string | null>(null);

  const [saving, setSaving] = useState(false);
  const [disconnecting, setDisconnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [clientId, setClientId] = useState("");
  const [clientSecret, setClientSecret] = useState("");

  const userId = getUserId();

  const checkRedditStatus = useCallback(async () => {
    try {
      const status = await getRedditStatus(userId);
      setRedditConnected(status.connected);
      setError(null);
    } catch {
      setRedditConnected(false);
    }
    setLoading(false);
  }, [userId]);

  useEffect(() => {
    checkRedditStatus();
  }, [checkRedditStatus]);

  const checkIndmoneyStatus = useCallback(async () => {
    try {
      const s = await getIndmoneyStatus(userId);
      setIndmoneyConnected(s.connected);
      setIndmoneyValid(s.valid ?? false);
      setIndmoneyMsg(s.message ?? "");
    } catch {
      setIndmoneyConnected(false);
      setIndmoneyValid(false);
      setIndmoneyMsg("");
    }
    setIndmoneyLoading(false);
  }, [userId]);

  useEffect(() => {
    checkIndmoneyStatus();
  }, [checkIndmoneyStatus]);

  const handleSave = async () => {
    if (!clientId.trim() || !clientSecret.trim()) {
      setError("Both Client ID and Client Secret are required");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await saveRedditCredentials(userId, clientId.trim(), clientSecret.trim());
      setRedditConnected(true);
      setClientId("");
      setClientSecret("");
    } catch (e: any) {
      setError(e.message || "Failed to save credentials");
    }
    setSaving(false);
  };

  const handleIndmoneySave = async () => {
    if (!indmoneyToken.trim()) {
      setIndmoneyError("Access token is required");
      return;
    }
    setIndmoneySaving(true);
    setIndmoneyError(null);
    try {
      await saveIndmoneyToken(userId, indmoneyToken.trim());
      setIndmoneyToken("");
      await checkIndmoneyStatus();
    } catch (e: any) {
      setIndmoneyError(e.message || "Failed to save token");
    }
    setIndmoneySaving(false);
  };

  const handleIndmoneyDisconnect = async () => {
    try {
      await disconnectIndmoney(userId);
      setIndmoneyConnected(false);
      setIndmoneyValid(false);
      setIndmoneyMsg("");
    } catch {}
  };

  const checkUpstoxStatus = useCallback(async () => {
    try {
      const s = await getUpstoxStatus();
      setUpstoxConnected(s.connected);
      setUpstoxError(null);
    } catch {
      setUpstoxConnected(false);
    }
    setUpstoxLoading(false);
  }, []);

  useEffect(() => {
    checkUpstoxStatus();
  }, [checkUpstoxStatus]);

  const [upstoxPolling, setUpstoxPolling] = useState(false);

  const handleUpstoxAuthorize = async () => {
    setUpstoxError(null);
    setUpstoxPolling(true);
    try {
      const res = await fetch("/api/upstox/auth/login");
      const data = await res.json();
      if (data.auth_url) {
        setUpstoxAuthUrl(data.auth_url);
        window.open(data.auth_url, "_blank", "noopener,noreferrer");
      } else {
        setUpstoxError(data.detail || "Failed to get auth URL");
        setUpstoxPolling(false);
        return;
      }
    } catch (e: any) {
      setUpstoxError(e.message || "Failed to start authorization");
      setUpstoxPolling(false);
      return;
    }

    // One-time poll for callback code (no interval)
    try {
      const res = await fetch("/api/upstox/auth/callback-poll");
      const data = await res.json();
      if (data.code) {
        const cbRes = await fetch(`/api/upstox/auth/callback?code=${encodeURIComponent(data.code)}`, {
          method: "POST",
        });
        const cbData = await cbRes.json();
        if (cbData.connected) {
          setUpstoxConnected(true);
          setUpstoxAuthUrl("");
          setUpstoxPolling(false);
        } else {
          setUpstoxError(cbData.detail || "Authentication failed");
          setUpstoxPolling(false);
        }
      } else {
        setUpstoxPolling(false);
      }
    } catch (e: any) {
      setUpstoxError(e.message || "Failed to poll for callback");
      setUpstoxPolling(false);
    }
  };

  const handleUpstoxComplete = async () => {
    if (!upstoxCode.trim()) {
      setUpstoxError("Authorization code is required");
      return;
    }
    setUpstoxSaving(true);
    setUpstoxError(null);
    try {
      const res = await fetch(`/api/upstox/auth/callback?code=${encodeURIComponent(upstoxCode.trim())}`, {
        method: "POST",
      });
      const data = await res.json();
      if (data.connected) {
        setUpstoxConnected(true);
        setUpstoxCode("");
        setUpstoxAuthUrl("");
      } else {
        setUpstoxError(data.detail || "Authentication failed");
      }
    } catch (e: any) {
      setUpstoxError(e.message || "Failed to complete authentication");
    }
    setUpstoxSaving(false);
  };

  const handleUpstoxDisconnect = async () => {
    try {
      await fetch("/api/upstox/auth/disconnect", { method: "POST" });
      setUpstoxConnected(false);
      setUpstoxAuthUrl("");
      setUpstoxCode("");
      setUpstoxPolling(false);
    } catch {}
  };

  const handleDisconnect = async () => {
    setDisconnecting(true);
    try {
      await disconnectReddit(userId);
      setRedditConnected(false);
    } catch {}
    setDisconnecting(false);
  };

  return (
    <div style={{ padding: "1.5rem 2rem", maxWidth: "40rem", overflowY: "auto", height: "100%" }}>
      <h2 style={{ fontSize: "1.1rem", fontWeight: 600, margin: "0 0 1.5rem", color: "var(--foreground)" }}>
        Settings
      </h2>

      <section>
        <h3 style={{
          fontSize: "0.78rem", fontWeight: 600, textTransform: "uppercase",
          letterSpacing: "0.05em", color: "var(--muted-foreground)", margin: "0 0 1rem",
        }}>
          Reddit API Credentials
        </h3>

        <div style={{
          background: "var(--sidebar)", border: "1px solid var(--border)",
          borderRadius: "var(--radius)", padding: "1rem",
        }}>
          {loading ? (
            <span style={{ fontSize: "0.78rem", color: "var(--muted-foreground)" }}>Checking...</span>
          ) : redditConnected ? (
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.5rem" }}>
                <span style={{ width: 8, height: 8, borderRadius: "50%", background: "oklch(0.7 0.15 145)", display: "inline-block" }} />
                <span style={{ fontSize: "0.85rem", color: "var(--foreground)", fontWeight: 500 }}>
                  Reddit API connected
                </span>
              </div>
              <div style={{ fontSize: "0.72rem", color: "var(--muted-foreground)", marginBottom: "0.75rem" }}>
                Your credentials are stored locally. The agent will use your Reddit API access for all searches.
              </div>
              <button
                onClick={handleDisconnect}
                disabled={disconnecting}
                style={{
                  padding: "0.35rem 0.75rem", borderRadius: "var(--radius)",
                  border: "1px solid var(--border)", background: "transparent",
                  color: "var(--destructive)", cursor: disconnecting ? "not-allowed" : "pointer",
                  fontSize: "0.75rem", fontWeight: 500,
                }}
                onMouseEnter={(e) => { if (!disconnecting) e.currentTarget.style.background = "oklch(0.7 0.15 25 / 0.1)"; }}
                onMouseLeave={(e) => { e.currentTarget.style.background = "transparent"; }}
              >
                {disconnecting ? "Removing..." : "Remove credentials"}
              </button>
            </div>
          ) : (
            <div>
              <div style={{ fontSize: "0.82rem", color: "var(--foreground)", fontWeight: 500, marginBottom: "0.3rem" }}>
                Enter your Reddit API credentials
              </div>
              <div style={{ fontSize: "0.72rem", color: "var(--muted-foreground)", marginBottom: "0.75rem" }}>
                Create a <strong>script</strong> app at{" "}
                <a href="https://www.reddit.com/prefs/apps" target="_blank" rel="noreferrer"
                   style={{ color: "#5b9aff" }}>reddit.com/prefs/apps</a>{" "}
                and paste the credentials below.
              </div>

              <label style={{ fontSize: "0.72rem", color: "var(--muted-foreground)", display: "block", marginBottom: "0.25rem" }}>
                Client ID
              </label>
              <input
                type="text"
                value={clientId}
                onChange={(e) => setClientId(e.target.value)}
                placeholder="e.g. abc123DEF..."
                style={{
                  width: "100%", padding: "0.4rem 0.5rem", marginBottom: "0.6rem",
                  borderRadius: "var(--radius)", border: "1px solid var(--border)",
                  background: "var(--background)", color: "var(--foreground)",
                  fontSize: "0.78rem", outline: "none", boxSizing: "border-box", fontFamily: "monospace",
                }}
              />

              <label style={{ fontSize: "0.72rem", color: "var(--muted-foreground)", display: "block", marginBottom: "0.25rem" }}>
                Client Secret
              </label>
              <input
                type="password"
                value={clientSecret}
                onChange={(e) => setClientSecret(e.target.value)}
                placeholder="e.g. xXx_SECRET_xXx..."
                style={{
                  width: "100%", padding: "0.4rem 0.5rem", marginBottom: "0.75rem",
                  borderRadius: "var(--radius)", border: "1px solid var(--border)",
                  background: "var(--background)", color: "var(--foreground)",
                  fontSize: "0.78rem", outline: "none", boxSizing: "border-box", fontFamily: "monospace",
                }}
              />

              {error && (
                <div style={{
                  padding: "0.4rem 0.6rem", marginBottom: "0.75rem",
                  background: "oklch(0.7 0.15 25 / 0.08)", border: "1px solid oklch(0.7 0.15 25 / 0.2)",
                  borderRadius: "var(--radius)", fontSize: "0.72rem", color: "var(--destructive)",
                }}>
                  {error}
                </div>
              )}

              <button
                onClick={handleSave}
                disabled={saving}
                style={{
                  padding: "0.4rem 1rem", borderRadius: "var(--radius)",
                  border: "none", background: saving ? "#555" : "#5b9aff",
                  color: "#fff", cursor: saving ? "not-allowed" : "pointer",
                  fontSize: "0.78rem", fontWeight: 500,
                }}
              >
                {saving ? "Saving..." : "Save credentials"}
              </button>
            </div>
          )}
        </div>
      </section>

      <section style={{ marginTop: "2rem" }}>
        <h3 style={{
          fontSize: "0.78rem", fontWeight: 600, textTransform: "uppercase",
          letterSpacing: "0.05em", color: "var(--muted-foreground)", margin: "0 0 1rem",
        }}>
          INDmoney Broker API
        </h3>

        <div style={{
          background: "var(--sidebar)", border: "1px solid var(--border)",
          borderRadius: "var(--radius)", padding: "1rem",
        }}>
          {indmoneyLoading ? (
            <span style={{ fontSize: "0.78rem", color: "var(--muted-foreground)" }}>Checking...</span>
          ) : indmoneyConnected && indmoneyValid ? (
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.5rem" }}>
                <span style={{ width: 8, height: 8, borderRadius: "50%", background: "oklch(0.7 0.15 145)", display: "inline-block" }} />
                <span style={{ fontSize: "0.85rem", color: "var(--foreground)", fontWeight: 500 }}>
                  INDmoney connected {indmoneyMsg && `— ${indmoneyMsg}`}
                </span>
              </div>
              <div style={{ fontSize: "0.72rem", color: "var(--muted-foreground)", marginBottom: "0.75rem" }}>
                The agent can fetch portfolio, holdings, prices, and quotes.
              </div>
              <button
                onClick={handleIndmoneyDisconnect}
                style={{
                  padding: "0.35rem 0.75rem", borderRadius: "var(--radius)",
                  border: "1px solid var(--border)", background: "transparent",
                  color: "var(--destructive)", cursor: "pointer",
                  fontSize: "0.75rem", fontWeight: 500,
                }}
                onMouseEnter={(e) => { e.currentTarget.style.background = "oklch(0.7 0.15 25 / 0.1)"; }}
                onMouseLeave={(e) => { e.currentTarget.style.background = "transparent"; }}
              >
                Remove token
              </button>
            </div>
          ) : indmoneyConnected && !indmoneyValid ? (
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.5rem" }}>
                <span style={{ width: 8, height: 8, borderRadius: "50%", background: "oklch(0.7 0.15 55)", display: "inline-block" }} />
                <span style={{ fontSize: "0.85rem", color: "var(--foreground)", fontWeight: 500 }}>
                  Token expired
                </span>
              </div>
              <div style={{ fontSize: "0.72rem", color: "var(--muted-foreground)", marginBottom: "0.75rem" }}>
                {indmoneyMsg || "The token has expired. Generate a new one and update it below."}
              </div>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <input
                  type="password"
                  value={indmoneyToken}
                  onChange={(e) => setIndmoneyToken(e.target.value)}
                  placeholder="Paste new access token..."
                  style={{
                    flex: 1, padding: "0.35rem 0.5rem",
                    borderRadius: "var(--radius)", border: "1px solid var(--border)",
                    background: "var(--background)", color: "var(--foreground)",
                    fontSize: "0.75rem", outline: "none", fontFamily: "monospace",
                  }}
                />
                <button
                  onClick={handleIndmoneySave}
                  disabled={indmoneySaving}
                  style={{
                    padding: "0.35rem 0.75rem", borderRadius: "var(--radius)",
                    border: "none", background: indmoneySaving ? "#555" : "#5b9aff",
                    color: "#fff", cursor: indmoneySaving ? "not-allowed" : "pointer",
                    fontSize: "0.75rem", fontWeight: 500, whiteSpace: "nowrap",
                  }}
                >
                  {indmoneySaving ? "Saving..." : "Update"}
                </button>
                <button
                  onClick={handleIndmoneyDisconnect}
                  style={{
                    padding: "0.35rem 0.75rem", borderRadius: "var(--radius)",
                    border: "1px solid var(--border)", background: "transparent",
                    color: "var(--destructive)", cursor: "pointer",
                    fontSize: "0.75rem", fontWeight: 500,
                  }}
                >
                  Remove
                </button>
              </div>
              {indmoneyError && (
                <div style={{ marginTop: "0.5rem", fontSize: "0.72rem", color: "var(--destructive)" }}>
                  {indmoneyError}
                </div>
              )}
            </div>
          ) : (
            <div>
              <div style={{ fontSize: "0.82rem", color: "var(--foreground)", fontWeight: 500, marginBottom: "0.3rem" }}>
                Connect your INDmoney account
              </div>
              <div style={{ fontSize: "0.72rem", color: "var(--muted-foreground)", marginBottom: "0.75rem" }}>
                Paste your INDmoney API access token below. The token expires every 24 hours.
              </div>

              {indmoneyError && (
                <div style={{
                  padding: "0.4rem 0.6rem", marginBottom: "0.6rem",
                  background: "oklch(0.7 0.15 25 / 0.08)", border: "1px solid oklch(0.7 0.15 25 / 0.2)",
                  borderRadius: "var(--radius)", fontSize: "0.72rem", color: "var(--destructive)",
                }}>
                  {indmoneyError}
                </div>
              )}

              <input
                type="password"
                value={indmoneyToken}
                onChange={(e) => setIndmoneyToken(e.target.value)}
                placeholder="Paste your INDmoney access token..."
                style={{
                  width: "100%", padding: "0.4rem 0.5rem", marginBottom: "0.6rem",
                  borderRadius: "var(--radius)", border: "1px solid var(--border)",
                  background: "var(--background)", color: "var(--foreground)",
                  fontSize: "0.78rem", outline: "none", boxSizing: "border-box", fontFamily: "monospace",
                }}
              />

              <button
                onClick={handleIndmoneySave}
                disabled={indmoneySaving}
                style={{
                  padding: "0.4rem 1rem", borderRadius: "var(--radius)",
                  border: "none", background: indmoneySaving ? "#555" : "#5b9aff",
                  color: "#fff", cursor: indmoneySaving ? "not-allowed" : "pointer",
                  fontSize: "0.78rem", fontWeight: 500,
                }}
              >
                {indmoneySaving ? "Saving..." : "Save token"}
              </button>
            </div>
          )}
        </div>
      </section>

      <section style={{ marginTop: "2rem" }}>
        <h3 style={{
          fontSize: "0.78rem", fontWeight: 600, textTransform: "uppercase",
          letterSpacing: "0.05em", color: "var(--muted-foreground)", margin: "0 0 1rem",
        }}>
          Upstox Broker API
        </h3>

        <div style={{
          background: "var(--sidebar)", border: "1px solid var(--border)",
          borderRadius: "var(--radius)", padding: "1rem",
        }}>
          {upstoxLoading ? (
            <span style={{ fontSize: "0.78rem", color: "var(--muted-foreground)" }}>Checking...</span>
          ) : upstoxConnected ? (
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.5rem" }}>
                <span style={{ width: 8, height: 8, borderRadius: "50%", background: "oklch(0.7 0.15 145)", display: "inline-block" }} />
                <span style={{ fontSize: "0.85rem", color: "var(--foreground)", fontWeight: 500 }}>
                  Upstox connected
                </span>
              </div>
              <div style={{ fontSize: "0.72rem", color: "var(--muted-foreground)", marginBottom: "0.75rem" }}>
                The agent can fetch prices, quotes, intraday data, funds, and positions.
              </div>
              <button
                onClick={handleUpstoxDisconnect}
                style={{
                  padding: "0.35rem 0.75rem", borderRadius: "var(--radius)",
                  border: "1px solid var(--border)", background: "transparent",
                  color: "var(--destructive)", cursor: "pointer",
                  fontSize: "0.75rem", fontWeight: 500,
                }}
                onMouseEnter={(e) => { e.currentTarget.style.background = "oklch(0.7 0.15 25 / 0.1)"; }}
                onMouseLeave={(e) => { e.currentTarget.style.background = "transparent"; }}
              >
                Disconnect
              </button>
            </div>
          ) : (
            <div>
              <div style={{ fontSize: "0.82rem", color: "var(--foreground)", fontWeight: 500, marginBottom: "0.3rem" }}>
                Authorize with Upstox
              </div>
              <div style={{ fontSize: "0.72rem", color: "var(--muted-foreground)", marginBottom: "0.75rem" }}>
                Click below to authorize the agent to access your Upstox account.
                After logging in via Upstox, copy the <code style={{ fontSize: "0.7rem", background: "var(--background)", padding: "0.1rem 0.3rem", borderRadius: "0.2rem" }}>code</code> from the redirect URL and paste it below.
              </div>

              {upstoxPolling ? (
                <div style={{
                  padding: "0.5rem 0.75rem", marginBottom: "0.75rem",
                  background: "var(--background)", border: "1px solid var(--border)",
                  borderRadius: "var(--radius)", fontSize: "0.78rem",
                  color: "var(--muted-foreground)",
                }}>
                  Waiting for Upstox authentication... (check your browser)
                </div>
              ) : (
                <button
                  onClick={handleUpstoxAuthorize}
                  style={{
                    padding: "0.4rem 1rem", borderRadius: "var(--radius)",
                    border: "none", background: "#5b9aff",
                    color: "#fff", cursor: "pointer",
                    fontSize: "0.78rem", fontWeight: 500, marginBottom: "0.75rem",
                  }}
                >
                  Authorize with Upstox
                </button>
              )}

              {upstoxAuthUrl && !upstoxPolling && (
                <div style={{
                  padding: "0.4rem 0.6rem", marginBottom: "0.75rem",
                  background: "var(--background)", border: "1px solid var(--border)",
                  borderRadius: "var(--radius)", fontSize: "0.7rem", color: "var(--muted-foreground)",
                  wordBreak: "break-all", fontFamily: "monospace",
                }}>
                  {upstoxAuthUrl}
                </div>
              )}

              {upstoxError && (
                <div style={{
                  padding: "0.4rem 0.6rem", marginBottom: "0.6rem",
                  background: "oklch(0.7 0.15 25 / 0.08)", border: "1px solid oklch(0.7 0.15 25 / 0.2)",
                  borderRadius: "var(--radius)", fontSize: "0.72rem", color: "var(--destructive)",
                }}>
                  {upstoxError}
                </div>
              )}

              <div style={{ fontSize: "0.72rem", color: "var(--muted-foreground)", marginTop: "0.5rem" }}>
                If the automatic flow doesn't work, paste the <code style={{ fontSize: "0.7rem", background: "var(--background)", padding: "0.1rem 0.3rem", borderRadius: "0.2rem" }}>code</code> from the redirect URL below.
              </div>

              <input
                type="text"
                value={upstoxCode}
                onChange={(e) => setUpstoxCode(e.target.value)}
                placeholder="Paste the code parameter from the callback URL..."
                style={{
                  width: "100%", padding: "0.4rem 0.5rem", marginTop: "0.4rem", marginBottom: "0.6rem",
                  borderRadius: "var(--radius)", border: "1px solid var(--border)",
                  background: "var(--background)", color: "var(--foreground)",
                  fontSize: "0.78rem", outline: "none", boxSizing: "border-box", fontFamily: "monospace",
                }}
              />

              <button
                onClick={handleUpstoxComplete}
                disabled={upstoxSaving || !upstoxCode.trim()}
                style={{
                  padding: "0.4rem 1rem", borderRadius: "var(--radius)",
                  border: "none", background: upstoxSaving || !upstoxCode.trim() ? "#555" : "#5b9aff",
                  color: "#fff", cursor: upstoxSaving || !upstoxCode.trim() ? "not-allowed" : "pointer",
                  fontSize: "0.78rem", fontWeight: 500,
                }}
              >
                {upstoxSaving ? "Completing..." : "Complete authentication"}
              </button>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}