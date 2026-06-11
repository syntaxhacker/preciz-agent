"use client";

import { useMemo, useRef, useEffect } from "react";
import { renderMermaidSVG } from "beautiful-mermaid";

interface Props {
  code: string;
}

function makeResponsive(svg: string): string {
  return svg
    .replace(/\s(width|height)="[^"]*"/g, "")
    .replace(
      /style="[^"]*"/,
      'style="max-width:100%;height:auto;--bg:var(--background);--fg:var(--foreground);--muted:var(--muted-foreground);--accent:var(--muted-foreground)"'
    );
}

export default function MermaidDiagram({ code }: Props) {
  const { svg, error } = useMemo(() => {
    try {
      let raw = renderMermaidSVG(code, {
        transparent: true,
      });
      return {
        svg: makeResponsive(raw),
        error: null as string | null,
      };
    } catch (err) {
      return {
        svg: null as string | null,
        error: err instanceof Error ? err.message : String(err),
      };
    }
  }, [code]);

  if (error) {
    return (
      <pre
        style={{
          padding: "0.75rem",
          borderRadius: "var(--radius)",
          background: "var(--muted)",
          border: "1px solid var(--border)",
          fontSize: "0.78rem",
          color: "var(--destructive)",
          overflow: "auto",
          whiteSpace: "pre",
        }}
      >
        <div style={{ fontSize: "0.7rem", color: "var(--muted-foreground)", marginBottom: "0.3rem" }}>Mermaid error:</div>
        {error}
      </pre>
    );
  }

  const containerRef = useRef<HTMLDivElement>(null);
  const lastSvg = useRef<string | null>(null);

  useEffect(() => {
    if (containerRef.current && svg && svg !== lastSvg.current) {
      containerRef.current.innerHTML = svg;
      lastSvg.current = svg;
    }
  }, [svg]);

  return (
    <div
      ref={containerRef}
      style={{
        background: "var(--card)",
        border: "1px solid var(--border)",
        borderRadius: "var(--radius)",
        padding: "0.5rem",
        overflow: "auto",
      }}
    />
  );
}
