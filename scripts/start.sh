#!/usr/bin/env bash
set -euo pipefail

find_free_port() {
  local port
  for port in $(seq 8000 8010); do
    if ! ss -tln | awk '{print $4}' | grep -qE "(:|\\.)${port}$"; then
      echo "$port"
      return 0
    fi
  done
  echo "No free port found in range 8000-8010" >&2
  return 1
}

export WEB_PORT="${WEB_PORT:-$(find_free_port)}"
echo "Starting CourseMarket stack on http://localhost:${WEB_PORT} ..."
docker compose up -d --build "$@"
echo "Stack started! Web/API: http://localhost:${WEB_PORT} | Flower: http://localhost:${FLOWER_PORT:-5555}"

