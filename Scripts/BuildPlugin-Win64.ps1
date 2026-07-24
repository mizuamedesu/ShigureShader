[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$EngineRoot,

    [Parameter(Mandatory = $true)]
    [string]$OutputDir
)

$ErrorActionPreference = "Stop"

$resolvedEngineRoot = (Resolve-Path -LiteralPath $EngineRoot).Path
$runUat = Join-Path $resolvedEngineRoot "Engine\Build\BatchFiles\RunUAT.bat"
$pluginFile = [System.IO.Path]::GetFullPath(
    (Join-Path $PSScriptRoot "..\ShigureShader.uplugin")
)
$resolvedOutputDir = [System.IO.Path]::GetFullPath($OutputDir)

if (-not (Test-Path -LiteralPath $runUat -PathType Leaf)) {
    throw "RunUAT.bat was not found under EngineRoot: $runUat"
}

if (-not (Test-Path -LiteralPath $pluginFile -PathType Leaf)) {
    throw "ShigureShader.uplugin was not found: $pluginFile"
}

if (Test-Path -LiteralPath $resolvedOutputDir) {
    $existingOutput = Get-ChildItem -LiteralPath $resolvedOutputDir -Force
    if ($existingOutput) {
        throw "OutputDir must be empty to avoid overwriting files: $resolvedOutputDir"
    }
}

& $runUat BuildPlugin `
    "-Plugin=$pluginFile" `
    "-Package=$resolvedOutputDir" `
    -TargetPlatforms=Win64 `
    -Rocket

if ($LASTEXITCODE -ne 0) {
    throw "ShigureShader Win64 build failed with exit code $LASTEXITCODE"
}

Write-Host "ShigureShader Win64 package created at $resolvedOutputDir"
