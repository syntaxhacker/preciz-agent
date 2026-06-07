import type { Metadata } from "next";
import "./globals.css";
import { ChatProvider } from "@/lib/chat-store";

export const metadata: Metadata = {
  title: "Preciz — AI Research Assistant",
  description: "Reddit sentiment analysis, news aggregation, and market research",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <ChatProvider>{children}</ChatProvider>
      </body>
    </html>
  );
}
