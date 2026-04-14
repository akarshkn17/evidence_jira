# Deployment Guide

## Deployment target

Deploy both services to **Google Cloud Run**.

Services:
- `jira-mcp-server`
- `jira-client-app`

Supporting services:
- Artifact Registry
- Secret Manager
- Cloud Storage
- Cloud Logging
- Cloud Monitoring
- IAM service accounts

---

## Environments

Support at least:
- dev
- staging
- prod

Use separate:
- Cloud Run services
- service accounts
- secrets
- GCS prefixes or buckets

---

## Required GCP resources

### 1. Artifact Registry
Stores container images.

### 2. Cloud Storage bucket
Stores evidence bundles and screenshots.

Suggested:
- bucket versioning enabled
- lifecycle policy for retention management
- optionally retention lock if required by policy

### 3. Secret Manager
Stores:
- Jira API token
- Jira integration email
- LLM credentials if needed
- screenshot session bootstrap secrets if used

### 4. Service accounts
Recommended:
- `sa-jira-mcp-server`
- `sa-jira-client-app`

### 5. IAM bindings
Grant only minimum required access.

---

## Recommended IAM model

### jira-mcp-server service account
Needs:
- Secret Manager secret accessor for Jira secrets
- logging writer
- monitoring metric writer if needed

### jira-client-app service account
Needs:
- Cloud Storage object creator/viewer on evidence bucket
- Secret Manager secret accessor for app-side secrets
- Cloud Run invoker on jira-mcp-server
- logging writer

---

## Cloud Run settings

### jira-mcp-server
Recommended baseline:
- CPU: small
- memory: 512Mi to 1Gi depending response size
- min instances: 0
- max instances: modest cap
- ingress: internal or authenticated only
- timeout: moderate
- concurrency: moderate

### jira-client-app
Recommended baseline:
- CPU: small to medium
- memory: 512Mi to 1Gi
- min instances: 0
- max instances: modest cap
- timeout: longer if screenshots are enabled
- concurrency: low/moderate depending UI pattern

If screenshots run inside the same service, give more memory and timeout.
A cleaner long-term path is a separate screenshot worker if needed later.

---

## Secret strategy

Use Secret Manager references in Cloud Run environment or mounted files.

Do not:
- commit secrets to git
- store secrets in `.env` for production
- log secrets
- pass secrets through front-end calls

---

## Terraform structure

```text
infra/terraform/
  modules/
    artifact_registry/
    cloud_run_service/
    gcs_bucket/
    service_account/
    secret_manager/
    iam_bindings/
  environments/
    dev/
    staging/
    prod/
```

---

## Suggested Terraform resources

- `google_artifact_registry_repository`
- `google_storage_bucket`
- `google_service_account`
- `google_project_iam_member`
- `google_secret_manager_secret`
- `google_secret_manager_secret_version`
- `google_cloud_run_v2_service`
- optional monitoring resources

---

## Deployment flow

```mermaid
flowchart LR
    A[Build container images] --> B[Push to Artifact Registry]
    B --> C[Provision infra with Terraform]
    C --> D[Create / update secrets]
    D --> E[Deploy jira-mcp-server]
    E --> F[Deploy jira-client-app]
    F --> G[Validate health checks]
    G --> H[Run smoke test]
```

---

## Example gcloud-based flow

### Build and push
```bash
gcloud auth login
gcloud config set project <PROJECT_ID>

gcloud artifacts repositories create jira-evidence   --repository-format=docker   --location=<REGION>

gcloud builds submit --tag <REGION>-docker.pkg.dev/<PROJECT_ID>/jira-evidence/jira-mcp-server:latest -f Dockerfile.mcp .
gcloud builds submit --tag <REGION>-docker.pkg.dev/<PROJECT_ID>/jira-evidence/jira-client-app:latest -f Dockerfile.client .
```

### Create bucket
```bash
gcloud storage buckets create gs://<BUCKET_NAME> --location=<REGION>
gcloud storage buckets update gs://<BUCKET_NAME> --versioning
```

### Create secrets
```bash
printf '%s' '<JIRA_API_TOKEN>' | gcloud secrets create jira-api-token --data-file=-
printf '%s' '<JIRA_EMAIL>' | gcloud secrets create jira-email --data-file=-
```

### Deploy MCP server
```bash
gcloud run deploy jira-mcp-server   --image <REGION>-docker.pkg.dev/<PROJECT_ID>/jira-evidence/jira-mcp-server:latest   --region <REGION>   --service-account sa-jira-mcp-server@<PROJECT_ID>.iam.gserviceaccount.com   --no-allow-unauthenticated
```

### Deploy client app
```bash
gcloud run deploy jira-client-app   --image <REGION>-docker.pkg.dev/<PROJECT_ID>/jira-evidence/jira-client-app:latest   --region <REGION>   --service-account sa-jira-client-app@<PROJECT_ID>.iam.gserviceaccount.com
```

---

## Service-to-service auth

The client app should call the MCP server using authenticated Cloud Run invocation.

Pattern:
1. client app obtains ID token for target service
2. client app sends authenticated request to MCP server
3. MCP server validates Cloud Run auth at platform level

---

## Networking guidance

Default recommendation:
- keep MCP private/authenticated
- expose client app only as needed
- avoid custom VPC complexity unless enterprise policy requires it

---

## Rollout checklist

- images built and tagged
- secrets created
- service accounts created
- IAM bindings applied
- GCS bucket ready
- Cloud Run services deployed
- health endpoints passing
- smoke tests passing
- evidence upload verified
- screenshot flow validated if enabled

---

## Operational notes

For low-usage environments:
- min instances = 0
- keep regions close to Jira users if feasible
- use structured logging instead of managing your own logging pipeline first
- only add DB persistence if request history must be queryable beyond GCS artifacts
