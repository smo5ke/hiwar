# Run locally in PowerShell. Keep the output private; never commit or post it.
$ErrorActionPreference = 'Stop'
$bytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$sha = [System.Security.Cryptography.SHA256]::Create()
try {
    $rng.GetBytes($bytes)
    $code = -join ($bytes | ForEach-Object { $_.ToString('x2') })
    $digest = -join ($sha.ComputeHash([System.Text.Encoding]::ASCII.GetBytes($code)) | ForEach-Object { $_.ToString('x2') })
    Write-Host 'Enter this invitation on both phones (do not share publicly):'
    Write-Host $code
    Write-Host 'Set this value as HIWAR_PILOT_KEY_SHA256 in Northflank runtime secrets:'
    Write-Host $digest
} finally {
    $rng.Dispose(); $sha.Dispose(); [Array]::Clear($bytes,0,$bytes.Length)
}
