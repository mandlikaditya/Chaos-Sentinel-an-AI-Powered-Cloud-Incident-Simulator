#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════
# Cloud Incident Simulator — Cleanup Script
# ═══════════════════════════════════════════════════════════════════

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log()  { echo -e "${GREEN}[✓]${NC} $1"; }
warn() { echo -e "${YELLOW}[!]${NC} $1"; }
info() { echo -e "${GREEN}[→]${NC} $1"; }

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "  🧹  Cloud Incident Simulator — Cleanup/Teardown"
echo "═══════════════════════════════════════════════════════════"
echo ""

read -p "Are you sure you want to delete all simulator resources? [y/N]: " confirm
if [[ "$confirm" != "y" && "$confirm" != "Y" ]]; then
    echo "Aborted."
    exit 0
fi

# ── Step 1: Remove Helm Charts (if any) ──────────────────────────
if command -v helm &> /dev/null; then
    info "Uninstalling Helm releases..."
    
    # Uninstall Chaos Mesh
    if helm list -n chaos-mesh | grep -q chaos-mesh; then
        helm uninstall chaos-mesh -n chaos-mesh
        log "Chaos Mesh uninstalled"
    fi

    # Uninstall Prometheus
    if helm list -n monitoring | grep -q prometheus; then
        helm uninstall prometheus -n monitoring
        log "Prometheus stack uninstalled"
    fi
else
    warn "Helm not found, skipping Helm uninstall steps."
fi

# ── Step 2: Delete Kubernetes Namespaces ─────────────────────────
info "Deleting Kubernetes namespaces and resources..."

# Delete Custom Resources first (just in case)
kubectl delete -f monitoring/alert-rules.yaml 2>/dev/null || true
kubectl delete -f monitoring/service-monitor.yaml 2>/dev/null || true
kubectl delete -f chaos/ 2>/dev/null || true

# Delete production resources
kubectl delete -f kubernetes/deployment.yaml --ignore-not-found
kubectl delete -f kubernetes/config.yaml --ignore-not-found
kubectl delete -f kubernetes/namespace.yaml --ignore-not-found
log "Production namespace deleted"

# Delete other namespaces
kubectl delete namespace monitoring --ignore-not-found
kubectl delete namespace chaos-mesh --ignore-not-found
log "Monitoring and Chaos Mesh namespaces deleted"

# ── Step 3: Cleanup Docker Image ─────────────────────────────────
echo ""
read -p "Do you want to delete the local 'payment-service:latest' docker image? [y/N]: " del_img
if [[ "$del_img" == "y" || "$del_img" == "Y" ]]; then
    docker rmi payment-service:latest 2>/dev/null || true
    log "Docker image removed"
fi

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "  ✅  Cleanup Complete!"
echo "═══════════════════════════════════════════════════════════"
