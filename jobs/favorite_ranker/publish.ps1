param(
    [Parameter(Mandatory = $true)]
    [string]$FunctionAppName
)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$stagingPath = Join-Path ([System.IO.Path]::GetTempPath()) (
    'what-to-eat-favorite-ranker-' + [guid]::NewGuid().ToString('N')
)

New-Item -ItemType Directory -Path $stagingPath | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'function_app.py') -Destination $stagingPath
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'host.json') -Destination $stagingPath
Copy-Item -LiteralPath (Join-Path $projectRoot 'requirements.txt') -Destination $stagingPath

Push-Location -LiteralPath $stagingPath
try {
    & func azure functionapp publish $FunctionAppName
    if ($LASTEXITCODE -ne 0) {
        throw "Azure Functions publish failed with exit code $LASTEXITCODE."
    }
}
finally {
    Pop-Location
}

Write-Host "Staged function package kept at: $stagingPath"
