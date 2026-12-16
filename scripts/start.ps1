param([switch]$SkipBuild)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw 'Install Docker Desktop or Docker Engine with Docker Compose first.'
}

docker info --format '{{.OSType}}' | ForEach-Object {
    if ($_ -ne 'linux') { throw 'Switch Docker Desktop to Linux containers.' }
}
if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop and wait for the Linux engine.' }

Push-Location -LiteralPath $projectRoot
try {
    if (-not (Test-Path -LiteralPath '.env' -PathType Leaf)) {
        $encoding = New-Object System.Text.UTF8Encoding($false)
        $generator = [Security.Cryptography.RandomNumberGenerator]::Create()
        try {
            $values = foreach ($key in @(
                'POSTGRES_PASSWORD', 'IDENTITY_DB_PASSWORD', 'CATALOG_DB_PASSWORD',
                'LEARNING_DB_PASSWORD', 'JWT_SECRET'
            )) {
                $bytes = New-Object byte[] 32
                $generator.GetBytes($bytes)
                "$key=$([BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant())"
            }
            $file = [IO.File]::Open((Join-Path $projectRoot '.env'), 'CreateNew', 'Write', 'None')
            try {
                $content = $encoding.GetBytes(($values -join "`n") + "`n")
                $file.Write($content, 0, $content.Length)
            } finally {
                $file.Dispose()
            }
        } finally {
            $generator.Dispose()
        }
    }

    if (-not $SkipBuild) {
        docker compose build gateway
        if ($LASTEXITCODE -ne 0) { throw 'Docker could not build the backend image.' }
    }

    docker compose up --wait --wait-timeout 180 --no-build
    if ($LASTEXITCODE -ne 0) {
        docker compose ps --all
        docker compose logs --tail 35
        throw 'Docker Compose did not bring all services online.'
    }

    $endpoint = docker compose port gateway 8000
    if ($LASTEXITCODE -ne 0) { throw 'Could not resolve the gateway port.' }
    Write-Output "API     http://$endpoint"
    Write-Output "Swagger http://$endpoint/docs"
} finally {
    Pop-Location
}
