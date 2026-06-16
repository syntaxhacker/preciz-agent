"use client";

import React from "react";

function Icon({ size = 16, children }: { size?: number; children: React.ReactNode }) {
  return (
    <svg width={size} height={size} viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" style={{ flexShrink: 0 }}>
      {children}
    </svg>
  );
}

export function SearchIcon({ size }: { size?: number }) {
  return (
    <Icon size={size}>
      <circle cx="6.5" cy="6.5" r="4.5" />
      <line x1="10" y1="10" x2="14" y2="14" />
    </Icon>
  );
}

export function RedditIcon({ size }: { size?: number }) {
  return (
    <Icon size={size}>
      <circle cx="8" cy="7" r="5.5" strokeWidth="1.2" />
      <line x1="8" y1="1.5" x2="8" y2="0.5" strokeWidth="1.5" />
      <circle cx="8" cy="0.5" r="0.8" fill="currentColor" stroke="none" />
      <circle cx="5.5" cy="6" r="0.8" fill="currentColor" stroke="none" />
      <circle cx="10.5" cy="6" r="0.8" fill="currentColor" stroke="none" />
      <path d="M5.5 9.5c.7.7 1.7 1 2.5 1s1.8-.3 2.5-1" strokeWidth="0.9" />
    </Icon>
  );
}

export function LinkedInIcon({ size }: { size?: number }) {
  return (
    <Icon size={size}>
      <rect x="1.5" y="1.5" width="13" height="13" rx="2" strokeWidth="1.2" />
      <text x="8" y="11.5" textAnchor="middle" fontSize="8" fontWeight="700" fill="currentColor" stroke="none" fontFamily="Arial, sans-serif">in</text>
    </Icon>
  );
}

export function FileIcon({ size }: { size?: number }) {
  return (
    <Icon size={size}>
      <path d="M3 1.5h6l3.5 3.5v9.5a.5.5 0 0 1-.5.5h-9a.5.5 0 0 1-.5-.5V2a.5.5 0 0 1 .5-.5z" />
      <polyline points="9,1.5 9,5 12.5,5" />
    </Icon>
  );
}

export function ClipboardIcon({ size }: { size?: number }) {
  return (
    <Icon size={size}>
      <path d="M5.5 2.5h5a.5.5 0 0 1 .5.5v1a.5.5 0 0 1-.5.5h-5a.5.5 0 0 1-.5-.5V3a.5.5 0 0 1 .5-.5z" />
      <rect x="2" y="3" width="12" height="11.5" rx="1" />
      <line x1="4.5" y1="7" x2="11.5" y2="7" />
      <line x1="4.5" y1="9.5" x2="11.5" y2="9.5" />
      <line x1="4.5" y1="12" x2="8.5" y2="12" />
    </Icon>
  );
}

export function ShieldIcon({ size }: { size?: number }) {
  return (
    <Icon size={size}>
      <path d="M3.5 2.5l4.5-1.5 4.5 1.5v4c0 3.5-4.5 6.5-4.5 6.5s-4.5-3-4.5-6.5v-4z" strokeWidth="1.1" />
      <polyline points="6,7.5 7.5,9 10,6" strokeWidth="1.5" />
    </Icon>
  );
}

export function TerminalIcon({ size }: { size?: number }) {
  return (
    <Icon size={size}>
      <polyline points="4,5 7,8 4,11" />
      <line x1="9" y1="10.5" x2="12" y2="10.5" />
    </Icon>
  );
}

export const TOOL_ICONS: Record<string, React.ComponentType<{ size?: number }>> = {
  web_search: SearchIcon,
  reddit_top: RedditIcon,
  reddit_search: RedditIcon,
  multi_reddit: RedditIcon,
  reddit_urls: RedditIcon,
  linkedin_jobs: LinkedInIcon,
  fetch_article: FileIcon,
  fetch_articles: FileIcon,
  generate_report: ClipboardIcon,
  fact_check: ShieldIcon,
  bash: TerminalIcon,
};
