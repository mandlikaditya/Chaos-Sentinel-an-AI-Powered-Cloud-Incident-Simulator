#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════
# Traffic Generator — sends continuous requests to the payment service
# Usage: ./generate-load.sh [requests_per_second] [duration_seconds]
# ═══════════════════════════════════════════════════════════════════

RPS=${1:-10}
DURATION=${2:-300}
URL=${3:-"http://localhost:30080"}

echo "🔥 Generating load: ${RPS} req/s for ${DURATION}s → ${URL}"
echo "   Press Ctrl+C to stop"
echo ""

DELAY=$(echo "scale=4; 1/$RPS" | bc 2>/dev/null || echo "0.1")
END=$((SECONDS + DURATION))
COUNT=0
ERRORS=0

while [ $SECONDS -lt $END ]; do
    # Mix of endpoints: 70% /load, 20% /health, 10% /error
    RAND=$((RANDOM % 10))
    if [ $RAND -lt 7 ]; then
        ENDPOINT="/load"
    elif [ $RAND -lt 9 ]; then
        ENDPOINT="/health"
    else
        ENDPOINT="/error"
    fi

    STATUS=$(curl -s -o /dev/null -w "%{http_code}" "${URL}${ENDPOINT}" --max-time 10 2>/dev/null || echo "000")
    COUNT=$((COUNT + 1))

    if [ "$STATUS" != "200" ]; then
        ERRORS=$((ERRORS + 1))
        echo -ne "\r  Requests: $COUNT | Errors: $ERRORS | Last: $ENDPOINT → $STATUS   "
    else
        echo -ne "\r  Requests: $COUNT | Errors: $ERRORS | Last: $ENDPOINT → $STATUS   "
    fi

    sleep "$DELAY" 2>/dev/null || sleep 0.1
done

echo ""
echo ""
echo "Done: $COUNT requests, $ERRORS errors ($(( ERRORS * 100 / COUNT ))% error rate)"
