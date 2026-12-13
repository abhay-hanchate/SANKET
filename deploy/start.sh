#!/bin/sh
# Routing engine in the background (restarted if it dies), API in front on Render's port.
(cd /app/routing && while true; do
  java -Xms64m -Xmx200m -XX:+UseSerialGC -jar graphhopper-web-11.1.jar server config.yml
  sleep 5
done) &
cd /app/backend && exec uvicorn app:app --host 0.0.0.0 --port "${PORT:-10000}"
