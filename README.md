# Aigent Crypto

Flutter app for Android and Windows with a Python service for crypto-market analysis, a Gemini analysis team, and read-only exchange connections.

## What is and is not enabled

- Signal analysis uses closed OHLCV candles, common indicators, three Gemini analyst roles, and a manager that rejects non-unanimous AI votes. Without a Gemini key, clearly labeled rule-based analysis remains available.
- The in-app assistant uses Gemini when configured. API quota and regional availability depend on the user's Google AI Studio account.
- Historical backtests replay the current rule-based EMA 9/21 + RSI 14 signal policy over up to 500 candles, with one-candle outcomes and an assumed 5 bps fee per side. They assume entry at the signal candle close, treat overlapping signals independently, and exclude spread, slippage, funding, sizing, and execution effects; they are not portfolio-performance claims.
- Public candles and signals are supported through CCXT adapters for Binance, Toobit, and LBank. BTCC is shown as unsupported because no verified adapter/API contract was found.
- The Settings page can connect Binance Spot/USDT perpetual, Toobit Spot/USDT perpetual, and LBank Spot accounts for balance viewing. LBank derivatives account access is not exposed as supported.
- Exchange keys are submitted only to the user's HTTPS service, verified with a balance-only call, encrypted at rest using Fernet, and never returned by the API. Create read-only API keys; do not enable trading or withdrawal permissions.
- Order placement and automated trading are intentionally disabled. The UI is signal-only; it does not simulate or claim a persistent paper portfolio. Never treat a signal as financial advice or a promise of profit.

## Secure single-user VPS deployment

Use a Linux VPS with Docker Compose and a DNS name pointing at it. Allow inbound TCP ports 80/443 (and optionally UDP 443) for Caddy-managed HTTPS. Do not expose port 8765 publicly.

```bash
cp .env.example .env
python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
python3 -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

Put the first generated value in `AIGENT_ACCESS_TOKEN`, the Fernet value in `AIGENT_ENCRYPTION_KEY`, and set `AIGENT_DOMAIN` to the VPS DNS name in `.env`. Add a Google AI Studio API key to `GEMINI_API_KEY` if Gemini is desired. Keep `.env` private and backed up securely; loss of the encryption key makes saved exchange credentials unreadable.

Start and inspect the service:

```bash
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 app caddy
```

Set the Android/Windows app's service URL to `https://<your-domain>` and enter the access token in Settings. The API container is private to the Compose network; Caddy terminates HTTPS. Exchange credentials are not required for public market analysis.

## Local API and tests

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements-lock.txt
PYTHONPATH=backend .venv/bin/python -m ai_trader.server
PYTHONPATH=backend .venv/bin/python -m unittest discover -s backend/tests -v
```

The local server defaults to `127.0.0.1:8765`. Set `AIGENT_ACCESS_TOKEN` to a random value of at least 32 characters and `AIGENT_ENCRYPTION_KEY` before using authenticated settings, chat, or server startup.

## Flutter builds

CI uses Flutter 3.35.5, runs `flutter analyze` and widget tests, builds the Android APK and Windows release executable, and runs Python compile/tests. Build artifacts are attached to GitHub Actions workflow runs for pushes, version tags, and manual dispatch.

```bash
cd client
flutter create --platforms=android,windows --project-name=new_app_ai_trader .
flutter pub get
flutter run
```

The generated native platform folders are CI/local build outputs and are intentionally not committed.
