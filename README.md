# Aigent Crypto

Cross-platform Flutter client (Android/Windows) and dependency-free Python market-analysis API. The included screens are based on the supplied reference: dark dashboard, exchange/timeframe selection, signal card, team-vote panel, and candle chart.

## Current scope

- Public OHLCV data from Binance Spot and Bybit Spot.
- Rule-based trend, momentum, and risk roles with a consensus manager.
- Signal-only analysis and a UI-only PAPER selector.
- No authenticated exchange operations, live order placement, LLM provider, or durable paper portfolio is enabled in this starter version. Do not treat signals as investment advice.
- API keys are not required for public market-data calls. Never put exchange or model keys in source code or commit them.

## Run the API

```bash
PYTHONPATH=backend python -m ai_trader.server
```

The service binds to `127.0.0.1:8765` by default. Example:

```text
http://127.0.0.1:8765/api/signals?symbol=BTCUSDT&exchange=binance&interval=15m
```

For a mobile device, use a trusted backend host reachable from that device; do not expose this development server directly to the public internet.

## Build the client

CI uses Flutter 3.35.5. Install that version or newer and generate native platform folders from the client directory:

```bash
cd client
flutter create --platforms=android,windows --project-name=new_app_ai_trader .
flutter run
```

The GitHub Actions workflow builds an Android APK and Windows release executable on pushes to `main` and version tags, and runs Python compilation and unit tests. Artifacts are attached to the workflow run.

## Required GitHub access

For this repository only, grant the coding session repository-scoped **Contents: read/write** and **Workflows: read/write** (to add or edit Actions files). **Actions: read** is sufficient to inspect build results. No account-wide administrator access, personal access token, exchange credentials, or Actions secrets access is required. Add any future runtime keys yourself through an appropriate secret store after secure backend storage is implemented.
