param(
    [ValidatePattern('^behaviourlens-[a-z0-9-]+$')]
    [string]$Project = 'behaviourlens-engineering',
    [ValidateRange(1024, 65535)]
    [int]$Port = 18205
)
$ErrorActionPreference = 'Stop'
$container = "$Project-fault-api"
$url = "http://127.0.0.1:$Port"
function Invoke-VerificationCompose {
    docker compose -p $Project @args
    if ($LASTEXITCODE -ne 0) { throw "Compose verification command failed" }
}
function Wait-ForServiceStatus ([string]$Path, [int]$Expected) {
    for ($attempt=0; $attempt -lt 90; $attempt++) {
        try {
            $response = Invoke-WebRequest -Uri "$url$Path" -UseBasicParsing -SkipHttpErrorCheck -TimeoutSec 3
            if ([int]$response.StatusCode -eq $Expected) { return }
        } catch {
            Start-Sleep -Milliseconds 300
        }
        Start-Sleep -Seconds 1
    }
    throw "Expected status $Expected from $Path"
}
Invoke-VerificationCompose run --rm --no-deps -d --name $container -p "127.0.0.1:${Port}:8000" api
try {
    Wait-ForServiceStatus '/ready' 200
    Invoke-VerificationCompose stop redis
    Wait-ForServiceStatus '/ready' 503
    Wait-ForServiceStatus '/health' 200
    Invoke-VerificationCompose start redis
    Wait-ForServiceStatus '/ready' 200
    Write-Output 'Redis outage and readiness recovery verified'
    Invoke-VerificationCompose stop db
    Wait-ForServiceStatus '/ready' 503
    Wait-ForServiceStatus '/health' 200
    Invoke-VerificationCompose start db
    Wait-ForServiceStatus '/ready' 200
    Write-Output 'PostgreSQL outage and readiness recovery verified'
    Invoke-VerificationCompose kill -s SIGKILL worker
    Invoke-VerificationCompose up -d --no-build worker beat
    Invoke-VerificationCompose run --rm --no-deps -T api python smoke.py
    Write-Output 'Worker kill, restart and fresh scheduled work verified'
} finally {
    docker stop $container
    Invoke-VerificationCompose start db redis
}

