# Deploys Aankdo to Google Cloud Run with Cloud SQL (Postgres) and Cloud Storage.
# Run from the aankdo folder in PowerShell:   .\deploy.ps1 -ProjectId your-project-id
# Needs the Google Cloud CLI (gcloud) installed and `gcloud auth login` done once,
# and a Gemini API key stored in Secret Manager as "gemini-api-key" (see README).
# If Windows blocks the script, run:   powershell -ExecutionPolicy Bypass -File .\deploy.ps1 -ProjectId your-project-id

param(
    [Parameter(Mandatory = $true)][string]$ProjectId,
    [string]$Region = "asia-southeast1",   # Singapore: close to India and supports custom domains
    [string]$Service = "aankdo",
    [string]$Instance = "aankdo-db"
)

$ErrorActionPreference = "Stop"
$Bucket = "$ProjectId-data"
$Connection = "${ProjectId}:${Region}:${Instance}"

function New-RandomHex([int]$Bytes) {
    $b = New-Object byte[] $Bytes
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
    ($b | ForEach-Object { $_.ToString("x2") }) -join ""
}
function Test-Secret([string]$Name) {
    gcloud secrets describe $Name --format="value(name)" 2>$null | Out-Null
    return $LASTEXITCODE -eq 0
}
function New-Secret([string]$Name, [string]$Value) {
    $tmp = New-TemporaryFile
    [System.IO.File]::WriteAllText($tmp, $Value)
    gcloud secrets create $Name --data-file="$tmp" | Out-Null
    Remove-Item $tmp
}

Write-Host "`n==> Using project $ProjectId in $Region" -ForegroundColor Cyan
gcloud config set project $ProjectId

Write-Host "`n==> Enabling the Google Cloud services Aankdo needs (one-time, ~1 min)" -ForegroundColor Cyan
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com sqladmin.googleapis.com storage.googleapis.com

$ProjectNumber = gcloud projects describe $ProjectId --format="value(projectNumber)"
$ServiceAccount = "$ProjectNumber-compute@developer.gserviceaccount.com"

# --- Cloud Storage bucket for uploaded files ---
gcloud storage buckets describe "gs://$Bucket" 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "`n==> Creating bucket gs://$Bucket" -ForegroundColor Cyan
    gcloud storage buckets create "gs://$Bucket" --location=$Region --uniform-bucket-level-access
}

# --- Cloud SQL Postgres for accounts (first run takes ~10 min) ---
gcloud sql instances describe $Instance 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "`n==> Creating Cloud SQL instance $Instance (about 10 minutes, first run only)" -ForegroundColor Cyan
    gcloud sql instances create $Instance --database-version=POSTGRES_16 --edition=ENTERPRISE --tier=db-f1-micro `
        --region=$Region --storage-size=10 --storage-type=HDD --availability-type=zonal
    gcloud sql databases create aankdo --instance=$Instance
}
if (-not (Test-Secret "aankdo-database-url")) {
    $DbPassword = New-RandomHex 24
    gcloud sql users create aankdo --instance=$Instance --password=$DbPassword | Out-Null
    New-Secret "aankdo-database-url" "postgresql+psycopg://aankdo:$DbPassword@/aankdo?host=/cloudsql/$Connection"
    $DbPassword = $null
}
# A fixed secret for signing login tokens, so people stay logged in across deploys
if (-not (Test-Secret "aankdo-secret-key")) { New-Secret "aankdo-secret-key" (New-RandomHex 32) }

Write-Host "`n==> Giving $ServiceAccount access to the secrets, database and bucket" -ForegroundColor Cyan
foreach ($s in @("gemini-api-key", "aankdo-database-url", "aankdo-secret-key")) {
    gcloud secrets add-iam-policy-binding $s --member="serviceAccount:$ServiceAccount" --role="roles/secretmanager.secretAccessor" | Out-Null
}
gcloud projects add-iam-policy-binding $ProjectId --member="serviceAccount:$ServiceAccount" --role="roles/cloudbuild.builds.builder" --condition=None | Out-Null
gcloud projects add-iam-policy-binding $ProjectId --member="serviceAccount:$ServiceAccount" --role="roles/cloudsql.client" --condition=None | Out-Null
gcloud storage buckets add-iam-policy-binding "gs://$Bucket" --member="serviceAccount:$ServiceAccount" --role="roles/storage.objectAdmin" | Out-Null

Write-Host "`n==> Building and deploying (first time takes ~5 min)" -ForegroundColor Cyan
gcloud run deploy $Service `
    --source . `
    --region $Region `
    --allow-unauthenticated `
    --memory 1Gi `
    --cpu 1 `
    --min-instances 0 `
    --max-instances 2 `
    --timeout 120 `
    --add-cloudsql-instances $Connection `
    --set-secrets "GEMINI_API_KEY=gemini-api-key:latest,DATABASE_URL=aankdo-database-url:latest,AANKDO_SECRET_KEY=aankdo-secret-key:latest" `
    --set-env-vars "AANKDO_BUCKET=$Bucket,GOOGLE_GENAI_USE_VERTEXAI=false"

$Url = gcloud run services describe $Service --region $Region --format="value(status.url)"
Write-Host "`nAankdo is live at: $Url" -ForegroundColor Green
