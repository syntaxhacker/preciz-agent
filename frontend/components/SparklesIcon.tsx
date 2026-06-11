"use client";

import React from "react";

interface SparklesIconProps {
  size?: number;
  className?: string;
}

export default React.memo(function SparklesIcon({ size = 13, className }: SparklesIconProps) {
  return (
    <svg
      className={className}
      fill="none"
      height={size}
      viewBox="0 0 16 16"
      width={size}
    >
      <path
        d="M8 1.5l1.5 3.5 3.5 1.5-3.5 1.5L8 11.5 6.5 8 3 6.5l3.5-1.5L8 1.5z"
        fill="currentColor"
        opacity="0.8"
      />
      <path
        d="M13 10l.75 1.75L15.5 12.5l-1.75.75L13 15l-.75-1.75L10.5 12.5l1.75-.75L13 10z"
        fill="currentColor"
        opacity="0.6"
      />
      <path
        d="M2 2l.5 1.125L3.625 3.5 2.5 4 2 5l-.5-1L.375 3.5 1.5 3 2 2z"
        fill="currentColor"
        opacity="0.5"
      />
    </svg>
  );
});
