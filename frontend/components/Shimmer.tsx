"use client";

import { useMemo } from "react";

interface ShimmerProps {
  children: string;
  className?: string;
  duration?: number;
  spread?: number;
  style?: React.CSSProperties;
}

export default function Shimmer({
  children,
  className = "",
  duration = 1,
  spread = 2,
  style,
}: ShimmerProps) {
  const dynamicSpread = useMemo(
    () => (children?.length ?? 0) * spread,
    [children, spread]
  );

  return (
    <span
      className={className}
      style={{
        position: "relative",
        display: "inline-block",
        backgroundSize: "250% 100%, auto",
        backgroundClip: "text",
        WebkitBackgroundClip: "text",
        WebkitTextFillColor: "transparent",
        color: "transparent",
        backgroundImage: `linear-gradient(90deg, transparent calc(50% - ${dynamicSpread}px), var(--foreground), transparent calc(50% + ${dynamicSpread}px)), linear-gradient(var(--muted-foreground), var(--muted-foreground))`,
        backgroundRepeat: "no-repeat, padding-box",
        animation: `shimmer ${duration}s linear infinite`,
        ...style,
      }}
    >
      {children}
    </span>
  );
}
