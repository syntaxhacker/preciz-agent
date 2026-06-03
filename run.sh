#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -f .env ]; then
  echo "ERROR: .env file not found. Copy .env.example to .env and fill in your credentials."
  echo "  cp .env.example .env"
  exit 1
fi

if [ ! -d venv ]; then
  echo "Setting up virtual environment..."
  python3 -m venv venv
  ./venv/bin/pip install -q -r requirements.txt
fi

echo "Starting Reddit Investor Summary..."
echo "  - Get Reddit creds: https://www.reddit.com/prefs/apps"
echo "  - Get OpenRouter key: https://openrouter.ai/keys"
echo ""
exec ./venv/bin/streamlit run main.py
