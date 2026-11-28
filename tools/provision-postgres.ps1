$ErrorActionPreference = "Stop"

$subscriptionId = "84e45a75-b64b-47d7-9357-b9e97842f1a1"
$resourceGroup = "rg-honeybpay-6295"
$location = "uksouth"
$databaseName = "doodoc"
$adminUser = "doodocadmin"
$serverName = ("doodoc-pg-" + (Get-Date -Format "MMddHHmm") + (New-Guid).ToString("N").Substring(0, 4)).ToLowerInvariant()
$secretFile = Join-Path (Get-Location) ".env.azure"
$resourceFile = Join-Path (Get-Location) ".azure\postgres-resource.json"

az account set --subscription $subscriptionId
$groupExists = az group exists --name $resourceGroup --subscription $subscriptionId
if ($groupExists.Trim() -ne "true") {
    throw "Target resource group does not exist: $resourceGroup"
}

$publicIp = (Invoke-RestMethod -Uri "https://api.ipify.org").ToString().Trim()
$password = ((New-Guid).ToString("N") + "-" + (New-Guid).ToString("N").Substring(0, 8) + "!aA")

Write-Host "Creating Azure Database for PostgreSQL Flexible Server..."
$previousErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$createOutput = az postgres flexible-server create `
    --subscription $subscriptionId `
    --resource-group $resourceGroup `
    --name $serverName `
    --location $location `
    --admin-user $adminUser `
    --admin-password $password `
    --database-name $databaseName `
    --sku-name Standard_B1ms `
    --tier Burstable `
    --storage-size 32 `
    --version 16 `
    --public-access $publicIp `
    --yes `
    --output none 2>&1
$createExitCode = $LASTEXITCODE
$ErrorActionPreference = $previousErrorActionPreference
if ($createExitCode -ne 0) {
    throw "PostgreSQL provisioning failed. Azure output was: $($createOutput -join ' ')"
}

$server = az postgres flexible-server show --subscription $subscriptionId --resource-group $resourceGroup --name $serverName --output json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or -not $server.id -or -not $server.fullyQualifiedDomainName) {
    throw "PostgreSQL server was not returned after creation."
}
$fqdn = $server.fullyQualifiedDomainName
$encodedPassword = [Uri]::EscapeDataString($password)
$databaseUrl = "postgresql://${adminUser}:${encodedPassword}@${fqdn}:5432/${databaseName}?sslmode=require"

Set-Content -LiteralPath $secretFile -Value "DATABASE_URL=$databaseUrl" -Encoding utf8
$resource = [ordered]@{
    subscriptionId = $subscriptionId
    resourceGroup = $resourceGroup
    serverName = $serverName
    resourceId = $server.id
    fullyQualifiedDomainName = $fqdn
    databaseName = $databaseName
    adminUser = $adminUser
    location = $location
}
$resource | ConvertTo-Json | Set-Content -LiteralPath $resourceFile -Encoding utf8

$env:DATABASE_URL = $databaseUrl
$python = Join-Path (Get-Location) "backend\.venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Backend virtual environment is missing: $python"
}
& $python (Join-Path (Get-Location) "backend\tools\apply_migrations.py")
if ($LASTEXITCODE -ne 0) {
    throw "PostgreSQL server was created, but migrations failed."
}

Write-Host "PostgreSQL server created and migrations applied."
Write-Host "Server: $serverName"
Write-Host "Resource ID: $($server.id)"
Write-Host "Database: $databaseName"
Write-Host "Temporary firewall access was limited to the current public IP: $publicIp"
