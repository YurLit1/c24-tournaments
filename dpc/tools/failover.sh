#!/bin/sh
set -eu
BASE=${BASE:-http://localhost:8000}
AUTH="Authorization: Bearer ${API_TOKEN:-dev-token}"
MODE=${1:-stop}

state() { curl -s "$BASE/v1/coordinator" -H "$AUTH"; }
field() { state | sed -n "s/.*\"$1\":\"\{0,1\}\([^,\"}]*\).*/\1/p"; }

owner=$(field owner)
generation=$(field generation)
echo "owner $owner, generation $generation"

start=$(date +%s.%N)
if [ "$MODE" = pause ]; then
  docker compose pause "$owner" >/dev/null 2>&1
else
  docker compose stop "$owner" >/dev/null 2>&1
fi

while :; do
  now_owner=$(field owner)
  if [ -n "$now_owner" ] && [ "$now_owner" != "null" ] && [ "$now_owner" != "$owner" ]; then
    break
  fi
  sleep 0.2
done
end=$(date +%s.%N)
echo "new owner $now_owner, generation $(field generation), after $(awk "BEGIN { printf \"%.1f\", $end - $start }") s"

if [ "$MODE" = pause ]; then
  sleep 3
  docker compose unpause "$owner" >/dev/null 2>&1
  sleep 6
  docker compose logs --since 15s "$owner" | grep -E "assignment.rejected|role.lost" | head -3
else
  docker compose start "$owner" >/dev/null 2>&1
fi
curl -s "$BASE/v1/history/check" -H "$AUTH"
echo
