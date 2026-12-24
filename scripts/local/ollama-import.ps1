<#
.SYNOPSIS
  Import the Qwen3.5-9B Q4_K_M GGUF into Ollama as "bench-qwen3.5-9b-q4".
.DESCRIPTION
  Uses the same GGUF file as the llama.cpp Q4_K_M config. `ollama create` copies the file into the Ollama
  model store (~/.ollama/models), so it needs ~5.7 GB of free disk space. The import talks to a temporary
  bench Ollama server on 127.0.0.1:11500 (the same address configs/local-ollama-q4.yaml uses); it is
  started and stopped by this script. It never touches the Ollama tray app on port 11434.
  Run from the repo root:
    powershell -ExecutionPolicy Bypass -File scripts/local/ollama-import.ps1
#>
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$Modelfile = Join-Path $PSScriptRoot "Modelfile.qwen3.5-9b-q4"
$ModelName = "bench-qwen3.5-9b-q4"
$HostAddr = "127.0.0.1:11500"
$env:OLLAMA_HOST = $HostAddr

if (-not (Test-Path (Join-Path $RepoRoot "models\qwen3.5-9b\Qwen3.5-9B-Q4_K_M.gguf"))) {
    throw "Qwen3.5-9B-Q4_K_M.gguf is missing; download it first (see docs/inventory.md)"
}

$server = $null
try {
    $up = $false
    try { Invoke-RestMethod "http://$HostAddr/api/version" -TimeoutSec 2 | Out-Null; $up = $true } catch {}
    if ($up) {
        Write-Host "using the Ollama server already running on $HostAddr"
    } else {
        Write-Host "starting a temporary Ollama server on $HostAddr"
        $server = Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden -PassThru
        for ($i = 0; $i -lt 60; $i++) {
            try { Invoke-RestMethod "http://$HostAddr/api/version" -TimeoutSec 2 | Out-Null; $up = $true; break } catch { Start-Sleep -Seconds 1 }
        }
        if (-not $up) { throw "temporary Ollama server did not come up on $HostAddr" }
    }
    & ollama create $ModelName -f $Modelfile
    if ($LASTEXITCODE -ne 0) { throw "ollama create failed (exit $LASTEXITCODE)" }
    & ollama list
} finally {
    if ($server) {
        # Kill only the server we started, children first (the runners it spawned).
        & taskkill.exe /PID $server.Id /T /F | Out-Null
    }
}
