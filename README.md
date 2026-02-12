# 🛡️ Cloud Incident Simulator — Chaos Sentinel

> **Designing, Breaking, Detecting, and Healing a Cloud-Native System**
>
> Powered by Google Gemini 3 | Netflix Chaos Engineering + Google SRE

Built for the [Gemini 3 Hackathon](https://gemini3.devpost.com/)

---

## 📋 What This Is

A complete cloud incident simulation platform that:
1. **Provisions** real infrastructure (Terraform + K8s)
2. **Deploys** a sample REST API with monitoring
3. **Injects** controlled failures (Chaos Mesh)
4. **Detects** incidents through metrics and alerts
5. **Heals** automatically where possible
6. **Analyzes** with AI (Gemini 3) for root cause
7. **Generates** SRE postmortems

Gemini 3 powers intelligent analysis at **every step**.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│               Cloud Incident Simulator                       │
│                                                              │
│  Step 1         Step 2        Step 3       Step 4           │
│  ┌───────────┐ ┌───────────┐ ┌──────────┐ ┌──────────┐    │
│  │ Terraform │→│ K8s App   │→│Prometheus│→│ Chaos    │    │
│  │ VPC / EKS │ │ Deploy    │ │+ Grafana │ │ Mesh     │    │
│  └───────────┘ └───────────┘ └──────────┘ └────┬─────┘    │
│                                                  ↓          │
│  Step 7         Step 6        Step 5        Failures        │
│  ┌───────────┐ ┌───────────┐ ┌──────────┐                  │
│  │ Postmortem│←│ Auto-     │←│ Incident │←── Alerts        │
│  │ & RCA     │ │ Healing   │ │ Detect   │                  │
│  └───────────┘ └───────────┘ └──────────┘                  │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              Gemini 3 Flash API                       │   │
│  │  Multimodal • 1M Context • Streaming • Structured    │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

## 📂 Project Structure

```
cloud-incident-simulator/
├── app/                          # Sample REST API (runs in K8s)
│   ├── main.py                   # Flask app: /health, /load, /error, /metrics
│   ├── Dockerfile
│   └── requirements.txt
├── kubernetes/                   # K8s manifests
│   ├── namespace.yaml
│   ├── deployment.yaml           # Deployment + Service + NodePort
│   └── config.yaml               # ConfigMap + HPA + PDB + NetworkPolicy
├── chaos/                        # Chaos Mesh experiments
│   ├── pod-kill.yaml
│   ├── cpu-stress.yaml
│   ├── memory-stress.yaml
│   ├── network-delay.yaml
│   └── packet-loss.yaml
├── monitoring/                   # Prometheus configs
│   ├── alert-rules.yaml          # PrometheusRule CRDs
│   └── service-monitor.yaml      # ServiceMonitor for payment-service
├── terraform/                    # AWS infrastructure (for production)
│   ├── vpc/main.tf
│   ├── eks/main.tf
│   └── iam/main.tf
├── dashboard/                    # Gemini 3 AI Dashboard (Streamlit)
│   ├── app.py                    # Main dashboard — 7-step pipeline
│   ├── requirements.txt
│   └── .streamlit/config.toml
├── scripts/
│   ├── setup.sh                  # One-command local setup
│   ├── run-chaos.sh              # Run all chaos experiments
│   └── generate-load.sh          # Traffic generator
├── incident-reports/             # Generated postmortems go here
├── DEVPOST_SUBMISSION.md
├── LICENSE
└── README.md                     # ← You are here
```

---

## 🚀 Quick Start (Windows / Mac)

### Prerequisites
- **Docker Desktop** with Kubernetes enabled
- **Python 3.9+**
- **Git**
- **Gemini API Key** (free from [aistudio.google.com](https://aistudio.google.com))

### Option A: One-Command Setup (Mac/Linux/Git Bash)

```bash
git clone https://github.com/YOUR_USERNAME/cloud-incident-simulator.git
cd cloud-incident-simulator
chmod +x scripts/*.sh
bash scripts/setup.sh
```

### Option B: Step-by-Step (Windows PowerShell / any OS)

```powershell
# 1. Enable Kubernetes in Docker Desktop
#    Docker Desktop → Settings → Kubernetes → Enable → Apply & Restart

# 2. Verify
kubectl cluster-info
docker --version

# 3. Build the app image
cd app
docker build -t payment-service:latest .
cd ..

# 4. Deploy to Kubernetes
kubectl apply -f kubernetes/namespace.yaml
kubectl apply -f kubernetes/config.yaml
kubectl apply -f kubernetes/deployment.yaml

# 5. Wait for pods
kubectl rollout status deployment/payment-service -n production

# 6. Test it
curl http://localhost:30080/health
# or: Invoke-WebRequest http://localhost:30080/health

# 7. Install dashboard deps
cd dashboard
pip install -r requirements.txt

# 8. Run the AI dashboard
streamlit run app.py
```

### Option C: Dashboard Only (No K8s Needed)

The dashboard works with simulated data too:

```bash
cd dashboard
pip install -r requirements.txt
streamlit run app.py
```

---

## 🎮 Usage

### AI Dashboard (Streamlit)
1. Start: `cd dashboard && streamlit run app.py`
2. Enter your Gemini API key in the sidebar
3. Select run mode (Full 7-Step or individual steps)
4. The dashboard auto-detects your K8s cluster
5. Click "Run Chaos Sentinel"

### Manual Chaos Testing
```bash
# Apply an experiment
kubectl apply -f chaos/pod-kill.yaml

# Watch pods
kubectl get pods -n production -w

# Check metrics
curl http://localhost:30080/metrics

# Clean up
kubectl delete -f chaos/pod-kill.yaml

# Run all experiments
bash scripts/run-chaos.sh
```

### Generate Load
```bash
# 10 requests/second for 5 minutes
bash scripts/generate-load.sh 10 300
```

---

## 🤖 Gemini 3 Integration

| Feature | Where Used |
|---------|-----------|
| **Multimodal Vision** | Step 1: Analyze architecture diagram + Terraform |
| **1M Token Context** | Steps 4-7: Ingest manifests + metrics + logs together |
| **Multi-Step Reasoning** | 7 chained API calls with context propagation |
| **Streaming Output** | Step 7: Real-time postmortem generation |
| **Structured Output** | Steps 1-4: Deployable Terraform HCL, K8s YAML |
| **Agentic Workflow** | Full pipeline: each step feeds the next |

---

## 📄 License

MIT
