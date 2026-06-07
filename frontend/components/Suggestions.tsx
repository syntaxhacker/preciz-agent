"use client";

interface Props {
  suggestions: string[];
  onSelect: (s: string) => void;
}

export default function Suggestions({ suggestions, onSelect }: Props) {
  if (!suggestions?.length) return null;
  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: "0.4rem", marginTop: "0.75rem" }}>
      {suggestions.map((s, i) => (
        <button
          key={i}
          onClick={() => onSelect(s)}
          style={{
            padding: "0.3rem 0.7rem", borderRadius: "999px", border: "1px solid var(--border)",
            background: "transparent", color: "#aaa", cursor: "pointer", fontSize: "0.78rem",
            whiteSpace: "nowrap", transition: "all 0.15s",
          }}
          onMouseEnter={(e) => { e.currentTarget.style.borderColor = "#5b9aff"; e.currentTarget.style.color = "#fff"; }}
          onMouseLeave={(e) => { e.currentTarget.style.borderColor = "var(--border)"; e.currentTarget.style.color = "#aaa"; }}
        >
          {s}
        </button>
      ))}
    </div>
  );
}
