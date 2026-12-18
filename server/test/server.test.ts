// Run with: node --test server/test/   (Node 22.18 or newer)
import assert from "node:assert/strict";
import { test } from "node:test";
import { databaseTake, handle, type Env, type Take } from "../supabase/functions/bofrot/index.ts";

const ID = "Bearer bofrot-" + "a1".repeat(16);
const BASE = "https://x.supabase.co/functions/v1/bofrot/v1";
const env = (values: Record<string, string>): Env => ({ get: (k) => values[k] });
const KEYS = env({ GROQ_API_KEY: "groq-test", GEMINI_API_KEY: "gemini-test" });

function counter(caps: Record<string, number> = {}) {
  const used = new Map<string, number>();
  const take: Take = async (who, kind, cap) => {
    const n = (used.get(who + kind) ?? 0) + 1;
    used.set(who + kind, n);
    return n <= Math.min(cap, caps[who.slice(0, 2)] ?? Infinity);
  };
  return { take, used };
}

/** A pretend AI company: answers by URL, remembers what it was sent. */
function upstream(answer: (url: string, body: any) => Response) {
  const sent: { url: string; auth: string; body: any }[] = [];
  const fetchFn = (async (url: string, init: RequestInit) => {
    const body = typeof init.body === "string" ? JSON.parse(init.body) : init.body;
    sent.push({ url, auth: String((init.headers as any).Authorization), body });
    return answer(url, body);
  }) as typeof fetch;
  return { fetchFn, sent };
}

const ok = (text: string) => new Response(JSON.stringify({ choices: [{ message: { content: text } }] }), { status: 200 });
const chatReq = (body: unknown, headers: Record<string, string> = {}) =>
  new Request(`${BASE}/chat/completions`, { method: "POST", headers: { authorization: ID, "x-forwarded-for": "1.2.3.4", ...headers }, body: JSON.stringify(body) });
const hello = { model: "bofrot", messages: [{ role: "user", content: "hi" }], max_completion_tokens: 9000 };

test("only the app may use it", async () => {
  const { take, used } = counter();
  for (const auth of ["", "Bearer gsk_somebodys", "Bearer bofrot-short"]) {
    const r = await handle(new Request(`${BASE}/models`, { headers: { authorization: auth } }), KEYS, take);
    assert.equal(r.status, 401);
  }
  assert.equal(used.size, 0);
});

test("models list says bofrot, and costs nothing", async () => {
  const { take, used } = counter();
  const r = await handle(new Request(`${BASE}/models`, { headers: { authorization: ID } }), KEYS, take);
  assert.equal((await r.json()).data[0].id, "bofrot");
  assert.equal(used.size, 0);
});

test("chat goes to Groq with the server's key, tokens capped, nothing extra passed on", async () => {
  const { fetchFn, sent } = upstream(() => ok("[happy] Hello!"));
  const r = await handle(chatReq({ ...hello, tools: [{ evil: true }], model: "something-expensive" }), KEYS, counter().take, fetchFn);
  assert.equal(r.status, 200);
  assert.equal((await r.json()).choices[0].message.content, "[happy] Hello!");
  assert.equal(sent.length, 1);
  assert.match(sent[0].url, /api\.groq\.com/);
  assert.equal(sent[0].auth, "Bearer groq-test");
  assert.equal(sent[0].body.model, "openai/gpt-oss-120b");
  assert.equal(sent[0].body.max_completion_tokens, 2500);
  assert.equal(sent[0].body.tools, undefined);
});

test("retired models are skipped, and Gemini takes over when Groq is busy", async () => {
  const { fetchFn, sent } = upstream((url, body) =>
    url.includes("groq") ? new Response("", { status: body.model === "openai/gpt-oss-120b" ? 404 : 429 }) : ok("from gemini"));
  const r = await handle(chatReq(hello), KEYS, counter().take, fetchFn);
  assert.equal((await r.json()).choices[0].message.content, "from gemini");
  assert.match(sent.at(-1)!.url, /generativelanguage/);
  assert.equal(sent.at(-1)!.auth, "Bearer gemini-test");
  assert.equal(sent.at(-1)!.body.max_tokens, 2500);
});

test("everyone busy: 429 busy (the app says 'ask again in a minute')", async () => {
  const { fetchFn } = upstream(() => new Response("", { status: 429 }));
  const r = await handle(chatReq(hello), KEYS, counter().take, fetchFn);
  assert.equal(r.status, 429);
  assert.equal((await r.json()).error.code, "busy");
});

