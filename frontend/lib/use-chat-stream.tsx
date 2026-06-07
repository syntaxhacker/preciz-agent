"use client";

import { useCallback, useRef } from "react";
import { useChat } from "./chat-store";
import type { ChatMessage } from "@/types";

export function useChatStream() {
  const chat = useChat();
  const abortRef = useRef<AbortController | null>(null);

  const send = useCallback(
    async (messages: ChatMessage[], model: string) => {
      if (chat.isLoading) return;
      const lastMsg = messages[messages.length - 1];
      if (lastMsg?.role !== "user") return;

      chat.setIsLoading(true);
      const controller = new AbortController();
      abortRef.current = controller;

      let streamBuffer = "";

      try {
        const res = await fetch("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ messages, model, max_rounds: 12 }),
          signal: controller.signal,
        });

        if (!res.ok || !res.body) {
          chat.addMessage({ role: "assistant", content: "**Error:** Failed to connect to backend." });
          chat.setIsLoading(false);
          return;
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buf = "";
        let currentEvent = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buf += decoder.decode(value, { stream: true });

          const parts = buf.split("\n");
          buf = parts.pop() || "";

          for (const line of parts) {
            if (line.startsWith("event: ")) {
              currentEvent = line.slice(7).trim();
            } else if (line.startsWith("data: ")) {
              const raw = line.slice(6);
              if (currentEvent === "done") break;

              try {
                const data = JSON.parse(raw);

                switch (currentEvent) {
                  case "chunk":
                    streamBuffer += data.text;
                    chat.setMessages((prev) => {
                      const msgs = [...prev];
                      const last = msgs[msgs.length - 1];
                      if (last?.role === "assistant") {
                        msgs[msgs.length - 1] = { ...last, content: streamBuffer };
                      } else {
                        msgs.push({ role: "assistant", content: streamBuffer });
                      }
                      return msgs;
                    });
                    break;

                  case "tool":
                    chat.addMessage({
                      role: "tool_result",
                      tool: data.tool,
                      input: data.input,
                      content: data.result,
                    });
                    break;

                  case "final":
                    chat.setMessages((prev) => {
                      const msgs = [...prev];
                      const last = msgs[msgs.length - 1];
                      if (last?.role === "assistant") {
                        msgs[msgs.length - 1] = { ...last, content: data.text };
                      } else {
                        msgs.push({ role: "assistant", content: data.text });
                      }
                      return msgs;
                    });
                    streamBuffer = "";
                    break;
                }
              } catch {
                // skip malformed JSON
              }
            }
          }
        }
      } catch (err: any) {
        if (err?.name !== "AbortError") {
          chat.addMessage({
            role: "assistant",
            content: `**Error:** ${err.message || "Connection failed"}`,
          });
        }
      } finally {
        chat.setIsLoading(false);
        abortRef.current = null;
      }
    },
    [chat]
  );

  const cancel = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  return { send, cancel };
}
