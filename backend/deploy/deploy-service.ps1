# Build and redeploy backend services on this machine, by hand.
# Only the services you name are rebuilt and restarted; the rest keep running.
#
#   .\deploy\deploy-service.ps1 authentication-service
#   .\deploy\deploy-service.ps1 profile-service dashboard-service
#   .\deploy\deploy-service.ps1 all          # after changing shared/ or requirements
#
# Runs the same deploy/build.sh + deploy/up.sh as the GitLab pipeline, inside a
# docker:cli container that talks to this machine's Docker.

param(
    [Parameter(Mandatory = $true, Position = 0, ValueFromRemainingArguments = $true)]
    [string[]]$Services
)

$ErrorActionPreference = "Stop"
$env:PATH = "D:\Docker\app\resources\bin;$env:PATH"
$backend = Split-Path -Parent $PSScriptRoot

if ($Services -contains "all") {
    $Services = Get-ChildItem "$backend\services" -Directory | ForEach-Object Name
}
foreach ($s in $Services) {
    if (-not (Test-Path "$backend\services\$s")) { throw "Unknown service '$s'. Folders: $((Get-ChildItem "$backend\services" -Directory).Name -join ', ')" }
}

# Images are labelled with the commit they are built from, so the server can be
# verified against main. Refuse to deploy uncommitted edits: that would put code
# on the server that is not in git under a commit label that doesn't contain it.
$git = "C:\Program Files\Git\cmd\git.exe"
$dirty = & $git -C $backend status --porcelain --untracked-files=no -- services shared Dockerfile docker-compose.yml pyproject.toml
if ($dirty) { throw "Uncommitted changes - commit (and merge to main) first:`n$($dirty -join "`n")" }
$revision = (& $git -C $backend rev-parse HEAD).Trim()

$tag = "local-" + (Get-Date -Format "yyyyMMddHHmmss")
$list = $Services -join " "
Write-Host "Building and deploying: $list  (commit $($revision.Substring(0,8)))"

docker run --rm `
    -v /var/run/docker.sock:/var/run/docker.sock `
    -v "${backend}:/src" `
    -v "D:\vora-deploy\config:/deploy-config:ro" `
    -w /src `
    -e "REVISION=$revision" `
    docker:28-cli sh -c "sh deploy/build.sh $tag $list && sh deploy/up.sh $tag $list"
if ($LASTEXITCODE -ne 0) { throw "deploy failed" }

docker ps --filter name=vora- --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
