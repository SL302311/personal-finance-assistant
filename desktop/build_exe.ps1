# 五期一键打包脚本：前端构建 + PyInstaller 打包为 Windows 桌面应用
# 用法（在 personal-finance 目录下）：
#   powershell -ExecutionPolicy Bypass -File desktop\build_exe.ps1
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Definition
$root = Resolve-Path (Join-Path $root "..")
Push-Location $root
Write-Host "[1/3] 前端生产构建（npm run build）..." -ForegroundColor Cyan
Push-Location frontend
npm run build
if ($LASTEXITCODE -ne 0) { throw "前端构建失败" }
Pop-Location

Write-Host "[2/3] PyInstaller 打包为 EXE..." -ForegroundColor Cyan
python -m PyInstaller personal-finance.spec --noconfirm --clean
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 打包失败" }

Write-Host "[3/3] 完成。产物位于 release/personal-finance/" -ForegroundColor Green
# 将 PyInstaller 输出目录重命名为 release 便于交付
if (Test-Path "dist\personal-finance") {
    if (Test-Path "release\personal-finance") { Remove-Item -Recurse -Force "release\personal-finance" }
    Move-Item "dist\personal-finance" "release\personal-finance"
}
Pop-Location
Write-Host "打包完成 ✅" -ForegroundColor Green
