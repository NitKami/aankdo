# Deploys Aankdo to Google Cloud Run.
# Run from the aankdo folder in PowerShell:   .\deploy.ps1 -ProjectId your-project-id
# Needs the Google Cloud CLI (gcloud) installed and `gcloud auth login` done once,
# and a Gemini API key stored in Secret Manager as "gemini-api-key" (see README).
# If Windows blocks the script, run:   powershell -ExecutionPolicy Bypass -File .\deploy.ps1 -ProjectId your-project-id

param(
    [Parameter(Mandatory = $true)][string]$ProjectId,
    [string]$Region = "asia-southeast1",   # Singapore: close to India and supports custom domains
    [string]$Service = "aankdo"
)

$ErrorActionPreference = "Stop"

Write-Host "`n==> Using project $ProjectId in $Region" -ForegroundColor Cyan
gcloud config set project $ProjectId

Write-Host "`n==> Enabling the Google Cloud services Aankdo needs (one-time, ~1 min)" -ForegroundColor Cyan
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com

# Cloud Run uses the default compute service account; let it call Gemini on Vertex AI
$ProjectNumber = gcloud projects describe $ProjectId --format="value(projectNumber)"
$ServiceAccount = "$ProjectNumber-compute@developer.gserviceaccount.com"
Write-Host "`n==> Allowing $ServiceAccount to read the Gemini key and build from source" -ForegroundColor Cyan
gcloud secrets add-iam-policy-binding gemini-api-key --member="serviceAccount:$ServiceAccount" --role="roles/secretmanager.secretAccessor" | Out-Null
gcloud projects add-iam-policy-binding $ProjectId --member="serviceAccount:$ServiceAccount" --role="roles/cloudbuild.builds.builder" --condition=None | Out-Null

# A random secret for signing login tokens (new on every deploy, so users log in again)
$Secret = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 48 | ForEach-Object { [char]$_ })

Write-Host "`n==> Building and deploying (first time takes ~5 min)" -ForegroundColor Cyan
gcloud run deploy $Service `
    --source . `
    --region $Region `
    --allow-unauthenticated `
    --memory 1Gi `
    --cpu 1 `
    --min-instances 0 `
    --max-instances 1 `
    --timeout 120 `
    --set-secrets "GEMINI_API_KEY=gemini-api-key:latest" `
    --set-env-vars "AANKDO_SECRET_KEY=$Secret"

$Url = gcloud run services describe $Service --region $Region --format="value(status.url)"
Write-Host "`nAankdo is live at: $Url" -ForegroundColor Green
