# Resume Agent – AWS Deployment Tech Stack

This document describes the application tech stack and recommended AWS services for deploying the **AI-Powered Resume Screen Agent** on AWS.

---

## 1. Application Tech Stack (Current)

| Layer | Technology | Version / Notes |
|-------|-------------|-----------------|
| **Runtime** | Python | 3.10+ (3.12 recommended) |
| **Web UI** | Streamlit | 1.29+ |
| **API (optional)** | FastAPI + Uvicorn | 0.109+ / 0.27+ |
| **Vector DB** | ChromaDB | 1.4+ (embedded, file-based) |
| **Embeddings** | sentence-transformers (local) or OpenAI | all-MiniLM-L6-v2 / text-embedding-* |
| **LangChain** | langchain, langchain-chroma, langchain-huggingface | 0.3+ / 1.x |
| **Document parsing** | pypdf, pdfplumber, python-docx | PDF + DOCX |
| **Config** | python-dotenv, env vars | .env or AWS Secrets/SSM |

### Resource characteristics

- **CPU**: Moderate (embedding inference, parsing).
- **Memory**: **≥ 2 GB** recommended (sentence-transformers model load + ChromaDB).
- **Disk**: Persistent storage for `vector_store/` and `resumes/`; size grows with resume count.
- **Network**: Outbound only if using OpenAI embeddings; otherwise no external API dependency for embeddings.

---

## 2. AWS Services Overview

| Purpose | AWS service | Use in this project |
|--------|-------------|----------------------|
| **Compute** | EC2, ECS, App Runner, Lambda* | Run Streamlit (or FastAPI) app + ChromaDB |
| **Persistent storage** | EBS, EFS | Vector store + resume files |
| **Secrets / config** | Secrets Manager, SSM Parameter Store | API keys, env config |
| **Resume file storage** | S3 | Optional: store PDF/DOCX; sync to app volume or stream |
| **Networking** | VPC, ALB, Route 53 | HTTPS, custom domain |
| **CI/CD** | CodePipeline, CodeBuild, GitHub Actions | Build and deploy |
| **Monitoring** | CloudWatch | Logs, metrics, alarms |
| **Container image** | ECR | Store Docker image |

\* Lambda is possible only if you offload embeddings/ChromaDB to another service (e.g. SageMaker or external API); default design is a long-running app.

---

## 3. Recommended Deployment Architectures

### Option A: Single EC2 instance (simplest)

Best for: small teams, low-to-moderate resume volume, quick deployment.

```
Internet → ALB (HTTPS) → EC2 (Streamlit + ChromaDB)
                ↓
         EBS volume (vector_store, resumes)
         SSM / Secrets Manager (env)
```

| Component | Recommendation |
|-----------|----------------|
| **Instance** | t3.medium or t3.large (2–4 vCPU, 4–8 GB RAM) |
| **OS** | Amazon Linux 2 or Ubuntu 22.04 |
| **Storage** | EBS gp3, 30–100 GB (app + vector_store + resumes) |
| **Python** | 3.10 or 3.12 (system or pyenv) |
| **Process manager** | systemd or supervisord for Streamlit |

Pros: Simple, full control, ChromaDB on local disk.  
Cons: Single point of failure, manual scaling.

---

### Option B: ECS Fargate (containerized)

Best for: container-based workflows, no server management, moderate scale.

```
Internet → ALB → ECS Fargate (Streamlit + ChromaDB)
                        ↓
                 EFS (vector_store + resumes)
                 Secrets Manager / SSM
```

| Component | Recommendation |
|-----------|----------------|
| **Task CPU / Memory** | 2 vCPU, 4 GB RAM (min for sentence-transformers) |
| **Storage** | EFS file system mounted at `/app/vector_store` and `/app/resumes` |
| **Image** | Docker image in ECR (see section 5) |
| **Secrets** | Inject via ECS task definition from Secrets Manager / SSM |

Pros: No EC2 management, scaling by task count, same Docker image everywhere.  
Cons: EFS cost and latency; ensure sufficient task memory.

---

### Option C: App Runner (minimal ops)

Best for: getting to production quickly with minimal infra work.

```
Internet → AWS App Runner → Container (Streamlit)
                                ↓
                         EFS (optional) or external DB
```

- App Runner runs a container; ChromaDB and resumes need persistent storage.
- Use **EFS** mounted via custom setup, or store state in S3 and sync at startup (custom logic).
- Simpler than ECS but less flexible for heavy disk I/O.

---

## 4. Storage Strategy on AWS

| Data | Where it lives today | AWS recommendation |
|------|----------------------|--------------------|
| **ChromaDB (vector_store)** | Local directory | EBS (EC2) or **EFS** (ECS/App Runner) so it survives restarts and is shared if you run multiple tasks. |
| **Resume files (PDF/DOCX)** | Local `resumes/` | **S3** as source of truth; sync to app volume at startup or on-demand, or stream via presigned URLs if you add support. |
| **.env / config** | .env file | **Secrets Manager** (e.g. `OPENAI_API_KEY`) + **SSM Parameter Store** (non-secret config like `VECTOR_STORE_PATH`, `CHROMA_COLLECTION_NAME`). |

