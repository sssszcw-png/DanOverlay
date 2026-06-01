# build.ps1 — DanOverlay 打包脚本
# 用法: .\build.ps1

$ErrorActionPreference = "Stop"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  DanOverlay — PyInstaller 打包" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# 使用指定的 Python 环境 (确保依赖完整)
$PythonExe = "D:\Python\Python\python.exe"
$PyInstaller = "D:\Python\Python\Scripts\pyinstaller.exe"

if (-not (Test-Path $PythonExe)) {
    Write-Host "[错误] 未找到 Python: $PythonExe" -ForegroundColor Red
    exit 1
}

# 检查 PyInstaller 是否安装
if (-not (Test-Path $PyInstaller)) {
    Write-Host "[安装] 正在安装 PyInstaller..." -ForegroundColor Yellow
    & $PythonExe -m pip install pyinstaller
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[错误] PyInstaller 安装失败" -ForegroundColor Red
        exit 1
    }
}

# 检查依赖是否安装
Write-Host "[检查] 验证依赖..." -ForegroundColor Yellow
& $PythonExe -c "import PySide6, websockets, httpx, brotli" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "[安装] 正在安装项目依赖..." -ForegroundColor Yellow
    & $PythonExe -m pip install -r requirements.txt
    & $PythonExe -m pip install brotli
}

# 清理旧的构建产物
Write-Host "[清理] 删除旧构建文件..." -ForegroundColor Yellow
if (Test-Path "build") { Remove-Item -Recurse -Force "build" }
if (Test-Path "dist") { Remove-Item -Recurse -Force "dist" }

# 执行打包
Write-Host "[打包] 开始 PyInstaller 构建..." -ForegroundColor Green
& $PyInstaller danmaku-overlay.spec --noconfirm

if ($LASTEXITCODE -ne 0) {
    Write-Host "[错误] 打包失败" -ForegroundColor Red
    exit 1
}

# 检查输出
$outputDir = Join-Path $PSScriptRoot "dist"
$exePath = Join-Path $outputDir "DanOverlay"
if (Test-Path $exePath) {
    $size = (Get-ChildItem $exePath -Recurse | Measure-Object -Property Length -Sum).Sum / 1MB
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Green
    Write-Host "  打包成功!" -ForegroundColor Green
    Write-Host "  输出目录: dist" -ForegroundColor Green
    Write-Host "  总大小: $([math]::Round($size, 1)) MB" -ForegroundColor Green
    Write-Host "========================================" -ForegroundColor Green
    Write-Host ""
    Write-Host "提示: 运行 dist\DanOverlay.exe 即可启动程序" -ForegroundColor Cyan
} else {
    Write-Host "[错误] 输出目录不存在" -ForegroundColor Red
    exit 1
}
