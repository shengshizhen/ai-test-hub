<#
.SYNOPSIS
    清除 ai-test-hub 仓库中 CodexSandboxOffline 遗留的 .pytest* / .tmp* 临时目录。

.DESCRIPTION
    目标目录的属主是 BJSK-A03248\CodexSandboxOffline，当前账户无 ACL 权限，
    普通删除会被拒绝，必须先 takeown 取得所有权再删除。

    覆盖范围：
      - 仓库根目录所有 .pytest* 目录（含 .pytest_cache）
      - backend 下所有 .pytest* 目录
      - 仓库根目录 .tmp* 目录（.tmp 本身显式保留）

    内容经核验为 .pyc 字节码缓存、空目录，以及一个 0 行的 schema.db，无业务数据。
    全部目标均未被 git 跟踪，删除不影响版本历史。

    脚本流程：Admin 检查 -> 收集目标 -> 覆盖度核对 -> 安全闸门 -> 删除 -> 复核。

.NOTES
    必须以管理员身份运行。
    删除不可逆，建议先用 -DryRun 复核清单。
#>

[CmdletBinding()]
param(
    # 只报告会删除什么，不做任何修改
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'

# ---- 定位仓库根目录 -----------------------------------------------------
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot
Write-Host "仓库根目录: $repoRoot`n" -ForegroundColor Cyan

# ---- Admin 检查（放在最前，避免做了一半才发现没权限） --------------------
$isAdmin = ([Security.Principal.WindowsPrincipal] `
    [Security.Principal.WindowsIdentity]::GetCurrent()
).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Host "错误：必须以管理员身份运行。" -ForegroundColor Red
    Write-Host "请右键 PowerShell -> 以管理员身份运行，然后重新执行：" -ForegroundColor Yellow
    Write-Host "  powershell -ExecutionPolicy Bypass -File `"$PSCommandPath`"" -ForegroundColor Yellow
    exit 1
}
Write-Host "Admin 检查通过。`n" -ForegroundColor Green

# ---- 收集目标 -----------------------------------------------------------
# .pytest* 同时覆盖 .pytest-xxx 与 .pytest_cache，不遗漏无分隔符的变体。
# 显式排除 .tmp 本身（用户要求保留）。
$targets = @()
$targets += Get-ChildItem -Force -Directory -Path $repoRoot -Filter '.pytest*' -ErrorAction SilentlyContinue
$targets += Get-ChildItem -Force -Directory -Path $repoRoot -Filter '.tmp*' -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -ne '.tmp' }
$targets += Get-ChildItem -Force -Directory -Path (Join-Path $repoRoot 'backend') -Filter '.pytest*' -ErrorAction SilentlyContinue

$targets = @($targets | Sort-Object FullName -Unique)

if ($targets.Count -eq 0) {
    Write-Host "没有找到 .pytest* / .tmp* 目录，无需处理。" -ForegroundColor Green
    exit 0
}

# ---- 安全闸门 1：拒绝任何被 git 跟踪的路径 ------------------------------
# 注意：git 对未跟踪路径会写 stderr，PowerShell 会将其判为 NativeCommandError。
# 在 $ErrorActionPreference = 'Stop' 下这会终止脚本，故此处临时切回 Continue。
$tracked = @()
$prevEAP = $ErrorActionPreference
$ErrorActionPreference = 'Continue'

foreach ($t in $targets) {
    $rel = $t.FullName.Substring($repoRoot.Length + 1) -replace '\\', '/'

    # 目标目录自身被跟踪？
    git ls-files --error-unmatch -- "$rel" > $null 2>&1
    if ($LASTEXITCODE -eq 0) { $tracked += $rel; continue }

    # 目标目录内是否含被跟踪文件？
    $inner = @(git ls-files -- "$rel/")
    if ($inner.Count -gt 0) { $tracked += "$rel/（内含 $($inner.Count) 个跟踪文件）" }
}

$ErrorActionPreference = $prevEAP

if ($tracked.Count -gt 0) {
    Write-Host "中止：以下目标被 git 跟踪，删除会丢失版本内容：" -ForegroundColor Red
    $tracked | ForEach-Object { Write-Host "  $_" }
    exit 1
}
Write-Host "安全闸门 1 通过：$($targets.Count) 个目标均未被 git 跟踪。`n" -ForegroundColor Green

# ---- 安全闸门 2：盘点内容，非缓存类文件会显式暴露 ------------------------
Write-Host "删除前内容盘点：" -ForegroundColor Cyan
$totalFiles = 0
$totalBytes = 0
$unreadable = @()
$allFiles = @()

