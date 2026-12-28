param(
    [Parameter(Mandatory=$true)][string]$Bin,
    [int]$Port = 18753,
    [string]$Output = 'docs/audit-evidence/native-postgres-audit.txt'
)
$ErrorActionPreference = 'Stop'
$root = (Get-Location).Path
$stage = Join-Path $root ('.verification-clean/pg-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force $stage | Out-Null
$data = Join-Path $stage 'data'
$serverLog = Join-Path $stage 'postgres.log'
$passwordFile = Join-Path $stage 'password.txt'
$password = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$env:PGPASSWORD = $password
$env:PGHOST = '127.0.0.1'
$env:PGPORT = "$Port"
$env:PGUSER = 'lens'
$env:REDIS_URL = ''
$env:PYTHONPATH = $root
$python = Join-Path $root '.venv/Scripts/python.exe'

function Invoke-Checked([string]$program, [string[]]$options) {
    & $program @options
    if ($LASTEXITCODE -ne 0) { throw "$(Split-Path $program -Leaf) exited $LASTEXITCODE" }
}

Start-Transcript -LiteralPath $Output | Out-Null
try {
    Set-Content -LiteralPath $passwordFile -Value $password -Encoding ascii
    try {
        Invoke-Checked (Join-Path $Bin 'initdb.exe') @('-D',$data,'-U','lens','--auth=scram-sha-256',"--pwfile=$passwordFile",'--no-locale','-E','UTF8')
    } finally {
        Remove-Item -LiteralPath $passwordFile -ErrorAction SilentlyContinue
    }
    $ctl = Join-Path $Bin 'pg_ctl.exe'
    $psql = Join-Path $Bin 'psql.exe'
    Invoke-Checked $ctl @('-D',$data,'-l',$serverLog,'-o',"-p $Port -h 127.0.0.1 -c shared_buffers=32MB -c max_connections=24",'-w','-t','30','start')
    try {
        foreach ($database in 'fresh_audit','upgraded_audit','restored_audit') {
            Invoke-Checked (Join-Path $Bin 'createdb.exe') @($database)
        }
        $origin = "postgresql+psycopg://lens:" + $password + "@127.0.0.1:$Port/"
        $env:DATABASE_URL = $origin + 'fresh_audit'
        Invoke-Checked $python @('-m','alembic','upgrade','head')
        Invoke-Checked $python @('audit/postgres_checks.py')
        $env:DATABASE_URL = $origin + 'upgraded_audit'
        Invoke-Checked $python @('-m','alembic','upgrade','002')
        $insert = "INSERT INTO records (id, project, kind, created, data) VALUES ('migration-audit', 'migration-audit', 'audit', 1, '{}');"
        Invoke-Checked $psql @('-X','-v','ON_ERROR_STOP=1','-d','upgraded_audit','-c',$insert)
        Invoke-Checked $python @('-m','alembic','upgrade','head')
        $row = & $psql -X -At -d upgraded_audit -c "SELECT count(*) FROM records WHERE id = 'migration-audit'"
        if ($row -ne '1') { throw 'Upgrade did not preserve the existing row' }
        Write-Output 'Upgrade from 002 preserved the existing row'
        Invoke-Checked $python @('audit/postgres_checks.py')
        $dump = Join-Path $stage 'audit.dump'
        Invoke-Checked (Join-Path $Bin 'pg_dump.exe') @('-Fc','-f',$dump,'upgraded_audit')
        Invoke-Checked (Join-Path $Bin 'pg_restore.exe') @('--exit-on-error','-d','restored_audit',$dump)
        $revision = & $psql -X -At -d restored_audit -c 'SELECT version_num FROM alembic_version'
        $restored = & $psql -X -At -d restored_audit -c "SELECT count(*) FROM records WHERE id = 'migration-audit'"
        if ($revision -ne '003' -or $restored -ne '1') { throw 'Restore verification failed' }
        Write-Output 'Backup/restore retained revision 003 and the sentinel row'
        Invoke-Checked $ctl @('-D',$data,'-m','fast','-w','-t','30','restart')
        $env:DATABASE_URL = $origin + 'restored_audit'
        Invoke-Checked $python @('audit/postgres_checks.py')
        Write-Output 'Database accepted scoped traffic after native restart'
    } finally {
        & $ctl -D $data -m fast -w -t 30 stop
    }
} finally {
    Remove-Item Env:PGPASSWORD,Env:DATABASE_URL -ErrorAction SilentlyContinue
    Stop-Transcript | Out-Null
}
