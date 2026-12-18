# Bofrot's free shared brain

So people can chat with Bofrot without getting their own AI key. The app sends its chat and
speech requests to this small server, which passes them on to Groq (or Gemini) with the
owner's key. The key lives only on the server, as a secret.

- Each install gets a daily allowance (150 chats, 150 voice clips), each network 400, and
  everyone together a total, so nobody can use it all up.
- Nothing anyone says is stored or logged. The database only holds counts, and network
  addresses are hashed before they are counted.
- If Groq is busy or out of its limit, and a Gemini key is set, it uses Gemini instead.

## Setting it up (about 10 minutes)

1. Make a free account at supabase.com and create a new project.
2. **SQL Editor**: paste everything in `supabase/migrations/20261218000000_bofrot.sql` and run it.
3. **Edge Functions > Deploy a new function > Via editor**: name it `bofrot`, paste
   everything in `supabase/functions/bofrot/index.ts`, and deploy.
4. Open the function's **Details** and switch **Verify JWT** off. The app signs in with
   its own install ID instead.
5. **Edge Functions > Secrets**: add `GROQ_API_KEY` (from console.groq.com/keys).
   Optional: `GEMINI_API_KEY` (from aistudio.google.com/apikey) as a backup, `SALT` (any
   random text), and `DAILY_CHATS` / `DAILY_SPEECH` to change the total for everyone.
6. Put the function's address (`https://<project>.supabase.co/functions/v1/bofrot`) in
   `SERVER` in `brain/shared.py`.

To try an app against your own server without changing the code, set the environment
variable `BOFROT_SERVER` to that address.

## Tests

    node --test server/test/server.test.ts

`node server/test/serve_local.ts 8787` runs it on this computer with a pretend AI behind
it, for testing the app (`BOFROT_SERVER=http://127.0.0.1:8787/functions/v1/bofrot`).
