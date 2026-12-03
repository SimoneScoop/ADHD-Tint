# 一键打包 ADHD-Tint Windows 绿色免安装目录版（--onedir，启动更快且大幅降低杀毒误报）
$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path -Parent $PSScriptRoot
$BuildTmp = Join-Path $ProjectDir "build_tmp"
$DistDir = Join-Path $ProjectDir "dist"
$IconPath = Join-Path $BuildTmp "AppIcon.ico"
$VersionInfoPath = Join-Path $PSScriptRoot "version_info.txt"

Write-Host "==> 清理旧构建..."
if (Test-Path $BuildTmp) { Remove-Item -Recurse -Force $BuildTmp }
if (Test-Path $DistDir) { Remove-Item -Recurse -Force $DistDir }
New-Item -ItemType Directory -Force -Path $BuildTmp | Out-Null

Write-Host "==> 生成多分辨率 Windows AppIcon.ico..."
python (Join-Path $PSScriptRoot "make_ico.py") $IconPath

Write-Host "==> 使用 PyInstaller (--onedir + 版本元数据) 打包绿色免安装版 ADHD-Tint..."
pyinstaller `
  --noconfirm `
  --clean `
  --onedir `
  --windowed `
  --name "ADHD-Tint" `
  --icon $IconPath `
  --add-data "$IconPath;." `
  --version-file $VersionInfoPath `
  --paths (Join-Path $ProjectDir "src") `
  --distpath $DistDir `
  --workpath (Join-Path $BuildTmp "work") `
  --specpath $BuildTmp `
  (Join-Path $ProjectDir "src\app.py")

Remove-Item -Recurse -Force $BuildTmp
Write-Host "✅ 打包完成: $(Join-Path $DistDir 'ADHD-Tint\ADHD-Tint.exe')"
