#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════
# Cloud Incident Simulator — Local Setup Script
# Works on: Windows (Git Bash / WSL), macOS, Linux
# Prerequisites: Docker Desktop, kubectl, git
# ═══════════════════════════════════════════════════════════════════
set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log()  { echo -e "${GREEN}[✓]${NC} $1"; }
warn() { echo -e "${YELLOW}[!]${NC} $1"; }
err()  { echo -e "${RED}[✗]${NC} $1"; }
info() { echo -e "${BLUE}[→]${NC} $1"; }

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "  🛡️  Cloud Incident Simulator — Setup"
echo "  Designing, Breaking, Detecting, and Healing"
echo "═══════════════════════════════════════════════════════════"
echo ""

# ── Step 0: Check prerequisites ─────────────────────────────────
info "Checking prerequisites..."

check_cmd() {
    if command -v "$1" &> /dev/null; then
        log "$1 found: $(command -v $1)"
    else
        err "$1 not found. Please install it first."
        exit 1
    fi
}

check_cmd docker
check_cmd kubectl

# Check if Kubernetes is running
if kubectl cluster-info &> /dev/null; then
    log "Kubernetes cluster is running"
else
    warn "Kubernetes not accessible. Make sure Docker Desktop K8s is enabled."
    info "Docker Desktop → Settings → Kubernetes → Enable Kubernetes → Apply"
    exit 1
fi

# ── Step 1: Build the application Docker image ──────────────────
echo ""
info "Step 1/5: Building payment-service Docker image..."
docker build -t payment-service:latest ./app/
log "Image built: payment-service:latest"

# ── Step 2: Deploy to Kubernetes ────────────────────────────────
echo ""
info "Step 2/5: Deploying to Kubernetes..."

# Create namespace
kubectl apply -f kubernetes/namespace.yaml
log "Namespace 'production' created"

# Deploy config and app
kubectl apply -f kubernetes/config.yaml
kubectl apply -f kubernetes/deployment.yaml
log "Application deployed"

# Wait for rollout
info "Waiting for deployment to be ready..."
kubectl rollout status deployment/payment-service -n production --timeout=120s
log "Deployment ready!"

# Show pods
echo ""
kubectl get pods -n production -o wide

# ── Step 3: Install monitoring (Prometheus) ─────────────────────
echo ""
info "Step 3/5: Setting up monitoring..."

# Check if Helm is available (optional but recommended)
if command -v helm &> /dev/null; then
    log "Helm found, installing Prometheus stack..."

    helm repo add prometheus-community https://prometheus-community.github.io/helm-charts 2>/dev/null || true
    helm repo update

    # Install kube-prometheus-stack
    helm upgrade --install prometheus prometheus-community/kube-prometheus-stack \
        --namespace monitoring --create-namespace \
        --set grafana.enabled=true \
        --set grafana.service.type=NodePort \
        --set grafana.service.nodePort=30030 \
        --set prometheus.service.type=NodePort \
        --set prometheus.service.nodePort=30090 \
        --wait --timeout 300s 2>/dev/null || warn "Prometheus install had warnings (may already exist)"

    log "Prometheus + Grafana installed"
    info "Prometheus: http://localhost:30090"
    info "Grafana:    http://localhost:30030 (admin/prom-operator)"
else
    warn "Helm not found — skipping Prometheus stack install"
    info "Install Helm from https://helm.sh/docs/intro/install/ for full monitoring"
    info "Continuing without cluster monitoring..."
fi

# Apply custom alert rules and service monitor
kubectl apply -f monitoring/alert-rules.yaml 2>/dev/null || warn "Alert rules need Prometheus CRDs (install Prometheus first)"
kubectl apply -f monitoring/service-monitor.yaml 2>/dev/null || warn "ServiceMonitor needs Prometheus CRDs"

# ── Step 4: Install Chaos Mesh (optional) ───────────────────────
echo ""
info "Step 4/5: Checking Chaos Mesh..."

if command -v helm &> /dev/null; then
    read -p "Install Chaos Mesh for fault injection? [y/N]: " install_chaos
    if [[ "$install_chaos" == "y" || "$install_chaos" == "Y" ]]; then
        helm repo add chaos-mesh https://charts.chaos-mesh.org 2>/dev/null || true
        helm repo update
        helm upgrade --install chaos-mesh chaos-mesh/chaos-mesh \
            --namespace chaos-mesh --create-namespace \
            --set chaosDaemon.runtime=containerd \
            --set chaosDaemon.socketPath=/run/containerd/containerd.sock \
            --wait --timeout 300s 2>/dev/null || warn "Chaos Mesh install had warnings"
        log "Chaos Mesh installed"
        info "Dashboard: kubectl port-forward -n chaos-mesh svc/chaos-dashboard 2333:2333"
    else
        info "Skipping Chaos Mesh — you can run chaos experiments through the Gemini dashboard"
    fi
else
    info "Skipping Chaos Mesh (requires Helm)"
fi

# ── Step 5: Start the Gemini Dashboard ──────────────────────────
echo ""
info "Step 5/5: Setting up Gemini AI Dashboard..."

# Install Python deps for dashboard
if command -v pip &> /dev/null || command -v pip3 &> /dev/null; then
    PIP=$(command -v pip3 || command -v pip)
    $PIP install -r dashboard/requirements.txt -q
    log "Dashboard dependencies installed"
else
    warn "pip not found — install Python 3.9+ first"
fi

# ── Summary ─────────────────────────────────────────────────────
echo ""
echo "═══════════════════════════════════════════════════════════"
echo "  ✅  Setup Complete!"
echo "═══════════════════════════════════════════════════════════"
echo ""
echo "  Services:"
echo "    Payment API:  http://localhost:30080"
echo "    Prometheus:   http://localhost:30090  (if installed)"
echo "    Grafana:      http://localhost:30030  (if installed)"
echo ""
echo "  To start the AI Dashboard:"
echo "    cd dashboard"
echo "    streamlit run app.py"
echo ""
echo "  Quick test:"
echo "    curl http://localhost:30080/health"
echo "    curl http://localhost:30080/load"
echo ""
echo "  Run chaos experiments:"
echo "    kubectl apply -f chaos/pod-kill.yaml"
echo "    kubectl apply -f chaos/cpu-stress.yaml"
echo ""
echo "═══════════════════════════════════════════════════════════"
