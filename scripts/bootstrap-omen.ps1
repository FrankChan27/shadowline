# Shadowline · 暗影精灵引导
# 只检查环境和目录，不下载十几 GB 的权重。
# 用法：powershell -ExecutionPolicy Bypass -File .\scripts\bootstrap-omen.ps1

$ErrorActionPreference = "Stop"
$Root = Join-Path $env:USERPROFILE "Shadowline"
$Dirs = @("projects", "shots", "output", "models", "comfy")

Write-Host "Shadowline 目录：$Root"
New-Item -ItemType Directory -Force -Path $Root | Out-Null
foreach ($name in $Dirs) {
  New-Item -ItemType Directory -Force -Path (Join-Path $Root $name) | Out-Null
}

$smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if (-not $smi) {
  Write-Warning "没有 nvidia-smi。先装带 Blackwell 支持的 Game Ready 驱动，再跑 doctor。"
  exit 1
}

$line = & nvidia-smi --query-gpu=name,memory.total --format=csv,noheader | Select-Object -First 1
Write-Host "显卡：$line"
if ($line -notmatch "5070\s*Ti") {
  Write-Warning "这不是 5070 Ti。catalog 里的时间是按这张卡估的，别的卡请改 hardware。"
}
if ($line -match "(\d+)\s*MiB" -and [int]$Matches[1] -le 14000) {
  Write-Host "判定：笔记本 12GB。默认档位用 draft（Wan 2.2 TI2V-5B，832x480）。"
  Write-Host "不要把 MiniMax H3、LTX-2.3、HunyuanVideo 1.5 当默认，它们要更接近 16GB。"
} elseif ($line -match "(\d+)\s*MiB" -and [int]$Matches[1] -ge 15000) {
  Write-Host "判定：桌面 16GB。可以改用 balance。"
}

$python = Get-Command py -ErrorAction SilentlyContinue
if (-not $python) { $python = Get-Command python -ErrorAction SilentlyContinue }
if (-not $python) {
  Write-Warning "没有 Python。安装 3.10 或 3.12 后再执行：py -3 -m shadowline smoke"
  exit 1
}

Write-Host ""
Write-Host "下一步（在本仓库根目录）："
Write-Host "  py -3 -m shadowline smoke"
Write-Host "  py -3 -m shadowline doctor"
Write-Host "  py -3 -m shadowline plan --brief `"你的一句话`" --out project.json"
Write-Host ""
Write-Host "ComfyUI 与权重请按 README 手动核对文件名后再下。这个脚本故意不自动拉取模型。"
