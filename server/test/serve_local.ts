// The shared brain on this computer, with a pretend AI company behind it, for testing the app
// against it:  node server/test/serve_local.ts 8787   (prints "ready" when it's listening)
import { createServer } from "node:http";
import { handle, type Take } from "../supabase/functions/bofrot/index.ts";

const used = new Map<string, number>();
const caps: Record<string, number> = { "i:": Number(process.env.INSTALL_CAP ?? 1000) };
const take: Take = async (who, kind, cap) => {
  const n = (used.get(who + kind) ?? 0) + 1;
  used.set(who + kind, n);
  return n <= Math.min(cap, caps[who.slice(0, 2)] ?? Infinity);
};
const pretend = (async (url: string, init: RequestInit) => {
  if (url.endsWith("/audio/transcriptions")) {
    const file = (init.body as FormData).get("file") as Blob;
    return new Response(JSON.stringify({ text: `heard ${file.size} bytes` }));
  }
  const body = JSON.parse(String(init.body));
  const last = body.messages.at(-1).content;
  return new Response(JSON.stringify({ choices: [{ message: { content: `[happy] You said: ${last.slice(0, 40)}` } }] }));
}) as typeof fetch;
const env = { get: (k: string) => ({ GROQ_API_KEY: "pretend" } as Record<string, string>)[k] };

createServer(async (req, res) => {
  const chunks: Buffer[] = [];
  for await (const c of req) chunks.push(c as Buffer);
  const headers = new Headers();
  for (const [k, v] of Object.entries(req.headers)) if (typeof v === "string") headers.set(k, v);
  headers.set("x-forwarded-for", "127.0.0.1");
  const request = new Request(`http://127.0.0.1${req.url}`, { method: req.method, headers,
    body: req.method === "GET" ? undefined : Buffer.concat(chunks) });
  const answer = await handle(request, env, take, pretend);
  res.writeHead(answer.status, { "Content-Type": "application/json" });
  res.end(Buffer.from(await answer.arrayBuffer()));
}).listen(Number(process.argv[2] ?? 8787), "127.0.0.1", () => console.log("ready"));
