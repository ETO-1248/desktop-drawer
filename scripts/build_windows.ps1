<#
.SYNOPSIS
    DeskDrawer Windows onedir 打包脚本（基于 PyInstaller）。
.DESCRIPTION
    默认使用仓库父目录下的 ..\.venv\Scripts\python.exe，并将打包产物与中间目录输出到仓库外部
    （默认 ..\dist\DeskDrawer 与 ..\build\DeskDrawer），避免污染 Git 工作区，也不会覆盖手工测试目录。
    复制 data/ 时会自动排除 data/plugins/ 与 data/modules/launcher/shortcuts/ 等用户运行数据。
.EXAMPLE
    .\scripts\build_windows.ps1
.EXAMPLE
    .\scripts\build_windows.ps1 -PythonExe "..\.venv\Scripts\python.exe" -OutputDir "..\dist"
#>

[CmdletBinding()]
param(
    [string]$PythonExe = "",
    [string]$OutputDir = "",
    [string]$WorkDir = "",
    [switch]$InstallPyInstaller,
    [switch]$SmokeTest
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ParentDir = Split-Path -Parent $RepoRoot

if ([string]::IsNullOrWhiteSpace($PythonExe)) {
    $DefaultVenvPython = Join-Path $ParentDir ".venv\Scripts\python.exe"
    if (Test-Path $DefaultVenvPython) {
        $PythonExe = $DefaultVenvPython
    } else {
        $PythonExe = "python"
    }
}

if ([string]::IsNullOrWhiteSpace($OutputDir)) {
    $OutputDir = Join-Path $ParentDir "dist"
}
if ([string]::IsNullOrWhiteSpace($WorkDir)) {
    $WorkDir = Join-Path $ParentDir "build\DeskDrawer"
}

$AppDistDir = Join-Path $OutputDir "DeskDrawer"
$EntryScript = Join-Path $RepoRoot "src\desktop_drawer\__main__.py"
$IconPath = Join-Path $RepoRoot "src\desktop_drawer\assets\icons\dr_icon.ico"
$SrcDir = Join-Path $RepoRoot "src"
$PkgDataDir = Join-Path $RepoRoot "src\desktop_drawer"

Write-Host "[DeskDrawer] RepoRoot : $RepoRoot"
Write-Host "[DeskDrawer] Python   : $PythonExe"
Write-Host "[DeskDrawer] Output   : $AppDistDir"
Write-Host "[DeskDrawer] WorkDir  : $WorkDir"

# 检查 PyInstaller 是否可用
& $PythonExe -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) {
    if ($InstallPyInstaller) {
        Write-Host "[DeskDrawer] Installing PyInstaller..."
        & $PythonExe -m pip install pyinstaller
        if ($LASTEXITCODE -ne 0) { throw "PyInstaller 安装失败" }
    } else {
        throw "当前 Python 环境未安装 PyInstaller。请先运行：`"$PythonExe`" -m pip install pyinstaller（或追加 -InstallPyInstaller）"
    }
}

New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null

$PyInstallerArgs = @(
    "-m", "PyInstaller",
    "--onedir",
    "--windowed",
    "--noconfirm",
    "--clean",
    "--name", "DeskDrawer",
    "--icon", $IconPath,
    "--paths", $SrcDir,
    "--collect-all", "RinUI",
    "--collect-submodules", "desktop_drawer",
    "--hidden-import", "win32timezone",
    "--add-data", "$PkgDataDir;desktop_drawer",
    "--distpath", $OutputDir,
    "--workpath", $WorkDir,
    "--specpath", $WorkDir,
    $EntryScript
)

Write-Host "[DeskDrawer] Running PyInstaller..."
$env:PYTHONDONTWRITEBYTECODE = "1"
& $PythonExe @PyInstallerArgs
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller 构建失败（退出码 $LASTEXITCODE）"
}

# 复制 data/ 配置（排除用户私有快捷方式与第三方运行数据、备份文件）
$SrcData = Join-Path $RepoRoot "data"
$DstData = Join-Path $AppDistDir "data"
if (Test-Path $DstData) {
    Remove-Item -Recurse -Force $DstData
}
New-Item -ItemType Directory -Force -Path $DstData | Out-Null

Get-ChildItem -Path $SrcData -Recurse | ForEach-Object {
    $rel = $_.FullName.Substring($SrcData.Length).TrimStart('\', '/')
    $norm = $rel.Replace('\', '/')
    if ($norm -like "plugins/*" -or $norm -eq "plugins") { return }
    if ($norm -like "modules/launcher/shortcuts/*" -or $norm -eq "modules/launcher/shortcuts") { return }
    if ($_.Name -like "*.bak*" -or $_.Name -like "*.tmp") { return }

    $target = Join-Path $DstData $rel
    if ($_.PSIsContainer) {
        New-Item -ItemType Directory -Force -Path $target | Out-Null
    } else {
        $parent = Split-Path -Parent $target
        New-Item -ItemType Directory -Force -Path $parent | Out-Null
        Copy-Item -Force $_.FullName $target
    }
}

# 复制许可证声明并准备默认 Plugin/ 目录
Copy-Item -Force (Join-Path $RepoRoot "LICENSE") (Join-Path $AppDistDir "LICENSE")
Copy-Item -Force (Join-Path $RepoRoot "THIRD_PARTY_NOTICES.md") (Join-Path $AppDistDir "THIRD_PARTY_NOTICES.md")

$DstPlugin = Join-Path $AppDistDir "Plugin"
New-Item -ItemType Directory -Force -Path $DstPlugin | Out-Null
$PluginReadme = Join-Path $RepoRoot "Plugin\README.md"
if (Test-Path $PluginReadme) {
    Copy-Item -Force $PluginReadme (Join-Path $DstPlugin "README.md")
}

# 产物完整性校验
$RequiredPaths = @(
    (Join-Path $AppDistDir "DeskDrawer.exe"),
    (Join-Path $AppDistDir "_internal\desktop_drawer\modules"),
    (Join-Path $AppDistDir "_internal\desktop_drawer\window\qml"),
    (Join-Path $AppDistDir "_internal\desktop_drawer\assets"),
    (Join-Path $AppDistDir "data\layout.json"),
    (Join-Path $AppDistDir "data\settings.json"),
    (Join-Path $AppDistDir "Plugin")
)

foreach ($req in $RequiredPaths) {
    if (-not (Test-Path $req)) {
        throw "构建校验失败，缺少必要产物: $req"
    }
}

Write-Host "[DeskDrawer] Build verified: $AppDistDir"

# 可选短暂启动冒烟（验证不闪退并清理运行时缓存/日志）
if ($SmokeTest) {
    Write-Host "[DeskDrawer] Running offscreen smoke test..."
    $ExePath = Join-Path $AppDistDir "DeskDrawer.exe"
    $prevQpa = $env:QT_QPA_PLATFORM
    $env:QT_QPA_PLATFORM = "offscreen"
    try {
        $proc = Start-Process -FilePath $ExePath -WorkingDirectory $AppDistDir -PassThru
        Start-Sleep -Seconds 3
        if ($proc.HasExited) {
            throw "DeskDrawer.exe 在冒烟启动期间提前退出（退出码 $($proc.ExitCode)）"
        }
        Stop-Process -Id $proc.Id -Force
        Write-Host "[DeskDrawer] Smoke test passed."
    } finally {
        $env:QT_QPA_PLATFORM = $prevQpa
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue (Join-Path $AppDistDir ".cache")
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue (Join-Path $AppDistDir "logs")
    }
}
