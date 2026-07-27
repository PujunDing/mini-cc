# Network connection status monitor
$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
$logFile = "D:\learning\mini-cc\workspace\network-status.log"

# Test internet connectivity
$pingResult = Test-Connection -ComputerName 8.8.8.8 -Count 1 -Quiet -ErrorAction SilentlyContinue
$internetStatus = if ($pingResult) { "[ONLINE]" } else { "[OFFLINE]" }

# Get active network adapters
try {
    $adapters = (Get-NetAdapter -Physical -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq 'Up' }).Name -join ', '
} catch {
    $adapters = "N/A"
}

# Build log entry
$logEntry = @"
========================================
Time: $timestamp
Internet: $internetStatus
Active NIC: $adapters
========================================
"@

# Write to log
Add-Content -Path $logFile -Value $logEntry
Write-Output $logEntry
