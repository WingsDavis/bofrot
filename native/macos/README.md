# Optional Offline Whisper Dictation on macOS

Bofrot on macOS normally uses its existing hosted speech service (Bofrot shared
or your Groq key). If you want
**offline, no-key speech-to-text** on Apple Silicon, `mac/voice.py` can optionally
load a locally compiled `libBofrotWhisperDecode.dylib` (`whisper.cpp`) and a
verified per-user **Whisper Large v3 Turbo Q5** model (`574 MB`).

No model weights are bundled in git or the app bundle, and nothing is downloaded
automatically. Standard builds also don’t include the optional decoder; model
verification alone does not make offline voice ready.

## 1. Build `libBofrotWhisperDecode.dylib`

Create the destination folder as your user with `mkdir -p -m 700 "$HOME/Library/Application Support/Bofrot/Speech Models"`.

From a verified local `whisper.cpp` checkout (`96ec4d9823e9d0211944172da35f9f29134af990`)
built as static CPU/Accelerate archives (`BUILD_SHARED_LIBS=OFF`, `GGML_METAL=OFF`,
`WHISPER_CURL=OFF`, `WHISPER_BUILD_SERVER=OFF`, `WHISPER_SDL2=OFF`, `GGML_RPC=OFF`):

```sh
/bin/bash native/macos/build_whisper_decode.sh /path/to/whisper-build \
    "$HOME/Library/Application Support/Bofrot/Speech Models/libBofrotWhisperDecode.dylib"
```

You can also point `BOFROT_WHISPER_LIB` to the dylib path, or place it at
`Bofrot.app/Contents/Frameworks/libBofrotWhisperDecode.dylib` before signing a
custom app bundle. The decoder is arm64, for macOS 14.4 or later.

## 2. Install & Verify the Model

`mac/speech_model.py` pins the exact URL, byte size (`574,041,195`), and SHA-256
(`394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2`) of
`ggml-large-v3-turbo-q5_0.bin`, saving it privately (`0700` folder / `0400` file)
under `~/Library/Application Support/Bofrot/Speech Models/`.
In **Settings → Voice → Offline speech model**, confirm the download or verify an
existing model. Then select **Use on-device dictation only**. Both the chat mic
and push-to-talk use the local backend; wake word and hands-free follow-up are
paused while this is selected. Bofrot never falls back to cloud dictation in
this mode, even when the decoder or model is missing. The existing AI chat
provider is unchanged: after dictation, ordinary AI chat may still send text
according to that setting.
