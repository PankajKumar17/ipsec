$ServerURL = "http://localhost:8443/api/v1/devices"
$DeviceID = "0af025ee-26ff-4c1b-ac5c-0aa8ae3fbc0a"  # Use actual device ID from database

Write-Host "[START] Starting Windows Agent Daemon for device $DeviceID" -ForegroundColor Cyan

while ($true) {
    try {
        $Url = "$ServerURL/$DeviceID/config"
        $Response = Invoke-RestMethod -Uri $Url -Method Get -ErrorAction Stop
        
        if ($Response.config_text) {
            $CurrentHash = ""
            $ConfigPath = "$PSScriptRoot\last_config_hash.txt"
            if (Test-Path $ConfigPath) {
                $CurrentHash = Get-Content $ConfigPath
            }
            
            # Simple change detection using hash of content
            $NewHash = Get-FileHash -InputStream ([System.IO.MemoryStream]::new([System.Text.Encoding]::UTF8.GetBytes($Response.config_text))) -Algorithm MD5
            $NewHashString = $NewHash.Hash
            
            if ($NewHashString -ne $CurrentHash) {
                Write-Host "[CONFIG] New configuration detected. Executing..." -ForegroundColor Yellow
                
                # Execute the received configuration script
                # WARNING: In production, validate this input strictly!
                Invoke-Expression $Response.config_text
                
                # Save hash
                $NewHashString | Out-File $ConfigPath
                
                Write-Host "[OK] Configuration applied." -ForegroundColor Green
            }
        }
        
        # Report Status
        $Conn = Get-VpnConnection -Name "Linux-IPsec" -ErrorAction SilentlyContinue
        $Status = "DISCONNECTED"
        if ($Conn -and $Conn.ConnectionStatus -eq "Connected") { 
            $Status = "CONNECTED" 
        }
        
        $StatusUrl = "$ServerURL/status"
        $Body = @{
            id = $DeviceID
            status = $Status
        } | ConvertTo-Json
        
        Invoke-RestMethod -Uri $StatusUrl -Method Post -Body $Body -ContentType "application/json" -ErrorAction SilentlyContinue
        # Write-Host "[STATUS] Reported: $Status" -ForegroundColor DarkGray
        
    } catch {
        Write-Host "[WARN] Waiting for server or error: $_" -ForegroundColor DarkGray
    }
    Start-Sleep -Seconds 10
}
