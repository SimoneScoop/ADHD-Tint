# 一键打包 ADHD-Tint Windows 独立免安装可执行文件（ADHD-Tint.exe）
$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path -Parent $PSScriptRoot
$BuildTmp = Join-Path $ProjectDir "build_tmp"
$DistDir = Join-Path $ProjectDir "dist"
$IconPath = Join-Path $BuildTmp "AppIcon.ico"

Write-Host "==> 清理旧构建..."
if (Test-Path $BuildTmp) { Remove-Item -Recurse -Force $BuildTmp }
if (Test-Path $DistDir) { Remove-Item -Recurse -Force $DistDir }
New-Item -ItemType Directory -Force -Path $BuildTmp | Out-Null

Write-Host "==> 生成多分辨率 Windows AppIcon.ico..."
python (Join-Path $PSScriptRoot "make_ico.py") $IconPath

Write-Host "==> 使用 PyInstaller 打包独立免安装 ADHD-Tint.exe..."
pyinstaller `
  --noconfirm `
  --clean `
  --onefile `
  --windowed `
  --name "ADHD-Tint" `
  --icon $IconPath `
  --paths (Join-Path $ProjectDir "src") `
  --distpath $DistDir `
  --workpath (Join-Path $BuildTmp "work") `
  --specpath $BuildTmp `
  (Join-Path $ProjectDir "src\app.py")

Remove-Item -Recurse -Force $BuildTmp
Write-Host "✅ 打包完成: $(Join-Path $DistDir 'ADHD-Tint.exe')"
