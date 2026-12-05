#!/bin/bash
cd "$(dirname "$0")/backend" || exit 1
source .venv/bin/activate
PORT=${PORT:-8001}
URL="http://127.0.0.1:$PORT/?autoplay=1"

# ওই পোর্টে আগের কোনো সার্ভার চলতে থাকলে বন্ধ করে দেয়
lsof -ti tcp:$PORT | xargs kill 2>/dev/null

uvicorn kintsugi.main:app --port $PORT &
SERVER_PID=$!
trap "kill $SERVER_PID 2>/dev/null" EXIT INT TERM

# সার্ভার তৈরি না হওয়া পর্যন্ত অপেক্ষা
for i in {1..40}; do
  curl -s -o /dev/null "http://127.0.0.1:$PORT/" && break
  sleep 0.5
done

open -a "Google Chrome" "$URL" || open "$URL"
wait $SERVER_PID
