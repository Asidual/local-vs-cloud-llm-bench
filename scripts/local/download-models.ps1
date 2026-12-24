<#
.SYNOPSIS
  Download the Qwen3.5-9B Q8_0 and BF16 GGUF files used by the local benchmark.
.DESCRIPTION
  Files come from the pinned Hugging Face revision, are downloaded to "<name>.part" (resumable), and are
  renamed to their final name only after the size and sha256 match. Files already present with the right
  hash are skipped. Any mismatch is fatal. Run from the repo root:
    powershell -ExecutionPolicy Bypass -File scripts/local/download-models.ps1
  Log every download in docs/inventory.md (CLAUDE.md rule).
#>
$ErrorActionPreference = "Stop"

$Revision = "3885219b6810b007914f3a7950a8d1b469d598a5"
$BaseUrl = "https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/$Revision"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$ModelDir = Join-Path $RepoRoot "models\qwen3.5-9b"

$Files = @(
    @{ Name = "Qwen3.5-9B-Q8_0.gguf"; Size = 9527502048; Sha256 = "809626574d0cb43d4becfa56169980da2bb448f2299270f7be443cb89d0a6ae4" },
    @{ Name = "Qwen3.5-9B-BF16.gguf"; Size = 17920697312; Sha256 = "daebe40eeea7057c1cdf35ac56d13f507d8bf12171bbb7a6b6b0d3f05439159a" }
)

function Test-Gguf([string]$Path, [long]$Size, [string]$Sha256) {
    if ((Get-Item $Path).Length -ne $Size) {
        throw "size mismatch for ${Path}: got $((Get-Item $Path).Length), expected $Size"
    }
    $actual = (Get-FileHash -Algorithm SHA256 $Path).Hash.ToLowerInvariant()
    if ($actual -ne $Sha256) {
        throw "sha256 mismatch for ${Path}: got $actual, expected $Sha256"
    }
}

New-Item -ItemType Directory -Force $ModelDir | Out-Null
foreach ($f in $Files) {
    $final = Join-Path $ModelDir $f.Name
    $part = "$final.part"
    if (Test-Path $final) {
        Write-Host "checking existing $($f.Name) ..."
        Test-Gguf $final $f.Size $f.Sha256
        Write-Host "OK (already present): $($f.Name)"
        continue
    }
    Write-Host "downloading $($f.Name) ($($f.Size) bytes) ..."
    # curl.exe ships with Windows 10+; -C - resumes a partial .part file.
    & curl.exe -L --fail --retry 5 --retry-delay 5 -C - -o $part "$BaseUrl/$($f.Name)"
    if ($LASTEXITCODE -ne 0) { throw "curl failed for $($f.Name) (exit $LASTEXITCODE); rerun to resume" }
    try {
        Test-Gguf $part $f.Size $f.Sha256
    } catch {
        # Do not leave a corrupt file behind: a rerun would resume from it and fail again.
        Remove-Item -Force $part
        throw "$($_.Exception.Message); deleted $part so the next run downloads it again"
    }
    Move-Item $part $final
    Write-Host "OK (verified, sha256 $($f.Sha256)): $($f.Name)"
}
Write-Host "all models present and verified"
