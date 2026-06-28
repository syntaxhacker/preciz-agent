"use client";

import React from "react";

export default React.memo(function Greeting() {
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        padding: "0 1rem",
        animation: "fade-up 0.5s cubic-bezier(0.22, 1, 0.36, 1) both",
      }}
    >
      <h1
        style={{
          fontSize: "1.75rem",
          fontWeight: 600,
          letterSpacing: "-0.025em",
          color: "var(--foreground)",
          margin: 0,
          animation: "fade-up 0.5s cubic-bezier(0.22, 1, 0.36, 1) 0.15s both",
        }}
      >
        What can I help with?
      </h1>
      <p
        style={{
          fontSize: "0.875rem",
          color: "var(--muted-foreground)",
          marginTop: "0.75rem",
          opacity: 0.8,
          animation: "fade-up 0.5s cubic-bezier(0.22, 1, 0.36, 1) 0.3s both",
        }}
      >
        Ask about markets, stocks, Reddit trends, or any research topic.
      </p>
    </div>
  );
});
