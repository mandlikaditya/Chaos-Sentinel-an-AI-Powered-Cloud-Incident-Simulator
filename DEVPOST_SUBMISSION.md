# Devpost Submission — Chaos Sentinel

## Title
Cloud Incident Simulator — Chaos Sentinel

## Tagline
Designing, Breaking, Detecting, and Healing a Cloud-Native System — 7 steps, all powered by Gemini 3.

---

## Gemini Integration Description (~200 words)

Chaos Sentinel simulates the complete cloud incident lifecycle across 7 steps, with Gemini 3 Flash powering analysis and generation at every stage.

**Multimodal Architecture Analysis (Step 1)**: Gemini 3's vision analyzes uploaded architecture diagrams alongside Terraform configs, identifying infrastructure gaps that text-only analysis misses.

**Multi-Step Agentic Reasoning (Steps 1→7)**: The pipeline chains 7 Gemini API calls where each step's output feeds the next. Infrastructure vulnerabilities from Steps 1-2 inform Chaos Mesh experiments in Step 4. Incident analysis from Step 5 drives healing evaluation in Step 6. The postmortem in Step 7 synthesizes all previous steps.

**1M Token Context Window (Steps 4-7)**: Ingests Kubernetes manifests, Prometheus metrics, Alertmanager logs, and prior analysis simultaneously for cross-modal incident correlation.

**Structured Output (Steps 1-4)**: Generates complete, deployable Terraform HCL, Kubernetes YAML, Prometheus alert rules, and Chaos Mesh experiments.

**Streaming Generation (Step 7)**: SRE postmortems stream via Gemini 3's streaming API for real-time output.

**Live Cluster Integration**: Dashboard auto-detects Kubernetes clusters and uses real pod status and metrics alongside AI analysis.

---

## Demo Script (3 minutes)

**[0:00-0:15] HOOK**
"Cloud systems fail unpredictably. Chaos Sentinel runs your infrastructure through a complete 7-step incident lifecycle — with a real Kubernetes cluster and Gemini 3 powering every step."

**[0:15-0:30] SHOW LIVE CLUSTER**
"Here's our live cluster running on Docker Desktop. Three payment-service pods in production. The dashboard auto-detects the cluster — green status means we're connected to real infrastructure."

**[0:30-0:50] OVERVIEW**
"Seven steps. Each feeds the next. Let me run the full simulation." [Click Run]

**[0:50-1:10] STEPS 1-2: INFRA + DEPLOY**
"Gemini generates Terraform for VPC, EKS, IAM — audits for single points of failure. Then analyzes our actual K8s deployment, identifies missing PDB, NetworkPolicy, generates enhanced manifests."

**[1:10-1:30] STEPS 3-4: MONITORING + CHAOS**
"Sets up Prometheus alerts and Grafana dashboards. Then the core: 5 Chaos Mesh experiments — pod kill, CPU stress, memory stress, network delay, packet loss — each targeting specific vulnerabilities from Steps 1-2."

**[1:30-2:00] STEPS 5-6: DETECT + HEAL**
"Incident hits. Gemini triages using the full 1M context window — metrics, alerts, and all prior analysis. Maps the cascading failure: DB pool exhaustion → memory pressure → OOM → crash loop. Then evaluates what healed automatically and what didn't."

**[2:00-2:25] STEP 7: POSTMORTEM**
"Everything synthesized into a Google SRE postmortem. Timeline, root cause, 10 action items with owners. Takes an SRE team hours — Gemini does it in a minute."

**[2:25-2:45] LIVE CHAOS DEMO**
"Watch this — I'll kill a pod live." [kubectl apply chaos/pod-kill.yaml] "Kubernetes restarts it automatically. That's what the simulator detects and analyzes."

**[2:45-3:00] CLOSE**
"Not a chatbot. A real cloud system with real failures, analyzed by an autonomous 7-step AI pipeline. The future of SRE."
