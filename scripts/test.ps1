# 测试脚本：后端 pytest + 进程内 HTTP 冒烟测试
# 用法：pwsh -File scripts/test.ps1   （加 -SkipSlow 跳过真实内核慢测试）
param([switch]$SkipSlow)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Push-Location (Join-Path $root "server")
try {
  if ($SkipSlow) {
    Write-Host "==> pytest (not slow)" -ForegroundColor Cyan
    python -m pytest -q -m "not slow"
  } else {
    Write-Host "==> pytest (all)" -ForegroundColor Cyan
    python -m pytest -q
  }
  Write-Host "==> HTTP 冒烟测试" -ForegroundColor Cyan
  python (Join-Path $PSScriptRoot "smoke_test.py")
} finally { Pop-Location }
