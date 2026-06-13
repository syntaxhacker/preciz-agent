const PYTHON_API = "http://localhost:8000";

export async function POST(request: Request) {
  const body = await request.json();

  try {
    const auth = request.headers.get("authorization");
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (auth) headers["Authorization"] = auth;
    const res = await fetch(`${PYTHON_API}/api/chat`, {
      method: "POST",
      headers,
      body: JSON.stringify(body),
    });

    if (!res.ok || !res.body) {
      return new Response(
        `data: {"type":"error","errorText":"Backend returned ${res.status}"}\n\ndata: {"type":"finish","finishReason":"error","usage":{}}\n\n`,
        { headers: { "Content-Type": "text/event-stream" } }
      );
    }

    return new Response(res.body, {
      headers: {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
      },
    });
  } catch (err: any) {
    return new Response(
      `data: {"type":"error","errorText":"${err.message || "Connection failed"}"}\n\ndata: {"type":"finish","finishReason":"error","usage":{}}\n\n`,
      { headers: { "Content-Type": "text/event-stream" } }
    );
  }
}