foreach ($t in $targets) {
    # 区分「目录为空」与「目录读不到」：先试枚举自身。
    # 读不到时不静默跳过，而是记下来并在下面显式报告。
    $canRead = $true
    try {
        $null = Get-ChildItem -LiteralPath $t.FullName -Force -ErrorAction Stop
    } catch {
        $canRead = $false
        $unreadable += $t.Name
    }

    $files = @(Get-ChildItem -LiteralPath $t.FullName -Recurse -File -Force -ErrorAction SilentlyContinue |
        Where-Object { $_ -ne $null })
    $allFiles += $files
    $totalFiles += $files.Count
    $totalBytes += ($files | Measure-Object -Property Length -Sum).Sum

    if ($files.Count -gt 0) {
        Write-Host ("  {0,-44} {1} 个文件" -f $t.Name, $files.Count) -ForegroundColor Yellow
        $files | Select-Object -First 5 | ForEach-Object {
            Write-Host "      $($_.FullName.Substring($repoRoot.Length + 1))"
        }
    }
}

$mb = [math]::Round($totalBytes / 1MB, 1)
Write-Host "`n共 $($targets.Count) 个目录，$totalFiles 个文件，约 $mb MB。" -ForegroundColor Cyan

if ($unreadable.Count -gt 0) {
    Write-Host "`n以下 $($unreadable.Count) 个目录当前无法读取，其内容未计入上面的统计：" -ForegroundColor Yellow
    $unreadable | ForEach-Object { Write-Host "  $_" }
    Write-Host "（取得所有权后才能看清内容；这不代表其中存在异常文件。）" -ForegroundColor Yellow
}

# 文件类型分布：仅对确实枚举到的文件统计，读不到的内容不会流入这里。
$exts = $allFiles | ForEach-Object {
    if ([string]::IsNullOrEmpty($_.Extension)) { '(无扩展名)' } else { $_.Extension.ToLower() }
} | Group-Object | Sort-Object Count -Descending

if ($exts) {
    Write-Host "`n已枚举到的文件类型分布：" -ForegroundColor Cyan
    $exts | ForEach-Object { Write-Host ("  {0,-14} {1}" -f $_.Name, $_.Count) }

    $unexpected = @($exts | Where-Object { $_.Name -notin @('.pyc', '.db', '.txt', '.json') })
    if ($unexpected.Count -gt 0) {
        Write-Host "`n注意：存在非缓存类文件，请确认后再继续。" -ForegroundColor Red
    }
} else {
    Write-Host "`n未枚举到任何文件（目录均为空，或全部因权限无法读取）。" -ForegroundColor Cyan
}

if ($DryRun) {
    Write-Host "`n[DryRun] 未做任何修改。去掉 -DryRun 以实际执行。" -ForegroundColor Cyan
    exit 0
}

# ---- 确认 ---------------------------------------------------------------
Write-Host "`n即将永久删除以上目录。" -ForegroundColor Red
$answer = Read-Host "确认删除？输入 yes 继续"
if ($answer -ne 'yes') {
    Write-Host "已取消。" -ForegroundColor Yellow
    exit 0
}

# ---- 执行：取得所有权 -> 授权 -> 删除 ------------------------------------
$owner = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$deleted = 0
$failed = @()

foreach ($t in $targets) {
    Write-Host "处理 $($t.Name) ..." -NoNewline

    # 1) 递归取得所有权（消除 CodexSandboxOffline 属主）
    $null = takeown /f "$($t.FullName)" /r /d Y 2>&1

    # 2) 递归授予当前用户完全控制
    $null = icacls "$($t.FullName)" /grant "${owner}:(OI)(CI)F" /t /c 2>&1

    # 3) 删除
    try {
        Remove-Item -LiteralPath $t.FullName -Recurse -Force -ErrorAction Stop
        Write-Host " 已删除" -ForegroundColor Green
        $deleted++
    } catch {
        Write-Host " 失败: $($_.Exception.Message)" -ForegroundColor Red
        $failed += $t.FullName
    }
}

# ---- 复核 ---------------------------------------------------------------
$remaining = @()
$remaining += Get-ChildItem -Force -Directory -Path $repoRoot -Filter '.pytest*' -ErrorAction SilentlyContinue
$remaining += Get-ChildItem -Force -Directory -Path $repoRoot -Filter '.tmp*' -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -ne '.tmp' }
$remaining += Get-ChildItem -Force -Directory -Path (Join-Path $repoRoot 'backend') -Filter '.pytest*' -ErrorAction SilentlyContinue

Write-Host "`n===== 结果 =====" -ForegroundColor Cyan
Write-Host "成功删除 $deleted / $($targets.Count) 个。"

if ($remaining.Count -eq 0) {
    Write-Host "全部清除完成，无残留。" -ForegroundColor Green
} else {
    Write-Host "仍剩 $($remaining.Count) 个目录：" -ForegroundColor Yellow
    $remaining | ForEach-Object { Write-Host "  $($_.FullName)" }
    exit 2
}
