"use client";

import { useState, useEffect } from "react";
import type { Routine } from "@/types";
import { fetchRoutines } from "@/lib/api";

interface Props {
  onSelectSession?: (id: string) => void;
}

function timeAgo(iso: string): string {
  const now = Date.now();
  const then = new Date(iso).getTime();
  const diff = now - then;
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  if (days < 7) return `${days}d ago`;
  return new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

export default function RunsView({ onSelectSession }: Props) {
  const [routines, setRoutines] = useState<Routine[]>([]);
  const [routineFilter, setRoutineFilter] = useState("all");
  const [periodFilter, setPeriodFilter] = useState("all");

  useEffect(() => {
    fetchRoutines().then(setRoutines).catch(() => {});
    const t = setInterval(() => fetchRoutines().then(setRoutines).catch(() => {}), 15000);
    return () => clearInterval(t);
  }, []);

  const flat = routines.flatMap(r =>
    (r.results || []).map(res => ({ ...res, routineName: r.name, routineId: r.id }))
  );
  flat.sort((a, b) => new Date(b.ran_at).getTime() - new Date(a.ran_at).getTime());

  const filtered = flat.filter(r => {
    if (routineFilter !== "all" && r.routineName !== routineFilter) return false;
    if (periodFilter === "today") {
      const d = new Date(r.ran_at);
      const now = new Date();
      return d.toDateString() === now.toDateString();
    }
    if (periodFilter === "week") {
      const weekAgo = Date.now() - 7 * 86400000;
      return new Date(r.ran_at).getTime() > weekAgo;
    }
    return true;
  });

  const card = (run: typeof flat[0], i: number) => {
    const isOk = run.summary && run.summary.length > 20;
    const preview = run.summary
      ? run.summary.replace(/^#+\s*/gm, "").replace(/\*\*/g, "").slice(0, 100).replace(/\n/g, " ").trim() + (run.summary.length > 100 ? "..." : "")
      : "";

    return (
      <div
        key={`${run.routineId}-${i}`}
        style={{
          background: "var(--card)",
          border: `1px solid var(--border)`,
          borderRadius: "var(--radius)",
          padding: "0.4rem 0.6rem",
          cursor: run.session_id && onSelectSession ? "pointer" : "default",
        }}
        onClick={() => {
          if (run.session_id && onSelectSession) onSelectSession(run.session_id);
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "0.35rem", fontSize: "0.72rem" }}>
          <span style={{ color: isOk ? "var(--green)" : "var(--destructive)", fontSize: "0.65rem", flexShrink: 0 }}>
            {isOk ? "●" : "✕"}
          </span>
          <span style={{ fontWeight: 600, color: "var(--foreground)", flexShrink: 0 }}>
            {run.routineName}
          </span>
          <span style={{ color: "var(--muted-foreground)", flexShrink: 0 }}>
            {timeAgo(run.ran_at)}
          </span>
          <span style={{ color: "var(--muted-foreground)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", flex: 1, minWidth: 0 }}>
            {isOk ? preview : "⚠ failed"}
          </span>
          {run.session_id && (
            <span style={{ color: "var(--muted-foreground)", flexShrink: 0, fontSize: "0.65rem" }}>→</span>
          )}
        </div>
      </div>
    );
  };

  const uniqueNames = [...new Set(routines.map(r => r.name))].sort();

  return (
    <div style={{ flex: 1, display: "flex", flexDirection: "column", minHeight: 0, background: "var(--background)" }}>
      <div style={{ padding: "0.5rem 1rem", borderBottom: `1px solid var(--border)`, display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
        <span style={{ fontSize: "0.85rem", fontWeight: 600, color: "var(--foreground)" }}>📋 Runs</span>
        <select
          value={periodFilter}
          onChange={e => setPeriodFilter(e.target.value)}
          style={{
            padding: "0.3rem 0.5rem", borderRadius: "var(--radius)", border: `1px solid var(--border)`,
            background: "var(--card)", color: "var(--foreground)", fontSize: "0.78rem", outline: "none",
          }}
        >
          <option value="all">All time</option>
          <option value="today">Today</option>
          <option value="week">Past week</option>
        </select>
        <select
          value={routineFilter}
          onChange={e => setRoutineFilter(e.target.value)}
          style={{
            padding: "0.3rem 0.5rem", borderRadius: "var(--radius)", border: `1px solid var(--border)`,
            background: "var(--card)", color: "var(--foreground)", fontSize: "0.78rem", outline: "none",
          }}
        >
          <option value="all">All routines</option>
          {uniqueNames.map(n => <option key={n} value={n}>{n}</option>)}
        </select>
        <span style={{ fontSize: "0.75rem", color: "var(--muted-foreground)", marginLeft: "auto" }}>
          {filtered.length} runs
        </span>
      </div>
      <div style={{ flex: 1, overflowY: "auto", padding: "0.5rem 1rem", display: "flex", flexDirection: "column", gap: "0.3rem" }}>
        {filtered.length === 0 && (
          <div style={{ textAlign: "center", padding: "3rem", color: "var(--muted-foreground)", fontSize: "0.85rem" }}>
            No runs yet. Routines will create runs on their schedule.
          </div>
        )}
        {filtered.map((run, i) => card(run, i))}
      </div>
    </div>
  );
}