test("daily allowance per install, then per network", async () => {
  const { fetchFn } = upstream(() => ok("hi"));
  const { take } = counter({ "i:": 2 });
  const codes = [];
  for (let i = 0; i < 3; i++) codes.push((await handle(chatReq(hello), KEYS, take, fetchFn)).status);
  assert.deepEqual(codes, [200, 200, 429]);
  const last = await handle(chatReq(hello), KEYS, take, fetchFn);
  assert.match(await last.text(), /used_up/);

  const net = counter({ "n:": 1 });
  assert.equal((await handle(chatReq(hello), KEYS, net.take, fetchFn)).status, 200);
  const other = "Bearer bofrot-" + "b2".repeat(16);
  assert.equal((await handle(chatReq(hello, { authorization: other }), KEYS, net.take, fetchFn)).status, 429);
  assert.equal((await handle(chatReq(hello, { authorization: other, "x-forwarded-for": "5.6.7.8" }), KEYS, net.take, fetchFn)).status, 200);
  assert.ok(![...net.used.keys()].some((k) => k.includes("1.2.3.4")), "network addresses are hashed");
});

test("nonsense and huge requests are turned away before anything is spent upstream", async () => {
  const { fetchFn, sent } = upstream(() => ok("hi"));
  for (const body of [{}, { messages: [] }, { messages: [{ role: "tool", content: "x" }] },
    { messages: [{ role: "user", content: "x".repeat(70_000) }] }, { messages: Array(100).fill({ role: "user", content: "x" }) }]) {
    assert.equal((await handle(chatReq(body), KEYS, counter().take, fetchFn)).status, 400);
  }
  assert.equal(sent.length, 0);
});

test("not set up yet, or can't count: says so, spends nothing", async () => {
  const { fetchFn, sent } = upstream(() => ok("hi"));
  assert.equal((await handle(chatReq(hello), env({}), counter().take, fetchFn)).status, 503);
  const broken: Take = async () => { throw new Error("db down"); };
  assert.equal((await handle(chatReq(hello), KEYS, broken, fetchFn)).status, 503);
  assert.equal(sent.length, 0);
});

test("speech goes to Groq's Whisper", async () => {
  const { fetchFn, sent } = upstream(() => new Response(JSON.stringify({ text: "hey bofrot" }), { status: 200 }));
  const form = new FormData();
  form.append("file", new Blob([new Uint8Array(3200)], { type: "audio/wav" }), "speech.wav");
  form.append("model", "whatever");
  form.append("prompt", "Hey Bofrot,");
  const req = new Request(`${BASE}/audio/transcriptions`, { method: "POST", headers: { authorization: ID }, body: form });
  const r = await handle(req, KEYS, counter().take, fetchFn);
  assert.deepEqual(await r.json(), { text: "hey bofrot" });
  assert.match(sent[0].url, /audio\/transcriptions/);
  assert.equal((sent[0].body as FormData).get("model"), "whisper-large-v3-turbo");
});

test("the database counter is called with the server's own key", async () => {
  const calls: any[] = [];
  const fetchFn = (async (url: string, init: RequestInit) => {
    calls.push({ url, headers: init.headers, body: JSON.parse(String(init.body)) });
    return new Response("true", { status: 200 });
  }) as typeof fetch;
  const take = databaseTake(env({ SUPABASE_URL: "https://x.supabase.co", SUPABASE_SERVICE_ROLE_KEY: "eyJtest" }), fetchFn);
  assert.equal(await take("everyone", "chat", 10), true);
  assert.equal(calls[0].url, "https://x.supabase.co/rest/v1/rpc/bofrot_take");
  assert.deepEqual(calls[0].body, { p_who: "everyone", p_kind: "chat", p_cap: 10 });
  assert.equal(calls[0].headers.Authorization, "Bearer eyJtest");
});

test("an empty answer (all thinking, no words) moves on to the next model", async () => {
  const { fetchFn, sent } = upstream((url, body) => ok(body.model === "openai/gpt-oss-120b" ? "" : "words"));
  const r = await handle(chatReq(hello), KEYS, counter().take, fetchFn);
  assert.equal((await r.json()).choices[0].message.content, "words");
  assert.equal(sent.length, 2);
});
