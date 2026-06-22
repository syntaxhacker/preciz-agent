import type { UIMessage } from "ai";

const store = new Map<string, UIMessage[]>();
const MAX = 50;

export function getSessionMessages(id: string): UIMessage[] | null {
  return store.get(id) ?? null;
}

export function setSessionMessages(id: string, msgs: UIMessage[]) {
  store.set(id, msgs);
  if (store.size > MAX) {
    const first = store.keys().next().value;
    if (first) store.delete(first);
  }
}

export function clearSessionCache() {
  store.clear();
}

export function parseSessionMessages(data: any): UIMessage[] {
  if (!data?.messages?.length) return [];

  const raw: UIMessage[] = data.messages.map((m: any, i: number) => {
    if (m.role === "tool_result" || (m.role === "tool" && (m.tool || m.input))) {
      return {
        id: `msg_${i}`,
        role: "tool" as any,
        parts: [{
          type: `tool-${m.tool || "tool"}` as any,
          toolCallId: `saved_${i}`,
          toolName: m.tool || "tool",
          input: m.input || "",
          output: m.content || "",
          state: "output-available" as const,
        }],
      } as any;
    }
    return {
      id: `msg_${i}`,
      role: m.role,
      parts: [{ type: "text", text: m.content || "" }],
    } as any;
  });

  const msgs: UIMessage[] = [];
  for (let i = 0; i < raw.length; i++) {
    const m = raw[i];
    if ((m as any).role === "assistant") {
      const merged = { id: m.id, role: "assistant" as const, parts: [...m.parts] };
      let j = i + 1;
      while (j < raw.length && (raw[j] as any).role === "tool") {
        merged.parts.push(...raw[j].parts);
        j++;
      }
      msgs.push(merged as any as UIMessage);
      i = j - 1;
    } else {
      msgs.push(m);
    }
  }
  return msgs;
}
