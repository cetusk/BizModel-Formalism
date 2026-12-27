param(
    [ValidateSet("both", "pdf", "en", "all", "all-en", "check")]
    [string]$Mode = "both",
    [switch]$RebuildImage
)

$ErrorActionPreference = "Continue"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Image = "bizmodel-tex:latest"

# Ensure Docker daemon is reachable (start Docker Desktop if needed)
$null = & docker info 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "==> Starting Docker Desktop..."
    $null = & docker desktop start 2>&1
    $ok = $false
    for ($i = 0; $i -lt 45; $i++) {
        $null = & docker info 2>&1
        if ($LASTEXITCODE -eq 0) { $ok = $true; break }
        Start-Sleep -Seconds 2
    }
    if (-not $ok) {
        Write-Error "Docker daemon is not running. Start Docker Desktop and retry."
        exit 1
    }
}

# Build TeX image if missing or requested
$hasImg = docker images -q $Image
if ($RebuildImage -or [string]::IsNullOrWhiteSpace($hasImg)) {
    Write-Host "==> Building Docker image $Image (TeX Live + Noto CJK)..."
    docker build -t $Image $Root
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host "==> Running mode '$Mode' in $Image..."
switch ($Mode) {
    "both" {
        docker run --rm -v "${Root}:/work" -w /work $Image bash -c "sed 's/\r$//' scripts/build-pdfs.sh | bash"
    }
    "check" {
        docker run --rm -v "${Root}:/work" -w /work $Image python3 scripts/check.py
    }
    default {
        docker run --rm -v "${Root}:/work" -w /work $Image bash -c "sed 's/\r$//' scripts/build.sh | bash -s -- $Mode"
    }
}
exit $LASTEXITCODE
