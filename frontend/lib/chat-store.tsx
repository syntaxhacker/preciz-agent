"use client";

import { createContext, useContext, useState, useCallback, type ReactNode } from "react";
import type { ChatMessage } from "@/types";

interface ChatState {
  messages: ChatMessage[];
  sessionId: string | null;
  sessionTitle: string | null;
  isLoading: boolean;
}

interface ChatContextType extends ChatState {
  addMessage: (msg: ChatMessage) => void;
  setMessages: (msgs: ChatMessage[] | ((prev: ChatMessage[]) => ChatMessage[])) => void;
  setSessionId: (id: string | null) => void;
  setSessionTitle: (title: string | null) => void;
  setIsLoading: (v: boolean) => void;
  clear: () => void;
}

const ChatCtx = createContext<ChatContextType | null>(null);

export function ChatProvider({ children }: { children: ReactNode }) {
  const [state, set] = useState<ChatState>({
    messages: [],
    sessionId: null,
    sessionTitle: null,
    isLoading: false,
  });

  const addMessage = useCallback((msg: ChatMessage) => {
    set((s) => ({ ...s, messages: [...s.messages, msg] }));
  }, []);

  const setMessages = useCallback((msgs: ChatMessage[] | ((prev: ChatMessage[]) => ChatMessage[])) => {
    set((s) => ({
      ...s,
      messages: typeof msgs === "function" ? msgs(s.messages) : msgs,
    }));
  }, []);

  const clear = useCallback(() => {
    set({ messages: [], sessionId: null, sessionTitle: null, isLoading: false });
  }, []);

  return (
    <ChatCtx.Provider
      value={{
        ...state,
        addMessage,
        setMessages,
        setSessionId: (id) => set((s) => ({ ...s, sessionId: id })),
        setSessionTitle: (title) => set((s) => ({ ...s, sessionTitle: title })),
        setIsLoading: (v) => set((s) => ({ ...s, isLoading: v })),
        clear,
      }}
    >
      {children}
    </ChatCtx.Provider>
  );
}

export function useChat() {
  const ctx = useContext(ChatCtx);
  if (!ctx) throw new Error("useChat must be inside ChatProvider");
  return ctx;
}
