// Bofrot's free shared brain: a Supabase Edge Function.
//
// The app sends its chat and speech requests here instead of to the AI company. This passes them
// on with the owner's key (a secret on the server, never in the app), and counts a daily
// allowance per install, per network and for everyone together, so one person can't use it all.
// Nothing people say is stored or logged; only the counts are (see ../../migrations).
//
// Secrets (Edge Functions > Secrets): GROQ_API_KEY, and optionally GEMINI_API_KEY, used when Groq
// is busy or out of its own daily limit. Optional: DAILY_CHATS and DAILY_SPEECH (for everyone
// together), SALT (any random text).

const GROQ = "https://api.groq.com/openai/v1";
const GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai";
const CHAT_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "llama-3.3-70b-versatile", "llama-3.1-8b-instant"];
const GEMINI_MODELS = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"];
const SPEECH_MODELS = ["whisper-large-v3-turbo", "whisper-large-v3"];
const PER_INSTALL = { chat: 150, speech: 150 };
const PER_NETWORK = { chat: 400, speech: 400 };       // a family or a school shares one network
const EVERYONE = { chat: 12000, speech: 4000 };       // keeps the owner inside the AI company's free limits
const MAX_MESSAGES = 80;
const MAX_CHARS = 60_000;
const MAX_TOKENS = 2500;                        // summaries and translations need room
const MAX_AUDIO = 3_000_000;                          // bytes: about a minute and a half of speech
const INSTALL = /^Bearer bofrot-([0-9a-f]{32})$/;

export type Env = { get(name: string): string | undefined };
/** Count one more use; false when that takes `who` over `cap` today. */
export type Take = (who: string, kind: string, cap: number) => Promise<boolean>;

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const refuse = (status: number, code: string, message: string) => json(status, { error: { code, message } });

async function hash(text: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(digest)].slice(0, 12).map((b) => b.toString(16).padStart(2, "0")).join("");
}

function network(req: Request): string {
  const forwarded = req.headers.get("x-forwarded-for")?.split(",")[0]?.trim();
  return forwarded || req.headers.get("cf-connecting-ip") || req.headers.get("x-real-ip") || "unknown";
}

async function allowed(req: Request, install: string, kind: "chat" | "speech", env: Env, take: Take): Promise<boolean> {
  const day = new Date().toISOString().slice(0, 10);
  const net = await hash(`${env.get("SALT") ?? "bofrot"}|${day}|${network(req)}`);   // the address itself is never kept
  const everyone = Number(env.get(kind === "chat" ? "DAILY_CHATS" : "DAILY_SPEECH")) || EVERYONE[kind];
  return (await take(`i:${install}`, kind, PER_INSTALL[kind])) &&
    (await take(`n:${net}`, kind, PER_NETWORK[kind])) &&
    (await take("everyone", kind, everyone));
}

async function chat(req: Request, env: Env, fetchFn: typeof fetch): Promise<Response> {
  let asked: any;
  try {
    asked = await req.json();
  } catch {
    return refuse(400, "bad_request", "Not JSON.");
  }
  const messages = asked?.messages;
  if (!Array.isArray(messages) || !messages.length || messages.length > MAX_MESSAGES ||
      !messages.every((m: any) => ["system", "user", "assistant"].includes(m?.role) && typeof m?.content === "string") ||
      messages.reduce((n: number, m: any) => n + m.content.length, 0) > MAX_CHARS) {
    return refuse(400, "bad_request", "Those messages won't do.");
  }
  const temperature = Math.min(1.5, Math.max(0, Number(asked.temperature) || 0.9));
  const tokens = Math.min(MAX_TOKENS, Math.max(16, Number(asked.max_completion_tokens ?? asked.max_tokens) || 400));
  const clean = messages.map((m: any) => ({ role: m.role, content: m.content }));

  const tries: [string, string, string, Record<string, unknown>][] = [];
  const groq = env.get("GROQ_API_KEY"), gemini = env.get("GEMINI_API_KEY");
  if (groq) {
    for (const model of CHAT_MODELS) {
      tries.push([GROQ, groq, model, { max_completion_tokens: tokens, ...(model.startsWith("openai/gpt-oss") ? { reasoning_effort: "low" } : {}) }]);
    }
  }
  if (gemini) for (const model of GEMINI_MODELS) tries.push([GEMINI, gemini, model, { max_tokens: tokens, reasoning_effort: "none" }]);
  if (!tries.length) return refuse(503, "not_set_up", "The free brain isn't set up yet.");

  let busy = false;
  for (const [base, key, model, extra] of tries) {
    let answer: Response;
    try {
      answer = await fetchFn(`${base}/chat/completions`, {
        method: "POST",
        headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
        body: JSON.stringify({ model, messages: clean, temperature, ...extra }),
      });
    } catch {
      busy = true;
      continue;
    }
    if (answer.ok) {
      const data = await answer.json();
      const content = data?.choices?.[0]?.message?.content ?? "";
      if (!content.trim()) continue;                  // it spent everything thinking: try the next one
      return json(200, { model: "bofrot", choices: [{ index: 0, message: { role: "assistant", content } }] });
    }
    busy ||= answer.status === 429 || answer.status >= 500;
    // 400 or 404: that model is retired or picky; anything else: try the next one too
  }
  return busy ? refuse(429, "busy", "The free brain is busy. Try again in a minute.") : refuse(502, "upstream", "The AI company said no.");
}

