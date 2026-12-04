# Currency Converter AI Agent

A small LangChain agent that converts currencies from plain-language questions, such as *"Convert 100 USD to INR"* or *"What was 50 euros in pounds on 15 January 2025?"*. The model works out the amount, the currencies and the date; a Python tool fetches the real exchange rate, so rates are never guessed. You can chat with it in the **browser** (FastAPI) or in the **terminal**.

## How it works

```
Your question ──► agent (LangChain create_agent, Groq model)
                     │  works out amount, ISO codes (euros → EUR), optional date
                     ▼
                  convert_currency tool ──► Frankfurter API (free, no key)
                     │  rate + rate date
                     ▼
                  formatted answer in the browser chat or the terminal
```

| Part | Technology |
|---|---|
| Agent | LangChain 1.x `create_agent` (LangGraph underneath), keeps the last 20 messages so follow-ups like "and in euros?" work |
| LLM | Groq (default), OpenRouter, Hugging Face or Ollama, all OpenAI-compatible |
| Exchange rates | [Frankfurter API](https://frankfurter.dev): free, no API key. Reference rates published by the European Central Bank and other central banks, updated on working days |
| Browser UI | FastAPI + Jinja2 template (`web.py`, `templates/index.html`) |
| Terminal UI | `rich` (panels, Markdown, spinner) |

## The tool

`convert_currency(amount, from_currency, to_currency, date=None)` in `currency_convertor_tool.py`:

- `amount` must be greater than zero. Amounts use `Decimal` for accurate money maths, and results are rounded to 2 decimal places.
- Currency codes are three-letter ISO codes (`USD`, `INR`, `EUR`, `GBP`, ...). Lower case is accepted.
- `date` (optional, `YYYY-MM-DD`) gives a historical rate. Without it, the latest rate is used.
- The answer shows the original amount, converted amount, exchange rate, rate date and source.

These are **reference rates**: banks and money-transfer services add their own margin, so the amount you actually receive will differ.

## Setup (once, in cmd)

```cmd
cd /d "C:\Users\KartikSarraf\python-projects\currency convertor"
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
copy .env.example .env
notepad .env
```

In `.env`, set `GROQ_API_KEY` (free key from console.groq.com) and optionally `MODEL`. The folder name contains a space, so keep the quotes in `cd`.

Use Python 3.11–3.13. Python 3.15 on this laptop has a broken pip, so don't create the venv with it.

## Run

### Browser chat (FastAPI)

```cmd
cd /d "C:\Users\KartikSarraf\python-projects\currency convertor"
.venv\Scripts\python.exe -m uvicorn web:app --port 8000
```

Then open http://127.0.0.1:8000.
- Each browser tab is its own conversation. Click **New chat** to start over.
- Press Ctrl+C in cmd to stop the server.
- If port 8000 is already in use by another agent, use `--port 8001`.

| Endpoint | Purpose |
|---|---|
| `GET /` | Chat page (`templates/index.html`) |
| `POST /api/chat` | `{session_id, message}` → `{answer}` (or `{error}`) |
| `POST /api/reset` | `{session_id}` → forgets that chat |
| `GET /api/info` | Model in use |
| `GET /docs` | FastAPI's interactive API docs |

### Terminal

```cmd
cd /d "C:\Users\KartikSarraf\python-projects\currency convertor"
.venv\Scripts\python.exe main.py
```

Type `exit` to quit.

### Example questions

- `Convert 100 USD to INR`, then `and in euros?`
- `How much is 2500 rupees in dollars?`
- `50 EUR to GBP on 2025-01-15`
- `What is 1 dollar in yen?`

## Models and limits

Default: Groq `qwen/qwen3.8-27b`. Also good: `openai/gpt-oss-20b`, `openai/gpt-oss-120b`. Set `MODEL=` in `.env`, or run `set MODEL=openai/gpt-oss-20b` in cmd for one session.

Groq's free tier allows 200,000 tokens per day **per model**, shared with everything else that uses the same key (the calculator and Appian reviewer agents too). If you see "Today's free token limit for this model is used up", switch model or wait. The agent paces its requests and retries once if a model sends a malformed tool call.

The Frankfurter API needs internet access but no key. If it can't be reached, the tool returns "Currency API error" and the agent explains it.

## Settings (`.env`)

| Setting | Default | Purpose |
|---|---|---|
| `PROVIDER` | groq | `groq`, `openrouter`, `huggingface` or `ollama` |
| `MODEL` | provider default | Model id |
| `GROQ_API_KEY` / `OPENROUTER_API_KEY` / `HF_TOKEN` | | Key for your provider |
| `REQUESTS_PER_MINUTE` | 12 on Groq | Request pacing |
| `MAX_OUTPUT_TOKENS` | 900 (Qwen on Groq), 3000 (gpt-oss) | Answer length cap |
| `REASONING_EFFORT` | medium (gpt-oss) | `low` is faster |

| `BASE_URL` | | Point at any other OpenAI-compatible server |

For Ollama, also run `uv pip install --python .venv\Scripts\python.exe langchain-ollama`.

## Troubleshooting

| Message | What to do |
|---|---|
| `Currency API error: ... 404` or `422` | A currency code isn't supported, or there's no rate for that date. Check the code (for example `INR`, not `RS`) |
| `Currency API error: ... ConnectionError / Timeout` | No internet access to `api.frankfurter.dev`. Check your connection or proxy |
| `Error: Date must be in YYYY-MM-DD format.` | Give the date like `2025-01-15` |
| `Today's free token limit for this model is used up` | Switch model (`MODEL=openai/gpt-oss-20b`) or wait until the limit resets |
| `The API key was rejected` | Check `GROQ_API_KEY` in `.env` |
| Browser page doesn't load | Check that the uvicorn command is still running and that you opened the same port |
| `[Errno 10048] ... address already in use` | Another app uses port 8000: stop it, or run with `--port 8001` |

## Files

| File | Purpose |
|---|---|
| `main.py` | Agent setup, terminal chat loop, conversation history, LaTeX clean-up, friendly errors |
| `web.py` | FastAPI browser chat: chat, reset and info endpoints; one history per browser tab |
| `templates/index.html` | Chat page (chat bubbles, Markdown answers, light/dark theme) |
| `currency_convertor_tool.py` | `convert_currency` tool (Frankfurter API) |
| `prompts.py` | System prompt |
| `config.py` | Provider presets, model, rate limiting, retries |
| `requirements.txt` | Dependencies |
| `.env.example` | Template for `.env` (keys stay out of git) |

`.env` is listed in `.gitignore`. Never commit it.
