# Architecture: client, application server, provider boundary

```
 +--------------+      +---------------------------------------------------+      +----------------+
 |   CLIENT     |      |              APPLICATION SERVER (this code)        |      |   PROVIDER     |
 |              |      |                                                   |      |                |
 |  user at the | text |  chat.py   ->  service.py  ->  providers.py        | HTTPS|  OpenAI or     |
 |  terminal    +----->+  (CLI/UI)     validate prompt   mock | openai |     +----->+  Gemini API    |
 |              |      |               select provider    gemini adapter    |  +   |  (remote)      |
 |  never sees  |<-----+               retry per policy        |            | key  |                |
 |  any key     | one  |               normalise ChatResult    |            |      |  sees the key  |
 +--------------+ result              conversation.py (history, max 5)     |      |  in the request|
        |        +------------------------------+--------------------------+      +----------------+
        |                                       |
        |                              config.py reads API keys from
        |                              ENVIRONMENT VARIABLES (only place)
        |
   boundary 1: client / app server              boundary 2: app server / provider
```

## Which component holds the API key?
**The application server only.** It reads the key from an environment variable (`config.py`), keeps it in memory, and sends it to the provider in the request. The client (the user typing in the terminal) never sees it. It is never stored in source files, `evaluation.csv`, reports or Git.

In this project the CLI and the backend run in one local process, but they are separate layers: `chat.py` only handles the screen and input; `service.py`, `providers.py` and `config.py` own configuration, retries and the provider call. If this were turned into a web app, a browser or phone app would be the client and must never receive the key.

## Request flow
1. Client types a message.
2. `service.validate_prompt` rejects blank, non-text or oversized input (no provider call).
3. `providers.get_provider` rejects unknown names; for live providers `config.require_config` gives a clear local error if the key or model is missing (no network call).
4. The provider adapter is called. On 429/503 the service retries with backoff; on 401 it stops and points to configuration.
5. A normalised `ChatResult` (status, provider, mode, text, error kind, latency, token estimate, example cost) is returned and rendered. Only successful turns are added to the bounded history.