### EFS for vector_store (ECS)

- Create an EFS file system in the same VPC as the ECS tasks.
- Mount it in the container at the path used by the app (e.g. `/app/vector_store`).
- Set `VECTOR_STORE_PATH` to that path.
- Same EFS path can hold a `resumes/` directory if you prefer not to use S3 initially.

### S3 for resumes (optional)

- Bucket per environment (e.g. `resume-agent-resumes-prod`).
- Lifecycle: optional transition to Glacier for old uploads.
- IAM: only the app role (EC2 instance profile or ECS task role) needs read/write.
- Sync: at startup (e.g. `aws s3 sync s3://bucket/resumes /app/resumes`) or via a small script triggered after upload.

---

## 5. Docker Image (for ECS / App Runner)

Example **Dockerfile**:

```dockerfile
FROM python:3.12-slim

# System deps for PDF/image handling if needed
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN pip install -e .

# Streamlit port
ENV STREAMLIT_SERVER_PORT=8501
EXPOSE 8501

CMD ["streamlit", "run", "resume_agent/app.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

- Build and push to **ECR** in the target AWS account/region.
- For ECS: use Fargate-optimized base image if you need smaller footprint; adjust Python version to match (3.10+).

---

## 6. Configuration and Secrets on AWS

- **Secrets Manager**: store `OPENAI_API_KEY` (if used).
- **SSM Parameter Store** (e.g. `/resume-agent/prod/EMBEDDING_MODEL`): store non-secret env (e.g. `EMBEDDING_MODEL`, `VECTOR_STORE_PATH`, `CHROMA_COLLECTION_NAME`, scoring weights).

In the app, either:

- Use **boto3** to fetch secrets/params at startup and set `os.environ`, or  
- Use an **entrypoint script** that fetches from SSM/Secrets Manager and exports env vars before starting Streamlit.

Example (high level):

```bash
# Fetch from SSM and export
export $(aws ssm get-parameters-by-path --path "/resume-agent/prod" --with-decryption --query 'Parameters[*].[Name,Value]' --output text | sed 's/.*\///;s/\t/=/' | xargs)
streamlit run resume_agent/app.py ...
```

---

## 7. Networking and Security

| Item | Recommendation |
|------|----------------|
| **VPC** | Deploy app in private subnets; put ALB in public subnets. |
| **ALB** | Terminate HTTPS (ACM certificate), forward to Streamlit port (e.g. 8501). |
| **Security groups** | App: allow only from ALB. ALB: allow 443 from 0.0.0.0/0 (or restrict to your IPs). |
| **Route 53** | Optional: CNAME for your domain to the ALB. |
| **IAM** | EC2 instance profile or ECS task role with minimal permissions: ECR pull, S3 (if used), Secrets Manager/SSM read, CloudWatch logs. |

---

## 8. CI/CD (High Level)

- **Source**: GitHub (or CodeCommit).
- **Build**: CodeBuild or GitHub Actions – install deps, run tests, build Docker image, push to ECR.
- **Deploy**:  
  - **EC2**: CodeDeploy or Ansible to pull new image/artifact and restart the service.  
  - **ECS**: Update ECS service to use new image tag; rolling update.
- **Environments**: Use different ECR tags or different ECS services / EC2 stacks for staging vs prod.

---

## 9. Monitoring and Logging

- **Streamlit logs**: stdout/stderr → **CloudWatch Logs** (via CloudWatch agent on EC2 or ECS default log driver).
- **Metrics**: CPU, memory, disk (from CloudWatch); optionally custom metrics (e.g. number of resumes indexed, screening runs).
- **Alarms**: CPU &gt; 80%, memory &gt; 85%, or app health check failing (ALB target group).

---

## 10. Cost Considerations (Rough)

| Setup | Approximate monthly (us-east-1) |
|-------|--------------------------------|
| **EC2 t3.medium + 50 GB EBS + ALB** | ~$50–80 |
| **ECS Fargate (1 task 2 vCPU 4 GB) + EFS 10 GB + ALB** | ~$90–120 |
| **App Runner** | Per request + compute; estimate similarly to Fargate for always-on. |

Exact cost depends on traffic, storage growth, and data transfer.

---

## 11. Summary Checklist

- [ ] **Compute**: EC2 (single instance) or ECS Fargate; 2+ vCPU, 4+ GB RAM.
- [ ] **Persistent storage**: EBS (EC2) or EFS (ECS) for `vector_store` (and optionally `resumes`).
- [ ] **Optional**: S3 for resume files; sync or stream into app.
- [ ] **Secrets/config**: Secrets Manager + SSM Parameter Store; no .env in repo.
- [ ] **Container**: Dockerfile + ECR for ECS/App Runner.
- [ ] **Load balancer**: ALB with HTTPS (ACM).
- [ ] **Networking**: VPC, private app subnets, security groups.
- [ ] **CI/CD**: Build and push image; deploy to EC2 or ECS.
- [ ] **Monitoring**: CloudWatch Logs, metrics, alarms.

This tech stack keeps your existing application (Streamlit, ChromaDB, sentence-transformers) intact and maps it to AWS building blocks for a production-ready deployment.
