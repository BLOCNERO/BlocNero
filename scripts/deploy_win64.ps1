param(
    [switch]$Rollback,
    [switch]$RestartPoolAndDash
)

$ErrorActionPreference = "Stop"
$ReleaseDir = "E:\blocuniverse\BLOCNERO-core\release-win64"
$ProdDir    = "E:\xmrig+proxyottimizzatore\xmrig-6.22.2\xdag"
$BackupDir  = Join-Path $ProdDir "backup_pre_blocnero"
$PoolBatch  = "\\wsl.localhost\Ubuntu\home\lillo\BLOC-OFFICIAL-POOL-master\AVVIA_BLOCUNIVERSALPOOL.bat"
$Files      = @("BLOCd.exe", "BLOC-service.exe", "BLOCWallet.exe", "miner.exe")

Write-Host "=== BLOCNERO Win64 Safe Deploy / Rollback ===" -ForegroundColor Cyan
Write-Host "Release Dir : $ReleaseDir"
Write-Host "Prod Dir    : $ProdDir"
Write-Host "Data Dir    : $ProdDir\blockchainbloc (INTOUCHABLE)"

if ($Rollback) {
    if (-not (Test-Path $BackupDir)) {
        throw "Backup folder not found: $BackupDir"
    }
    Write-Host "[1/3] Stopping running BLOCd / BLOC-service..." -ForegroundColor Yellow
    Get-Process BLOCd, "BLOC-service" -ErrorAction SilentlyContinue | Stop-Process -Force
    Start-Sleep -Seconds 2

    Write-Host "[2/3] Restoring original binaries from $BackupDir..." -ForegroundColor Yellow
    foreach ($f in $Files) {
        $bak = Join-Path $BackupDir $f
        if (Test-Path $bak) {
            Copy-Item -Path $bak -Destination (Join-Path $ProdDir $f) -Force
            Write-Host "  Restored $f" -ForegroundColor Green
        }
    }
    Write-Host "[3/3] Rollback complete. Launch $PoolBatch to start." -ForegroundColor Green
    exit 0
}

foreach ($f in @("BLOCd.exe", "BLOC-service.exe", "BLOCWallet.exe")) {
    if (-not (Test-Path (Join-Path $ReleaseDir $f))) {
        throw "Missing compiled binary in ${ReleaseDir}: $f"
    }
}

Write-Host "[1/4] Creating backup of existing binaries (if not already backed up)..." -ForegroundColor Yellow
if (-not (Test-Path $BackupDir)) {
    New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
    foreach ($f in $Files) {
        $orig = Join-Path $ProdDir $f
        if (Test-Path $orig) {
            Copy-Item -Path $orig -Destination (Join-Path $BackupDir $f) -Force
            Write-Host "  Backed up $f -> backup_pre_blocnero\$f" -ForegroundColor Green
        }
    }
} else {
    Write-Host "  Backup folder already exists (preserving first original backup)." -ForegroundColor DarkGray
}

Write-Host "[2/4] Stopping running BLOCd.exe and BLOC-service.exe safely..." -ForegroundColor Yellow
Get-Process BLOCd, "BLOC-service" -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 2

Write-Host "[3/4] Copying new BLOCNERO Win64 binaries..." -ForegroundColor Yellow
foreach ($f in $Files) {
    $src = Join-Path $ReleaseDir $f
    if (Test-Path $src) {
        Copy-Item -Path $src -Destination (Join-Path $ProdDir $f) -Force
        Write-Host "  Deployed $f" -ForegroundColor Green
    }
}

if ($RestartPoolAndDash) {
    Write-Host "[4/4] Restarting WSL init.js + dash.py so config.json (1% fee) and V6 pool.js reload..." -ForegroundColor Yellow
    wsl.exe -d Ubuntu -u root -e bash -c "pkill -f 'node.*init.js' || true; pkill -f 'dash.py' || true; sleep 1"
    Write-Host "  Starting AVVIA_BLOCUNIVERSALPOOL.bat..." -ForegroundColor Cyan
    Start-Process cmd.exe -ArgumentList "/c `"$PoolBatch`""
} else {
    Write-Host "[4/4] Binaries deployed! blockchainbloc & lillot.wallet untouched." -ForegroundColor Green
    Write-Host "      Run AVVIA_BLOCUNIVERSALPOOL.bat (after closing old WSL init.js window) to load 1% fee & BLOCNERO." -ForegroundColor Cyan
}
