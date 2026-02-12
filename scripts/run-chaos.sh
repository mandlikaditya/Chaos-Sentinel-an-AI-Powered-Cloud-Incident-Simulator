#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════
# Run all chaos experiments sequentially with monitoring between each
# ═══════════════════════════════════════════════════════════════════
set -e

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

log()  { echo -e "${GREEN}[✓]${NC} $1"; }
info() { echo -e "${BLUE}[→]${NC} $1"; }
warn() { echo -e "${YELLOW}[!]${NC} $1"; }

CHAOS_DIR="$(dirname "$0")/../chaos"
WAIT_BETWEEN=30  # seconds between experiments

show_pod_status() {
    echo ""
    echo "Pod Status:"
    kubectl get pods -n production -o wide 2>/dev/null || echo "  (unable to get pods)"
    echo ""
}

run_experiment() {
    local file=$1
    local name=$2
    local duration=$3

    echo ""
    echo "════════════════════════════════════════════════"
    info "EXPERIMENT: $name"
    echo "════════════════════════════════════════════════"

    show_pod_status

    info "Applying $file..."
    kubectl apply -f "$CHAOS_DIR/$file" 2>/dev/null || {
        warn "Failed to apply $file — Chaos Mesh may not be installed"
        warn "Skipping experiment. Install Chaos Mesh first: helm install chaos-mesh chaos-mesh/chaos-mesh -n chaos-mesh --create-namespace"
        return
    }
    log "Experiment started"

    info "Monitoring for ${duration}s..."
    local elapsed=0
    while [ $elapsed -lt $duration ]; do
        sleep 10
        elapsed=$((elapsed + 10))
        echo -n "  [$elapsed/${duration}s] "
        # Quick health check
        kubectl get pods -n production --no-headers 2>/dev/null | awk '{print $1": "$3" (restarts:"$4")"}'
    done

    show_pod_status

    info "Cleaning up experiment..."
    kubectl delete -f "$CHAOS_DIR/$file" 2>/dev/null || true
    log "Experiment complete"

    if [ $WAIT_BETWEEN -gt 0 ]; then
        info "Waiting ${WAIT_BETWEEN}s for system to stabilize..."
        sleep $WAIT_BETWEEN
    fi
}

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "  💥 Cloud Incident Simulator — Chaos Experiment Runner"
echo "═══════════════════════════════════════════════════════════"
echo ""

# Pre-flight check
info "Checking cluster connectivity..."
kubectl get ns production &>/dev/null || { echo "Namespace 'production' not found. Run setup.sh first."; exit 1; }
log "Cluster ready"

# Run all 5 experiments
run_experiment "pod-kill.yaml"      "1/5: Pod Kill"       60
run_experiment "cpu-stress.yaml"    "2/5: CPU Stress"     120
run_experiment "memory-stress.yaml" "3/5: Memory Stress"  90
run_experiment "network-delay.yaml" "4/5: Network Delay"  120
run_experiment "packet-loss.yaml"   "5/5: Packet Loss"    60

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "  ✅  All experiments complete!"
echo "  Check the AI Dashboard for analysis and postmortem."
echo "═══════════════════════════════════════════════════════════"
