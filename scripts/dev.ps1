# 开发模式启动脚本：后端热重载(8000) + 前端 Vite dev(5173)
# 用法：pwsh -File scripts/dev.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Write-Host "==> 启动后端 (uvicorn --reload, http://localhost:8000)" -ForegroundColor Cyan
Start-Process -WorkingDirectory (Join-Path $root "server") -FilePath "python" -ArgumentList "run.py"

Write-Host "==> 启动前端 (vite dev, http://localhost:5173)" -ForegroundColor Cyan
Push-Location (Join-Path $root "web")
try {
  if (-not (Test-Path "node_modules")) { npm install }
  npm run dev
} finally {
  Pop-Location
}
