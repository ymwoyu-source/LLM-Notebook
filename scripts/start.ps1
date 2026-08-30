# 生产模式启动脚本：构建前端 → 单端口(8000)托管前后端
# 用法：pwsh -File scripts/start.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Write-Host "==> 构建前端" -ForegroundColor Cyan
Push-Location (Join-Path $root "web")
try {
  if (-not (Test-Path "node_modules")) { npm install }
  npm run build
} finally { Pop-Location }

Write-Host "==> 启动服务 (http://localhost:8000)" -ForegroundColor Cyan
Push-Location (Join-Path $root "server")
try {
  $env:APP_ENV = "prod"
  python run.py
} finally { Pop-Location }