async function speech(req: Request, env: Env, fetchFn: typeof fetch): Promise<Response> {
  const groq = env.get("GROQ_API_KEY");
  if (!groq) return refuse(503, "not_set_up", "Speech isn't set up on the free brain.");
  if (Number(req.headers.get("content-length") ?? 0) > MAX_AUDIO + 10_000) return refuse(413, "too_big", "That recording is too long.");
  let form: FormData;
  try {
    form = await req.formData();
  } catch {
    return refuse(400, "bad_request", "Not a recording.");
  }
  const file = form.get("file");
  if (!(file instanceof Blob) || file.size > MAX_AUDIO) return refuse(400, "bad_request", "Not a recording.");
  const prompt = String(form.get("prompt") ?? "").slice(0, 200);
  let busy = false;
  for (const model of SPEECH_MODELS) {
    const out = new FormData();
    out.append("file", file, "speech.wav");
    for (const [k, v] of [["model", model], ["response_format", "json"], ["temperature", "0"], ["language", "en"], ["prompt", prompt]]) out.append(k, v);
    let answer: Response;
    try {
      answer = await fetchFn(`${GROQ}/audio/transcriptions`, { method: "POST", headers: { Authorization: `Bearer ${groq}` }, body: out });
    } catch {
      busy = true;
      continue;
    }
    if (answer.ok) return json(200, { text: String((await answer.json())?.text ?? "") });
    busy ||= answer.status === 429 || answer.status >= 500;
  }
  return busy ? refuse(429, "busy", "The free brain is busy. Try again in a minute.") : refuse(502, "upstream", "The AI company said no.");
}

export async function handle(req: Request, env: Env, take: Take, fetchFn: typeof fetch = fetch): Promise<Response> {
  const path = new URL(req.url).pathname.replace(/\/+$/, "");
  const install = INSTALL.exec(req.headers.get("authorization") ?? "")?.[1];
  if (!install) return refuse(401, "who", "This is for the Bofrot app.");
  if (req.method === "GET" && path.endsWith("/v1/models")) {
    return json(200, { object: "list", data: [{ id: "bofrot", object: "model", active: true }] });
  }
  const kind = req.method !== "POST" ? null : path.endsWith("/v1/chat/completions") ? "chat"
    : path.endsWith("/v1/audio/transcriptions") ? "speech" : null;
  if (!kind) return refuse(404, "where", "Nothing here.");
  let ok: boolean;
  try {
    ok = await allowed(req, install, kind, env, take);
  } catch {
    return refuse(503, "counting", "The free brain can't count right now. Try again in a minute.");
  }
  if (!ok) return refuse(429, "used_up", "That's today's free allowance used up. It resets tomorrow.");
  return kind === "chat" ? chat(req, env, fetchFn) : speech(req, env, fetchFn);
}

/** The real counter: a database function (../../migrations), called with the server's own key. */
export function databaseTake(env: Env, fetchFn: typeof fetch = fetch): Take {
  let key = env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  if (!key) {
    try {
      key = Object.values(JSON.parse(env.get("SUPABASE_SECRET_KEYS") ?? "{}"))[0] as string ?? "";
    } catch { /* no key: counting fails, and so the brain says no */ }
  }
  return async (who, kind, cap) => {
    const headers: Record<string, string> = { apikey: key, "Content-Type": "application/json" };
    if (key.startsWith("eyJ")) headers.Authorization = `Bearer ${key}`;
    const answer = await fetchFn(`${env.get("SUPABASE_URL")}/rest/v1/rpc/bofrot_take`, {
      method: "POST", headers, body: JSON.stringify({ p_who: who, p_kind: kind, p_cap: cap }),
    });
    if (!answer.ok) throw new Error(`count failed: ${answer.status}`);
    return (await answer.json()) === true;
  };
}

const deno = (globalThis as any).Deno;
if (deno?.serve) {
  const env: Env = deno.env;
  const take = databaseTake(env);
  deno.serve((req: Request) => handle(req, env, take));
}
