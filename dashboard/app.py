"""
Chaos Sentinel — AI-Powered Cloud Incident Simulator Dashboard
Built with Gemini 3 for the Gemini 3 Hackathon

7-Step Pipeline:
  1: Infrastructure Provisioning (Terraform)      → Gemini generates + audits
  2: Application Deployment (K8s REST API)         → Gemini analyzes + enhances
  3: Observability Setup (Prometheus/Grafana)       → Gemini generates rules
  4: Chaos Injection (Chaos Mesh)                  → Gemini creates experiments
  5: Incident Detection & Alerts                   → Gemini triages incident
  6: Auto-Healing & Recovery                       → Gemini evaluates + scripts
  7: Incident Timeline & RCA (Postmortem)          → Gemini writes postmortem

Connects to LIVE Kubernetes cluster when available, falls back to simulation.
"""

import streamlit as st
import json
import os
import subprocess
import time
import requests
from datetime import datetime

try:
    from google import genai
    from google.genai import types
    from google.genai.errors import ServerError
    from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False

# ═══════════════════════════════════════════════════════════════
# PAGE CONFIG
# ═══════════════════════════════════════════════════════════════

st.set_page_config(
    page_title="Chaos Sentinel — Cloud Incident Simulator",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;700&family=DM+Sans:wght@400;500;700&display=swap');
.stApp { font-family: 'DM Sans', sans-serif; }
h1, h2, h3, h4 { font-family: 'JetBrains Mono', monospace !important; }
.hero {
    background: linear-gradient(135deg, #0a0a0a 0%, #1a0a2e 40%, #16213e 70%, #0f3460 100%);
    border: 1px solid #333; border-radius: 12px;
    padding: 2rem 2.5rem; margin-bottom: 1.5rem;
}
.hero h1 { color: #e8e8e8; font-size: 2rem; margin: 0; }
.hero p { color: #aaa; font-size: 0.95rem; margin-top: 0.3rem; }
.pipe-wrap { display: flex; gap: 4px; margin: 1rem 0; flex-wrap: wrap; }
.pipe-step {
    flex: 1; min-width: 100px; background: #161b22;
    border: 1px solid #21262d;
    border-radius: 8px;
    padding: 6px 4px; text-align: center;
    font-size: 0.65rem; color: #8b949e;
    font-family: 'DM Sans', sans-serif;
}
.pipe-step.active { border-color: #58a6ff; color: #58a6ff; font-weight: 600; }
.pipe-step.done { border-color: #238636; color: #3fb950; }
.pipe-step .num {
    font-family: 'JetBrains Mono', monospace;
    font-weight: 700; font-size: 0.9rem; display: block;
}
.scard {
    background: #111; border: 1px solid #2a2a2a;
    border-radius: 8px; padding: 8px 12px; margin-bottom: 6px;
}
.scard.on { border-left: 3px solid #00e676; }
.scard.off { border-left: 3px solid #ff1744; }
.scard.info { border-left: 3px solid #448aff; }
.mrow { display: flex; gap: 8px; margin: 10px 0; flex-wrap: wrap; }
.mbox {
    background: #161b22; border: 1px solid #21262d;
    border-radius: 8px; padding: 6px 8px; flex: 1;
    text-align: center; min-width: 80px;
}
.mbox .lbl { color: #8b949e; font-size: 0.6rem; text-transform: uppercase; }
.mbox .val {
    color: #e6edf3; font-size: 1.1rem; font-weight: 700;
    font-family: 'JetBrains Mono', monospace;
}
.term {
    background: #0d1117; border: 1px solid #21262d;
    border-radius: 8px; padding: 10px; margin: 8px 0;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.75rem; color: #c9d1d9;
    max-height: 250px; overflow-y: auto; white-space: pre-wrap;
}
</style>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════
# GEMINI CLIENT
# ═══════════════════════════════════════════════════════════════

def init_gemini():
    if not GENAI_AVAILABLE:
        return None
    api_key = st.session_state.get("gemini_api_key",
              os.environ.get("GEMINI_API_KEY", ""))
    if not api_key:
        return None
    try:
        return genai.Client(api_key=api_key)
    except Exception as e:
        st.error(f"Gemini init failed: {e}")
        return None


@retry(
    retry=retry_if_exception_type(ServerError),
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=2, min=2, max=30),
    reraise=True
)
def call_gemini(client, prompt, sys=None, img=None, mime=None):
    try:
        parts = []
        if img and mime:
            parts.append(types.Part.from_bytes(data=img, mime_type=mime))
        parts.append(types.Part.from_text(text=prompt))
        cfg = types.GenerateContentConfig(
            temperature=1.0, max_output_tokens=8192)
        if sys:
            cfg.system_instruction = sys
        resp = client.models.generate_content(
            model="gemini-3-flash-preview",
            contents=[types.Content(role="user", parts=parts)],
            config=cfg)
        return resp.text
    except Exception as e:
        # If it's a ServerError, tenacity will retry.
        # If it's another error (or we ran out of retries), we fall through.
        # However, tenacity with reraise=True will raise the exception.
        # We might want to catch non-retryable errors here if needed,
        # but the goal is to fix the 503 crash.
        raise e


@retry(
    retry=retry_if_exception_type(ServerError),
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=2, min=2, max=30),
    reraise=True
)
def call_gemini_stream(client, prompt, sys=None):
    try:
        cfg = types.GenerateContentConfig(
            temperature=1.0, max_output_tokens=8192)
        if sys:
            cfg.system_instruction = sys
        txt = ""
        for chunk in client.models.generate_content_stream(
            model="gemini-3-flash-preview",
            contents=[types.Content(role="user",
                      parts=[types.Part.from_text(text=prompt)])],
            config=cfg):
            if chunk.text:
                txt += chunk.text
        return txt
    except Exception as e:
        raise e


# ═══════════════════════════════════════════════════════════════
# LIVE CLUSTER HELPERS
# ═══════════════════════════════════════════════════════════════

def kubectl(cmd):
    """Run kubectl command, return (success, output)."""
    try:
        r = subprocess.run(
            f"kubectl {cmd}",
            shell=True, capture_output=True, text=True, timeout=15)
        return r.returncode == 0, r.stdout.strip()
    except Exception as e:
        return False, str(e)


def check_cluster():
    """Check if K8s cluster is accessible."""
    ok, out = kubectl("cluster-info --request-timeout=5s")
    return ok


def get_live_pods():
    ok, out = kubectl("get pods -n production -o json")
    if not ok:
        return None
    try:
        return json.loads(out)
    except:
        return None


def get_live_metrics(svc_url="http://localhost:30080"):
    """Fetch metrics from live payment-service."""
    try:
        r = requests.get(f"{svc_url}/metrics", timeout=5)
        if r.status_code == 200:
            return r.text
    except:
        pass
    return None


def format_pod_status(pods_json):
    """Format pod JSON into readable status."""
    if not pods_json or "items" not in pods_json:
        return "No pods found"
    lines = []
    for pod in pods_json["items"]:
        name = pod["metadata"]["name"]
        phase = pod["status"].get("phase", "Unknown")
        restarts = 0
        ready = "0/0"
        if "containerStatuses" in pod["status"]:
            cs = pod["status"]["containerStatuses"]
            restarts = sum(c.get("restartCount", 0) for c in cs)
            ready_count = sum(1 for c in cs if c.get("ready", False))
            ready = f"{ready_count}/{len(cs)}"
        lines.append(f"  {name}  |  {phase}  |  Ready: {ready}  |  Restarts: {restarts}")
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════
# SYSTEM PROMPT + SAMPLE DATA
# ═══════════════════════════════════════════════════════════════

SYS = """You are Chaos Sentinel, an expert autonomous SRE AI agent for AWS/Kubernetes.
Domain: Terraform, EKS, Chaos Mesh, Prometheus, Grafana, Alertmanager, CloudWatch.
Practices: Google SRE book, Netflix Chaos Engineering, SLOs, error budgets, postmortems.
Rules:
- Generate COMPLETE, DEPLOYABLE code (not pseudocode)
- Reference exact metrics, pod names, timestamps, thresholds
- Be precise, technical, and actionable
- No generic advice — every recommendation must be specific and implementable"""

SAMPLE_TF_VARS = {
    "aws_region": "us-east-1", "vpc_cidr": "10.0.0.0/16",
    "public_subnets": ["10.0.1.0/24", "10.0.2.0/24"],
    "private_subnets": ["10.0.10.0/24", "10.0.20.0/24"],
    "cluster_name": "chaos-sentinel-eks",
    "node_instance_type": "t3.medium", "node_count": 3,
    "environment": "production"
}

SAMPLE_MANIFEST = """apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-service
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels: {app: payment-service}
  template:
    metadata:
      labels: {app: payment-service, tier: backend}
      annotations: {prometheus.io/scrape: "true", prometheus.io/port: "8080"}
    spec:
      containers:
      - name: payment-api
        image: payment-service:latest
        ports: [{containerPort: 8080}]
        resources:
          requests: {memory: "128Mi", cpu: "100m"}
          limits: {memory: "256Mi", cpu: "250m"}
        livenessProbe:
          httpGet: {path: /health, port: 8080}
          initialDelaySeconds: 10
          periodSeconds: 10
        readinessProbe:
          httpGet: {path: /ready, port: 8080}
          initialDelaySeconds: 5
          periodSeconds: 5
        env:
        - name: DB_HOST
          value: "postgres-primary.production.svc.cluster.local"
        - name: REDIS_URL
          value: "redis://redis.production.svc.cluster.local:6379"
---
apiVersion: v1
kind: Service
metadata: {name: payment-service, namespace: production}
spec:
  selector: {app: payment-service}
  ports: [{port: 80, targetPort: 8080}]
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata: {name: payment-hpa, namespace: production}
spec:
  scaleTargetRef: {apiVersion: apps/v1, kind: Deployment, name: payment-service}
  minReplicas: 3
  maxReplicas: 10
  metrics:
  - type: Resource
    resource: {name: cpu, target: {type: Utilization, averageUtilization: 70}}"""

SAMPLE_METRICS = """# Prometheus snapshot — incident in progress
http_requests_total{endpoint="/api/payment",status="200"} 45832
http_requests_total{endpoint="/api/payment",status="500"} 2847
http_requests_total{endpoint="/api/payment/charge",status="503"} 891
http_request_duration_seconds_bucket{endpoint="/api/payment",le="0.1"} 12000
http_request_duration_seconds_bucket{endpoint="/api/payment",le="1.0"} 39000
http_request_duration_seconds_bucket{endpoint="/api/payment",le="5.0"} 47500
http_request_duration_seconds_bucket{endpoint="/api/payment",le="+Inf"} 48679
container_memory_usage_bytes{pod="payment-7d4f8b-abc12"} 230686720
container_memory_usage_bytes{pod="payment-7d4f8b-ghi56"} 253755392
kube_pod_container_status_restarts_total{pod="payment-7d4f8b-ghi56"} 4
pg_connections_active{database="payments"} 98
pg_connections_max{database="payments"} 100
redis_memory_used_bytes 2147483648
redis_memory_max_bytes 2147483648"""

SAMPLE_ALERTS = """[14:28:12Z] FIRING: HighErrorRate | payment-service | critical | 7.2%
[14:29:01Z] FIRING: PodMemoryHigh | payment-7d4f8b-ghi56 | warning | 95%
[14:29:45Z] FIRING: PostgresPoolExhausted | payments | critical | 98/100
[14:30:22Z] FIRING: RedisMemoryFull | critical | 2Gi/2Gi
[14:31:15Z] FIRING: HighLatencyP99 | payment-service | warning | 8.2s
[14:32:00Z] INFO: HPA scale-up | 3->5 replicas | CPU 87%
[14:32:30Z] FIRING: CrashLoopBackOff | payment-7d4f8b-ghi56 | critical | OOMKilled"""


# ═══════════════════════════════════════════════════════════════
# 7 STEP FUNCTIONS
# ═══════════════════════════════════════════════════════════════

def step1_infra(client, tv, img=None, mime=None):
    p = f"""Generate and audit Terraform infrastructure for a Cloud Incident Simulator on AWS.

Config: {json.dumps(tv, indent=2)}

Generate COMPLETE Terraform HCL for:
1. **VPC** (terraform/vpc/main.tf): VPC, 2-AZ public/private subnets, IGW, NAT, route tables, security groups
2. **EKS** (terraform/eks/main.tf): EKS cluster, managed node group, OIDC, addons
3. **IAM** (terraform/iam/main.tf): Least-privilege roles for cluster, nodes, Prometheus, Chaos Mesh
4. **Monitoring** (terraform/monitoring/main.tf): K8s namespace, Helm for Prometheus+Grafana, CloudWatch

Then provide **Security & Resilience Assessment**: subnet isolation, endpoint exposure, IAM gaps, SPOFs.
Format each file in a labeled code block."""
    if img:
        p += "\n\nAlso analyze the uploaded architecture diagram for gaps vs generated infra."
    return call_gemini(client, p, SYS, img, mime)


def step2_deploy(client, manifest, live_pods=None):
    extra = ""
    if live_pods:
        extra = f"\n\nLIVE CLUSTER STATUS:\n{format_pod_status(live_pods)}"
    return call_gemini(client, f"""Analyze and enhance this K8s deployment for production.

App: REST API with /health, /load, /error endpoints.

```yaml
{manifest}
```
{extra}

1. Rate readiness (1-10). Gaps: PDB? NetworkPolicy? Anti-affinity? preStop? terminationGracePeriod?
2. Generate ENHANCED manifests: Deployment, PDB, NetworkPolicy, ServiceAccount
3. Dependency failure map: DB, Redis, secrets — what happens if each fails?

Full deployable YAML for each.""", SYS)


def step3_observability(client, manifest, tv):
    return call_gemini(client, f"""Design complete observability for this system.

Cluster: {tv['cluster_name']} on EKS ({tv['aws_region']})
App: payment-service (3 replicas, PostgreSQL + Redis)

Generate:
1. **Prometheus** (monitoring/prometheus-values.yaml): ServiceMonitor, scrape configs as Helm values
2. **Grafana Dashboards**: RED method, Incident Timeline, MTTR — describe JSON configs
3. **Alert Rules** (PrometheusRule): CPU>80%, Mem>90%, P99>2s, Errors>5%, Restarts>3, NodeDown, DBConn>90%
4. **Alertmanager**: Route critical→Slack+Email, group by service/severity, inhibition

Complete YAML for each.""", SYS)


def step4_chaos(client, vuln_ctx, manifest):
    return call_gemini(client, f"""Generate Chaos Mesh experiments — CORE of the simulator.

Vulnerabilities:
{vuln_ctx[:3000]}

```yaml
{manifest[:1500]}
```

Generate COMPLETE Chaos Mesh YAML for 5 experiments:
1. **Pod Kill**: PodChaos, pod-kill, 60s — test K8s restart + PDB
2. **CPU Stress**: StressChaos, 90% CPU, 120s — test HPA scaling
3. **Memory Stress**: StressChaos, near limit, 90s — test OOM handling
4. **Network Delay**: NetworkChaos, 500ms, 120s — test timeout/circuit breaker
5. **Packet Loss**: NetworkChaos, 30%, 60s — test retry logic

For EACH: Complete YAML, hypothesis, expected alerts, success/failure criteria, rollback cmd.
Also generate chaos/run-experiments.sh.""", SYS)


def step5_detect(client, metrics, alerts, live_metrics=None):
    extra = ""
    if live_metrics:
        extra = f"\n\nLIVE METRICS FROM CLUSTER:\n```\n{live_metrics[:2000]}\n```"
    return call_gemini(client, f"""LIVE INCIDENT TRIAGE.

Prometheus:
```
{metrics}
```

Alerts:
```
{alerts}
```
{extra}

1. **Classification**: SEV level, affected services, user impact %, revenue estimate
2. **Alert Correlation**: Trigger event? Symptoms vs root causes? Missing alerts?
3. **Metric Deep-Dive**: Error rate %, latency analysis, resource outlier, DB pool, Redis
4. **Cascading Failure Chain**: Exact A→B→C sequence
5. **Immediate Actions**: Prioritized for on-call engineer NOW

Reference exact pod names, values, timestamps.""", SYS)


def step6_heal(client, incident, manifest):
    return call_gemini(client, f"""Analyze auto-healing and generate recovery.

Incident:
{incident[:3000]}

```yaml
{manifest[:1500]}
```

1. **Auto-Healed**: K8s restart, HPA scale-up, LB rerouting — effectiveness + timing
2. **NOT Healed**: DB pool, Redis memory, crash loop — what automation needed?
3. **Metrics**: TTD, TTR, Downtime Duration, MTTR benchmark
4. **Remediation Scripts**: scripts/remediate-db.sh, scripts/remediate-redis.sh, kubernetes/hpa-enhanced.yaml, kubernetes/pdb.yaml
5. **Self-Healing Architecture**: Circuit breaker, PgBouncer, Redis Cluster, probe tuning""", SYS)


def step7_postmortem(client, incident, vuln, healing):
    return call_gemini_stream(client, f"""Generate SRE postmortem (Google SRE format).

Incident: {incident[:2500]}
Vulnerabilities: {vuln[:1500]}
Healing: {healing[:1500]}

Include ALL: Metadata, Executive Summary, Impact, Timeline (table), Root Cause,
Contributing Factors, Cascading Failure Chain, Detection (TTD), Resolution (TTR),
Lessons Learned (well/poorly/lucky), Action Items (8-10 with priority/owner/due),
Prevention, Appendix.

End: *Generated by Chaos Sentinel AI. Requires human review.*""", SYS)


# ═══════════════════════════════════════════════════════════════
# UI
# ═══════════════════════════════════════════════════════════════

NAMES = {1: "Infrastructure Provisioning", 2: "Application Deployment",
         3: "Observability Setup", 4: "Chaos Injection",
         5: "Incident Detection", 6: "Auto-Healing & Recovery",
         7: "Incident Timeline & RCA"}
ICONS = {1: "🏗️", 2: "🚀", 3: "📊", 4: "💥", 5: "🚨", 6: "🔄", 7: "📋"}


def render_pipeline(cur=0, done=None):
    done = done or set()
    h = '<div class="pipe-wrap">'
    for i in range(1, 8):
        c = "done" if i in done else ("active" if i == cur else "")
        ic = "✅" if i in done else ("⏳" if i == cur else ICONS[i])
        h += f'<div class="pipe-step {c}"><span class="num">{ic}</span>{NAMES[i]}</div>'
    h += '</div>'
    st.markdown(h, unsafe_allow_html=True)


def render_cluster_status():
    """Show live cluster connection status."""
    cluster_ok = check_cluster()
    if cluster_ok:
        pods = get_live_pods()
        pod_count = len(pods["items"]) if pods and "items" in pods else 0
        st.markdown(f'<div class="scard on"><b>🟢 Cluster Connected</b> — {pod_count} pods in production</div>',
                    unsafe_allow_html=True)
        return True, pods
    else:
        st.markdown('<div class="scard off"><b>🔴 Cluster Not Connected</b> — Using simulated data</div>',
                    unsafe_allow_html=True)
        return False, None


def main():
    # Hero
    st.markdown("""<div class="hero"><h1>🛡️ Chaos Sentinel</h1>
    <p>AI-Powered Cloud Incident Simulator — Gemini 3</p>
    <p style="color:#555;font-size:0.8rem;">
    Designing, Breaking, Detecting, and Healing a Cloud-Native System</p>
    </div>""", unsafe_allow_html=True)

    # ── Sidebar ──────────────────────────────────────────────
    with st.sidebar:
        st.markdown("### ⚙️ Configuration")
        ak = st.text_input("Gemini API Key", type="password",
            value=st.session_state.get("gemini_api_key", ""),
            help="Free from aistudio.google.com")
        if ak:
            st.session_state["gemini_api_key"] = ak

        if not GENAI_AVAILABLE:
            st.error("google-genai not installed. Run: pip install google-genai")

        st.markdown("---")
        mode = st.radio("🎯 Run Mode", [
            "🚀 Full 7-Step Simulation",
            "🏗️ 1: Infrastructure",
            "🚀 2: App Deployment",
            "📊 3: Observability",
            "💥 4: Chaos Injection",
            "🚨 5: Incident Detection",
            "🔄 6: Auto-Healing",
            "📋 7: Postmortem"], index=0)

        st.markdown("---")
        ds = st.radio("📂 Data Source", [
            "🔴 Live Cluster + Sample Fallback",
            "📦 Sample Data Only",
            "✏️ Custom Data"])

        st.markdown("---")
        svc_url = st.text_input("Service URL", "http://localhost:30080",
            help="payment-service NodePort URL")

        st.markdown("---")
        img_file = st.file_uploader("🖼️ Architecture Diagram",
            type=["png", "jpg", "jpeg", "webp"])

        st.markdown("---")
        st.markdown('<div style="color:#555;font-size:0.7rem;">'
            'Built for <a href="https://gemini3.devpost.com/" '
            'style="color:#58a6ff;">Gemini 3 Hackathon</a><br>'
            'Netflix Chaos Engineering + Google SRE</div>',
            unsafe_allow_html=True)

    # ── Cluster Status ───────────────────────────────────────
    cluster_ok, live_pods = render_cluster_status()

    # ── Init Gemini ──────────────────────────────────────────
    client = init_gemini()
    if not client:
        st.warning("👈 Enter your Gemini API key. Free at [aistudio.google.com](https://aistudio.google.com)")
        render_pipeline(0)
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("""### How It Works
Each step feeds the next — Gemini 3 maintains reasoning across the pipeline:

**Step 1** provisions infra → **Step 2** deploys app → **Step 3** monitoring →
**Step 4** chaos experiments → **Step 5** incident detection →
**Step 6** auto-healing → **Step 7** postmortem""")
        with col2:
            st.markdown("""### Gemini 3 Features
- **Multimodal Vision** — Architecture diagrams
- **1M Token Context** — Manifests + metrics + logs
- **Advanced Reasoning** — Failure chain analysis
- **Streaming** — Real-time postmortem
- **Structured Output** — Deployable YAML/HCL
- **Agentic Workflow** — 7-step autonomous pipeline""")
        return

    # ── Load Data ────────────────────────────────────────────
    live_metrics = None
    if ds == "🔴 Live Cluster + Sample Fallback":
        tv = SAMPLE_TF_VARS
        manifest = SAMPLE_MANIFEST
        # Try live metrics
        live_metrics = get_live_metrics(svc_url)
        metrics = live_metrics if live_metrics else SAMPLE_METRICS
        alerts = SAMPLE_ALERTS
        if live_metrics:
            st.success("📡 Using live metrics from cluster")
        else:
            st.info("📦 Live metrics unavailable — using sample data")
    elif ds == "📦 Sample Data Only":
        tv, manifest, metrics, alerts = SAMPLE_TF_VARS, SAMPLE_MANIFEST, SAMPLE_METRICS, SAMPLE_ALERTS
    else:
        t1, t2, t3, t4 = st.tabs(["Terraform", "K8s", "Prometheus", "Alerts"])
        with t1:
            tvs = st.text_area("Terraform vars JSON", json.dumps(SAMPLE_TF_VARS, indent=2), height=180)
            try: tv = json.loads(tvs)
            except: tv = SAMPLE_TF_VARS
        with t2: manifest = st.text_area("K8s YAML", SAMPLE_MANIFEST, height=250)
        with t3: metrics = st.text_area("Prometheus", SAMPLE_METRICS, height=250)
        with t4: alerts = st.text_area("Alerts", SAMPLE_ALERTS, height=180)

    img, imime = None, None
    if img_file:
        img = img_file.read()
        imime = img_file.type
        st.image(img, caption="Architecture Diagram (analyzed in Step 1)",
                 use_container_width=True)

    # ── Run Button ───────────────────────────────────────────
    if not st.button("🛡️ Run Chaos Sentinel", type="primary",
                     use_container_width=True):
        render_pipeline(0)
        # Quick actions when cluster is connected
        if cluster_ok:
            st.markdown("### 🔧 Quick Actions")
            c1, c2, c3 = st.columns(3)
            with c1:
                if st.button("🩺 Health Check"):
                    try:
                        r = requests.get(f"{svc_url}/health", timeout=5)
                        st.json(r.json())
                    except Exception as e:
                        st.error(f"Failed: {e}")
            with c2:
                if st.button("📊 Live Pods"):
                    ok, out = kubectl("get pods -n production")
                    st.code(out if ok else "Failed to get pods")
            with c3:
                if st.button("📈 Get Metrics"):
                    m = get_live_metrics(svc_url)
                    if m:
                        st.code(m[:2000])
                    else:
                        st.warning("Metrics unavailable")
        return

    # ═══════════════════════════════════════════════════════════
    # EXECUTION
    # ═══════════════════════════════════════════════════════════

    if mode == "🚀 Full 7-Step Simulation":
        st.markdown("---")
        st.markdown("### 🤖 Full 7-Step Cloud Incident Simulation")

        pp = st.empty()
        done_set = set()
        exps = {i: st.expander(f"{ICONS[i]} Step {i}: {NAMES[i]}",
                expanded=False) for i in range(1, 8)}
        prog = st.progress(0, "Initializing...")
        results = {}
        start_time = time.time()

        for step in range(1, 8):
            with pp:
                render_pipeline(step, done_set)
            prog.progress((step - 1) / 7,
                f"Step {step}/7: {ICONS[step]} {NAMES[step]}...")

            step_start = time.time()

            if step == 1:
                results[1] = step1_infra(client, tv, img, imime)
            elif step == 2:
                results[2] = step2_deploy(client, manifest, live_pods)
            elif step == 3:
                results[3] = step3_observability(client, manifest, tv)
            elif step == 4:
                vc = results.get(1, "")[:2000] + "\n" + results.get(2, "")[:2000]
                results[4] = step4_chaos(client, vc, manifest)
            elif step == 5:
                results[5] = step5_detect(client, metrics, alerts, live_metrics)
            elif step == 6:
                results[6] = step6_heal(client, results.get(5, ""), manifest)
            elif step == 7:
                vc = results.get(1, "")[:1500] + "\n" + results.get(2, "")[:1500]
                results[7] = step7_postmortem(client, results.get(5, ""),
                    vc, results.get(6, ""))

            step_time = time.time() - step_start
            done_set.add(step)
            with exps[step]:
                st.caption(f"⏱️ Completed in {step_time:.1f}s")
                st.markdown(results[step])

        total_time = time.time() - start_time
        prog.progress(1.0, f"✅ Complete in {total_time:.0f}s!")
        with pp:
            render_pipeline(0, set(range(1, 8)))

        # Summary
        st.markdown("---")
        st.markdown("### 📊 Simulation Summary")
        st.markdown(f"""<div class="mrow">
            <div class="mbox"><div class="lbl">Steps</div><div class="val">7/7</div></div>
            <div class="mbox"><div class="lbl">Time</div><div class="val">{total_time:.0f}s</div></div>
            <div class="mbox"><div class="lbl">TF Modules</div><div class="val">4</div></div>
            <div class="mbox"><div class="lbl">Chaos Exp.</div><div class="val">5</div></div>
            <div class="mbox"><div class="lbl">Cluster</div><div class="val">{'Live' if cluster_ok else 'Sim'}</div></div>
        </div>""", unsafe_allow_html=True)

        # Downloads
        st.markdown("### 📥 Downloads")
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.download_button("🏗️ Infrastructure",
                results.get(1, ""), "step1-terraform.md")
        with c2:
            st.download_button("💥 Chaos Experiments",
                results.get(4, ""), "step4-chaos.md")
        with c3:
            st.download_button("🚨 Incident Analysis",
                results.get(5, ""), "step5-incident.md")
        with c4:
            st.download_button("📋 Postmortem",
                results.get(7, ""), "incident-001.md")

        # Download ALL
        all_output = ""
        for i in range(1, 8):
            all_output += f"\n\n{'='*60}\nSTEP {i}: {NAMES[i]}\n{'='*60}\n\n"
            all_output += results.get(i, "")
        st.download_button("📁 Download All Steps",
            all_output, "full-simulation-output.md",
            use_container_width=True)

    else:
        # ── Individual Step Execution ────────────────────────
        st.markdown("---")
        step_map = {
            "🏗️ 1: Infrastructure": (1, lambda: step1_infra(client, tv, img, imime)),
            "🚀 2: App Deployment": (2, lambda: step2_deploy(client, manifest, live_pods)),
            "📊 3: Observability": (3, lambda: step3_observability(client, manifest, tv)),
            "💥 4: Chaos Injection": (4, lambda: step4_chaos(client,
                call_gemini(client, f"List top 5 vulnerabilities:\n```yaml\n{manifest[:2000]}\n```", SYS),
                manifest)),
            "🚨 5: Incident Detection": (5, lambda: step5_detect(client, metrics, alerts, live_metrics)),
            "🔄 6: Auto-Healing": (6, lambda: step6_heal(client,
                step5_detect(client, metrics, alerts, live_metrics), manifest)),
            "📋 7: Postmortem": (7, lambda: step7_postmortem(client,
                step5_detect(client, metrics, alerts, live_metrics),
                call_gemini(client, f"List top 5 vulnerabilities:\n```yaml\n{manifest[:2000]}\n```", SYS),
                step6_heal(client, step5_detect(client, metrics, alerts, live_metrics), manifest))),
        }
        for k, (sn, fn) in step_map.items():
            if k in mode:
                render_pipeline(sn)
                with st.spinner(f"Running {NAMES[sn]}..."):
                    t0 = time.time()
                    r = fn()
                    elapsed = time.time() - t0
                st.markdown(f"### {ICONS[sn]} {NAMES[sn]}")
                st.caption(f"⏱️ {elapsed:.1f}s")
                st.markdown(r)
                st.download_button("📥 Download", r, f"step{sn}.md")
                break


if __name__ == "__main__":
    main()
