<#
.SYNOPSIS
    Sao lưu cơ sở dữ liệu MySQL 8.0 cho HTTT24 (Docker Compose hoặc máy chủ trực tiếp) và dọn bản cũ.
.EXAMPLE
    .\scripts\backup_mysql.ps1
    .\scripts\backup_mysql.ps1 -Mode direct -DbHost 127.0.0.1 -RetentionDays 30
.NOTES
    Khôi phục từ file .zip (Docker):
      Expand-Archive .\backups\httt24_YYYYMMDD_HHMMSS.sql.zip -DestinationPath .\backups\_restore
      Get-Content .\backups\_restore\*.sql -Raw | docker compose exec -T db mysql -u root -p httt24
#>
[CmdletBinding()]
param(
    [ValidateSet("docker", "direct")]
    [string]$Mode = "docker",
    [string]$ServiceName = "db",
    [string]$DbHost = "127.0.0.1",
    [int]$DbPort = 3306,
    [string]$DbName = $(if ($env:MYSQL_DATABASE) { $env:MYSQL_DATABASE } else { "httt24" }),
    [string]$DbUser = $(if ($env:MYSQL_USER) { $env:MYSQL_USER } else { "httt24_app" }),
    [string]$DbPassword = $(if ($env:MYSQL_PASSWORD) { $env:MYSQL_PASSWORD } else { $env:MYSQL_ROOT_PASSWORD }),
    [string]$BackupDir = $(Join-Path (Split-Path -Parent $PSScriptRoot) "backups"),
    [int]$RetentionDays = 14
)

$ErrorActionPreference = "Stop"

if (-not $DbPassword) {
    throw "Thiếu mật khẩu MySQL. Đặt biến môi trường MYSQL_PASSWORD (hoặc truyền -DbPassword)."
}

New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$sqlFile = Join-Path $BackupDir "${DbName}_${timestamp}.sql"
$zipFile = "${sqlFile}.zip"

Write-Host "Bắt đầu backup '$DbName' (mode=$Mode) -> $zipFile"

$dumpArgs = @(
    "--single-transaction",
    "--routines",
    "--triggers",
    "--quick",
    "--hex-blob",
    "--default-character-set=utf8mb4",
    "-u$DbUser",
    $DbName
)

try {
    if ($Mode -eq "docker") {
        $cmdArgs = @("compose", "exec", "-T", "-e", "MYSQL_PWD=$DbPassword", $ServiceName, "mysqldump") + $dumpArgs
        & docker @cmdArgs | Out-File -FilePath $sqlFile -Encoding utf8
    } else {
        $prevPwd = $env:MYSQL_PWD
        $env:MYSQL_PWD = $DbPassword
        try {
            $directArgs = @("-h", $DbHost, "-P", $DbPort) + $dumpArgs
            & mysqldump @directArgs | Out-File -FilePath $sqlFile -Encoding utf8
        } finally {
            $env:MYSQL_PWD = $prevPwd
        }
    }

    if ($LASTEXITCODE -ne 0) {
        throw "mysqldump thoát với mã lỗi $LASTEXITCODE"
    }

    $info = Get-Item $sqlFile
    if ($info.Length -lt 100) {
        throw "File dump quá nhỏ ($($info.Length) bytes), nghi ngờ lỗi kết nối hoặc rỗng."
    }

    Compress-Archive -Path $sqlFile -DestinationPath $zipFile -Force
    Remove-Item -Force $sqlFile

    $zipInfo = Get-Item $zipFile
    Write-Host ("Backup thành công: {0} ({1:N1} KB)" -f $zipInfo.FullName, ($zipInfo.Length / 1KB))

    if ($RetentionDays -gt 0) {
        $cutoff = (Get-Date).AddDays(-$RetentionDays)
        $expired = Get-ChildItem -Path $BackupDir -Filter "${DbName}_*.sql.zip" | Where-Object { $_.LastWriteTime -lt $cutoff }
        foreach ($old in $expired) {
            Remove-Item -Force $old.FullName
            Write-Host "Đã xóa bản backup cũ: $($old.Name)"
        }
    }
} catch {
    if (Test-Path $sqlFile) { Remove-Item -Force -ErrorAction SilentlyContinue $sqlFile }
    throw
}
