# 构建前端并输出到 server/static（供后端单端口托管）
# 用法：pwsh -File scripts/build.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Push-Location (Join-Path $root "web")
try {
  if (-not (Test-Path "node_modules")) { npm install }
  npm run build
} finally {
  Pop-Location
}
Write-Host "==> 前端已构建到 server/static" -ForegroundColor Green
