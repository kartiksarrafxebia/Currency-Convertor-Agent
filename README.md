# Currency Converter AI Agent

A small LangChain agent that converts currencies from plain-language questions, such as *"Convert 100 USD to INR"* or *"How much is 50 euros in pounds?"*. It always uses **today's** exchange rate. The model works out the amount and the currencies; a Python tool checks the codes and fetches the real rate, so rates are never guessed. Historical rates, cryptocurrencies, financial advice and off-topic requests get the reply **"I can't help with that."** You can chat with it in the **browser** (FastAPI) or in the **terminal**.

## How it works

```
Your question ──► agent (LangChain create_agent, Groq model)
                     │  works out amount and ISO codes (euros → EUR)
                     ▼
                  convert_currency tool ──► checks the codes against Frankfurter's currency list
                     │                     ──► Frankfurter API (free, no key): today's rate
                     │  rate + rate date
                     ▼
                  formatted answer in the browser chat or the terminal
```

| Part | Technology |
|---|---|
| Agent | LangChain 1.x `create_agent` (LangGraph underneath), keeps the last 10 questions and answers (20 messages) so follow-ups like "and in euros?" work |
| LLM | Groq (default), OpenRouter, Hugging Face or Ollama, all OpenAI-compatible |
| Exchange rates | [Frankfurter API](https://frankfurter.dev): free, no API key. Reference rates published by the European Central Bank and other central banks, updated on working days |
| Browser UI | FastAPI + Jinja2 template (`web.py`, `templates/index.html`) |
| Terminal UI | `rich` (panels, Markdown, spinner) |

## The tool

`convert_currency(amount, from_currency, to_currency)` in `currency_convertor_tool.py` uses **today's (latest) rate only**: there is no date argument.

- `amount` must be greater than zero. Amounts use `Decimal` for accurate money maths, and results are rounded to 2 decimal places.
- Currency codes are three-letter ISO codes (`USD`, `INR`, `EUR`, `GBP`, ...). Lower case is accepted.
- Codes are checked against Frankfurter's list of supported currencies (fetched once a day). `100 ABC to USD` and `100 ABC to ABC` both get "'ABC' is not a supported currency code"; `RS` gets "not a valid currency code". If the list can't be fetched, only the three-letter format is checked.
- Cryptocurrencies (BTC, ETH, …) and precious metals (gold `XAU`, silver `XAG`) are in Frankfurter's list but are refused in code with "I can't help with that."
- Network problems, an unknown currency pair and unexpected API replies each get their own plain message. The API's web address and raw error text are never shown.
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
- Several people (or tabs) can ask at the same time: each chat has its own lock, so one question never makes other users wait.
- Messages can be up to 4,000 characters. Longer text stays in the box with a message, and an empty box or a message of only spaces asks you to type a question.
- Without an API key the page still opens; your first question explains what to add.
- Press Ctrl+C in cmd to stop the server.
- If port 8000 is already in use by another agent, use `--port 8001`.

| Endpoint | Purpose |
|---|---|
| `GET /` | Chat page (`templates/index.html`) |
| `POST /api/chat` | `{session_id, message}` → `{answer}` (or `{error}`). Invalid input returns 422 with a one-sentence `detail` |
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
- `50 EUR to GBP on 2025-01-15` → "I can't help with that. I can only convert at today's exchange rate."
- `100 BTC to USD`, `Should I buy dollars now?` → "I can't help with that."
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
| `MODEL_TIMEOUT` | 20 | Seconds to wait for one model reply |
| `MODEL_RETRIES` | 2 | Retries after a timeout or rate limit. With the defaults a stuck request fails within about a minute |

For Ollama, also run `uv pip install --python .venv\Scripts\python.exe langchain-ollama`.

## Troubleshooting

| Message | What to do |
|---|---|
| `... is not a supported currency code` / `not a valid currency code` | Check the code (for example `INR`, not `RS`) |
| `No exchange rate is available for ...` | Frankfurter has no rate for that pair today |
| `The exchange-rate service could not be reached` / `did not respond in time` | No internet access to `api.frankfurter.dev`. Check your connection or proxy |
| `The exchange-rate service sent an unexpected reply` | Frankfurter returned something unusual. Try again later |
| `The model didn't answer in time` | Groq was slow or busy. Ask again; raise `MODEL_TIMEOUT` if it keeps happening |
| `Today's free token limit for this model is used up` | Switch model (`MODEL=openai/gpt-oss-20b`) or wait until the limit resets |
| `The API key was rejected` | Check `GROQ_API_KEY` in `.env` |
| Browser page doesn't load | Check that the uvicorn command is still running and that you opened the same port |
| `[Errno 10048] ... address already in use` | Another app uses port 8000: stop it, or run with `--port 8001` |

## Files

| File | Purpose |
|---|---|
| `main.py` | Agent setup, terminal chat loop, conversation history (questions and final answers only), LaTeX clean-up, friendly errors |
| `web.py` | FastAPI browser chat: chat, reset and info endpoints; one history and lock per browser tab; readable 422 errors |
| `templates/index.html` | Chat page (chat bubbles, Markdown answers, light/dark theme) |
| `currency_convertor_tool.py` | `convert_currency` tool: code checks, crypto/metal refusal, Frankfurter API (today's rate) |
| `prompts.py` | System prompt |
| `config.py` | Provider presets, model, rate limiting, retries |
| `requirements.txt` | Dependencies |
| `.env.example` | Template for `.env` (keys stay out of git) |

`.env` is listed in `.gitignore`. Never commit it.
