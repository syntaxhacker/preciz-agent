"use client";

import React from "react";

interface Props {
  suggestions: string[];
  onSelect: (s: string) => void;
}

export default React.memo(function Suggestions({ suggestions, onSelect }: Props) {
  if (!suggestions?.length) return null;
  return (
    <div
      style={{
        display: "flex",
        flexWrap: "wrap",
        gap: "0.5rem",
        marginTop: "0.5rem",
      }}
    >
      {suggestions.map((s, i) => (
        <button
          key={i}
          onClick={() => onSelect(s)}
          style={{
            padding: "0.375rem 1rem",
            borderRadius: "9999px",
            border: `1px solid var(--border)`,
            background: "transparent",
            color: "var(--muted-foreground)",
            cursor: "pointer",
            fontSize: "0.8rem",
            whiteSpace: "nowrap",
            transition: "all 0.15s",
            fontWeight: 500,
          }}
          onMouseEnter={(e) => {
            e.currentTarget.style.borderColor = "var(--foreground)";
            e.currentTarget.style.color = "var(--foreground)";
            e.currentTarget.style.background = "var(--accent)";
          }}
          onMouseLeave={(e) => {
            e.currentTarget.style.borderColor = "var(--border)";
            e.currentTarget.style.color = "var(--muted-foreground)";
            e.currentTarget.style.background = "transparent";
          }}
        >
          {s}
        </button>
      ))}
    </div>
  );
});
