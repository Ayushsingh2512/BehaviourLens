param(
    [ValidatePattern('^behaviourlens-[a-z0-9-]+$')]
    [string]$Project = 'behaviourlens-engineering'
)
$ErrorActionPreference = 'Stop'
$container = "$Project-fault-api"
function Invoke-VerificationCompose {
    docker compose -p $Project @args
    if ($LASTEXITCODE -ne 0) { throw "Compose verification command failed" }
}
function Wait-ForServiceStatus ([string]$Path, [int]$Expected) {
    $probe = @'
import http.client, sys
connection = http.client.HTTPConnection("127.0.0.1", 8000, timeout=3)
connection.request("GET", sys.argv[1])
print(connection.getresponse().status)
'@
    for ($attempt=0; $attempt -lt 120; $attempt++) {
        $status = docker exec $container python -c $probe $Path 2>$null
        if ($LASTEXITCODE -eq 0 -and "$status".Trim() -eq "$Expected") { return }
        Start-Sleep -Seconds 1
    }
    docker logs --tail 10 $container
    throw "Expected status $Expected from $Path"
}
Invoke-VerificationCompose run --rm --no-deps -d --name $container api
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

