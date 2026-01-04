# Windows IPsec Agent UI
# Native Windows Forms GUI for local agent management

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

# Function to Get or Generate Persistent Device ID
function Get-DeviceID {
    $scriptPath = $PSScriptRoot
    if (-not $scriptPath) { $scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Definition }
    $idFile = Join-Path $scriptPath "device_id.txt"
    
    if (Test-Path $idFile) {
        try {
            $id = Get-Content $idFile -ErrorAction Stop
            if ($id -match "^[0-9a-fA-F-]{36}$") {
                return $id.Trim()
            }
        } catch {
            Write-Host "Error reading device ID file: $_"
        }
    }
    
    # Generate new ID
    $newId = [Guid]::NewGuid().ToString()
    try {
        $newId | Out-File -FilePath $idFile -Encoding ascii -Force
        Write-Host "Generated and saved new Device ID: $newId"
    } catch {
        Write-Host "Warning: Could not save device ID to file: $_"
    }
    
    return $newId
}

# Configuration
$Script:ServerURL = "http://localhost:8443/api/v1/devices"
$Script:DeviceID = Get-DeviceID
$Script:LogBuffer = New-Object System.Collections.ArrayList
$Script:StartTime = Get-Date
$Script:CustomTunnels = @{}  # Track custom Wintun tunnels
$Script:TunnelProcesses = @{}  # Track running tunnel processes

# Main Form
$form = New-Object System.Windows.Forms.Form
$form.Text = "IPsec Agent - Windows Client"
$form.Size = New-Object System.Drawing.Size(900, 700)
$form.StartPosition = "CenterScreen"
$form.BackColor = [System.Drawing.Color]::White

# Create Tab Control
$tabControl = New-Object System.Windows.Forms.TabControl
$tabControl.Location = New-Object System.Drawing.Point(10, 10)
$tabControl.Size = New-Object System.Drawing.Size(860, 640)
$form.Controls.Add($tabControl)

# ============== TAB 1: DASHBOARD ==============
$tabDashboard = New-Object System.Windows.Forms.TabPage
$tabDashboard.Text = "Dashboard"
$tabDashboard.BackColor = [System.Drawing.Color]::WhiteSmoke
$tabControl.Controls.Add($tabDashboard)

# Device Info Group
$groupDevice = New-Object System.Windows.Forms.GroupBox
$groupDevice.Location = New-Object System.Drawing.Point(10, 10)
$groupDevice.Size = New-Object System.Drawing.Size(400, 120)
$groupDevice.Text = "Device Information"
$tabDashboard.Controls.Add($groupDevice)

$lblDeviceID = New-Object System.Windows.Forms.Label
$lblDeviceID.Location = New-Object System.Drawing.Point(10, 25)
$lblDeviceID.Size = New-Object System.Drawing.Size(380, 20)
$lblDeviceID.Text = "Device ID: $Script:DeviceID"
$groupDevice.Controls.Add($lblDeviceID)

$lblHostname = New-Object System.Windows.Forms.Label
$lblHostname.Location = New-Object System.Drawing.Point(10, 50)
$lblHostname.Size = New-Object System.Drawing.Size(380, 20)
$lblHostname.Text = "Hostname: $env:COMPUTERNAME"
$groupDevice.Controls.Add($lblHostname)

$lblIPAddress = New-Object System.Windows.Forms.Label
$lblIPAddress.Location = New-Object System.Drawing.Point(10, 75)
$lblIPAddress.Size = New-Object System.Drawing.Size(380, 20)
$ip = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.InterfaceAlias -notlike "*Loopback*" -and $_.IPAddress -notlike "169.254.*"} | Select-Object -First 1).IPAddress
if (-not $ip) { $ip = "No IP found" }
$lblIPAddress.Text = "IP Address: $ip"
$groupDevice.Controls.Add($lblIPAddress)

# Agent Status Group
$groupAgent = New-Object System.Windows.Forms.GroupBox
$groupAgent.Location = New-Object System.Drawing.Point(420, 10)
$groupAgent.Size = New-Object System.Drawing.Size(420, 120)
$groupAgent.Text = "Agent Status"
$tabDashboard.Controls.Add($groupAgent)

$lblAgentStatus = New-Object System.Windows.Forms.Label
$lblAgentStatus.Location = New-Object System.Drawing.Point(10, 25)
$lblAgentStatus.Size = New-Object System.Drawing.Size(400, 20)
$lblAgentStatus.Text = "Status: Running"
$lblAgentStatus.ForeColor = [System.Drawing.Color]::Green
$groupAgent.Controls.Add($lblAgentStatus)

$lblLastSync = New-Object System.Windows.Forms.Label
$lblLastSync.Location = New-Object System.Drawing.Point(10, 50)
$lblLastSync.Size = New-Object System.Drawing.Size(400, 20)
$lblLastSync.Text = "Last Sync: Never"
$groupAgent.Controls.Add($lblLastSync)

$btnManualSync = New-Object System.Windows.Forms.Button
$btnManualSync.Location = New-Object System.Drawing.Point(10, 80)
$btnManualSync.Size = New-Object System.Drawing.Size(150, 30)
$btnManualSync.Text = "Sync Now"
$btnManualSync.BackColor = [System.Drawing.Color]::FromArgb(0, 120, 215)
$btnManualSync.ForeColor = [System.Drawing.Color]::White
$btnManualSync.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
$groupAgent.Controls.Add($btnManualSync)

# Tunnels List
$groupTunnels = New-Object System.Windows.Forms.GroupBox
$groupTunnels.Location = New-Object System.Drawing.Point(10, 140)
$groupTunnels.Size = New-Object System.Drawing.Size(830, 300)
$groupTunnels.Text = "VPN Tunnels"
$tabDashboard.Controls.Add($groupTunnels)

$listTunnels = New-Object System.Windows.Forms.ListView
$listTunnels.Location = New-Object System.Drawing.Point(10, 20)
$listTunnels.Size = New-Object System.Drawing.Size(810, 220)
$listTunnels.View = [System.Windows.Forms.View]::Details
$listTunnels.FullRowSelect = $true
$listTunnels.GridLines = $true
$listTunnels.Columns.Add("Name", 150) | Out-Null
$listTunnels.Columns.Add("Remote Gateway", 150) | Out-Null
$listTunnels.Columns.Add("Status", 120) | Out-Null
$listTunnels.Columns.Add("Bytes In", 100) | Out-Null
$listTunnels.Columns.Add("Bytes Out", 100) | Out-Null
$listTunnels.Columns.Add("Last Update", 190) | Out-Null
$groupTunnels.Controls.Add($listTunnels)

$btnConnect = New-Object System.Windows.Forms.Button
$btnConnect.Location = New-Object System.Drawing.Point(10, 250)
$btnConnect.Size = New-Object System.Drawing.Size(100, 35)
$btnConnect.Text = "Connect"
$btnConnect.BackColor = [System.Drawing.Color]::Green
$btnConnect.ForeColor = [System.Drawing.Color]::White
$btnConnect.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
$groupTunnels.Controls.Add($btnConnect)

$btnDisconnect = New-Object System.Windows.Forms.Button
$btnDisconnect.Location = New-Object System.Drawing.Point(120, 250)
$btnDisconnect.Size = New-Object System.Drawing.Size(100, 35)
$btnDisconnect.Text = "Disconnect"
$btnDisconnect.BackColor = [System.Drawing.Color]::Red
$btnDisconnect.ForeColor = [System.Drawing.Color]::White
$btnDisconnect.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
$groupTunnels.Controls.Add($btnDisconnect)

$btnRefresh = New-Object System.Windows.Forms.Button
$btnRefresh.Location = New-Object System.Drawing.Point(230, 250)
$btnRefresh.Size = New-Object System.Drawing.Size(100, 35)
$btnRefresh.Text = "Refresh"
$btnRefresh.BackColor = [System.Drawing.Color]::FromArgb(0, 120, 215)
$btnRefresh.ForeColor = [System.Drawing.Color]::White
$btnRefresh.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
$groupTunnels.Controls.Add($btnRefresh)

$btnCreateTunnel = New-Object System.Windows.Forms.Button
$btnCreateTunnel.Location = New-Object System.Drawing.Point(340, 250)
$btnCreateTunnel.Size = New-Object System.Drawing.Size(120, 35)
$btnCreateTunnel.Text = "New Tunnel"
$btnCreateTunnel.BackColor = [System.Drawing.Color]::Purple
$btnCreateTunnel.ForeColor = [System.Drawing.Color]::White
$btnCreateTunnel.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
$groupTunnels.Controls.Add($btnCreateTunnel)

# Quick Stats
$groupStats = New-Object System.Windows.Forms.GroupBox
$groupStats.Location = New-Object System.Drawing.Point(10, 450)
$groupStats.Size = New-Object System.Drawing.Size(830, 140)
$groupStats.Text = "System Statistics"
$tabDashboard.Controls.Add($groupStats)

$lblTotalTunnels = New-Object System.Windows.Forms.Label
$lblTotalTunnels.Location = New-Object System.Drawing.Point(20, 30)
$lblTotalTunnels.Size = New-Object System.Drawing.Size(200, 25)
$lblTotalTunnels.Font = New-Object System.Drawing.Font("Segoe UI", 12, [System.Drawing.FontStyle]::Bold)
$lblTotalTunnels.Text = "Total Tunnels: 0"
$groupStats.Controls.Add($lblTotalTunnels)

$lblConnected = New-Object System.Windows.Forms.Label
$lblConnected.Location = New-Object System.Drawing.Point(220, 30)
$lblConnected.Size = New-Object System.Drawing.Size(200, 25)
$lblConnected.Font = New-Object System.Drawing.Font("Segoe UI", 12, [System.Drawing.FontStyle]::Bold)
$lblConnected.ForeColor = [System.Drawing.Color]::Green
$lblConnected.Text = "Connected: 0"
$groupStats.Controls.Add($lblConnected)

$lblDisconnected = New-Object System.Windows.Forms.Label
$lblDisconnected.Location = New-Object System.Drawing.Point(420, 30)
$lblDisconnected.Size = New-Object System.Drawing.Size(200, 25)
$lblDisconnected.Font = New-Object System.Drawing.Font("Segoe UI", 12, [System.Drawing.FontStyle]::Bold)
$lblDisconnected.ForeColor = [System.Drawing.Color]::Red
$lblDisconnected.Text = "Disconnected: 0"
$groupStats.Controls.Add($lblDisconnected)

$lblTotalTraffic = New-Object System.Windows.Forms.Label
$lblTotalTraffic.Location = New-Object System.Drawing.Point(20, 70)
$lblTotalTraffic.Size = New-Object System.Drawing.Size(800, 20)
$lblTotalTraffic.Text = "Total Traffic: In: 0 MB | Out: 0 MB"
$groupStats.Controls.Add($lblTotalTraffic)

$lblUptime = New-Object System.Windows.Forms.Label
$lblUptime.Location = New-Object System.Drawing.Point(20, 100)
$lblUptime.Size = New-Object System.Drawing.Size(800, 20)
$lblUptime.Text = "Agent Uptime: 0 minutes"
$groupStats.Controls.Add($lblUptime)

# ============== TAB 2: LOGS ==============
$tabLogs = New-Object System.Windows.Forms.TabPage
$tabLogs.Text = "Logs"
$tabLogs.BackColor = [System.Drawing.Color]::White
$tabControl.Controls.Add($tabLogs)

$txtLogs = New-Object System.Windows.Forms.TextBox
$txtLogs.Location = New-Object System.Drawing.Point(10, 10)
$txtLogs.Size = New-Object System.Drawing.Size(830, 540)
$txtLogs.Multiline = $true
$txtLogs.ScrollBars = "Vertical"
$txtLogs.Font = New-Object System.Drawing.Font("Consolas", 9)
$txtLogs.BackColor = [System.Drawing.Color]::Black
$txtLogs.ForeColor = [System.Drawing.Color]::Lime
$txtLogs.ReadOnly = $true
$tabLogs.Controls.Add($txtLogs)

$btnClearLogs = New-Object System.Windows.Forms.Button
$btnClearLogs.Location = New-Object System.Drawing.Point(10, 560)
$btnClearLogs.Size = New-Object System.Drawing.Size(120, 35)
$btnClearLogs.Text = "Clear Logs"
$btnClearLogs.BackColor = [System.Drawing.Color]::Gray
$btnClearLogs.ForeColor = [System.Drawing.Color]::White
$btnClearLogs.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
$tabLogs.Controls.Add($btnClearLogs)

$btnExportLogs = New-Object System.Windows.Forms.Button
$btnExportLogs.Location = New-Object System.Drawing.Point(140, 560)
$btnExportLogs.Size = New-Object System.Drawing.Size(120, 35)
$btnExportLogs.Text = "Export Logs"
$btnExportLogs.BackColor = [System.Drawing.Color]::FromArgb(0, 120, 215)
$btnExportLogs.ForeColor = [System.Drawing.Color]::White
$btnExportLogs.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
$tabLogs.Controls.Add($btnExportLogs)

# ============== TAB 3: CONFIGURATION ==============
$tabConfig = New-Object System.Windows.Forms.TabPage
$tabConfig.Text = "Configuration"
$tabConfig.BackColor = [System.Drawing.Color]::WhiteSmoke
$tabControl.Controls.Add($tabConfig)

$lblServerURL = New-Object System.Windows.Forms.Label
$lblServerURL.Location = New-Object System.Drawing.Point(20, 20)
$lblServerURL.Size = New-Object System.Drawing.Size(150, 20)
$lblServerURL.Text = "Central Server URL:"
$tabConfig.Controls.Add($lblServerURL)

$txtServerURL = New-Object System.Windows.Forms.TextBox
$txtServerURL.Location = New-Object System.Drawing.Point(180, 18)
$txtServerURL.Size = New-Object System.Drawing.Size(400, 25)
$txtServerURL.Text = $Script:ServerURL
$tabConfig.Controls.Add($txtServerURL)

$lblDeviceIDConfig = New-Object System.Windows.Forms.Label
$lblDeviceIDConfig.Location = New-Object System.Drawing.Point(20, 60)
$lblDeviceIDConfig.Size = New-Object System.Drawing.Size(150, 20)
$lblDeviceIDConfig.Text = "Device ID:"
$tabConfig.Controls.Add($lblDeviceIDConfig)

$txtDeviceIDConfig = New-Object System.Windows.Forms.TextBox
$txtDeviceIDConfig.Location = New-Object System.Drawing.Point(180, 58)
$txtDeviceIDConfig.Size = New-Object System.Drawing.Size(400, 25)
$txtDeviceIDConfig.Text = $Script:DeviceID
$tabConfig.Controls.Add($txtDeviceIDConfig)

$lblPollInterval = New-Object System.Windows.Forms.Label
$lblPollInterval.Location = New-Object System.Drawing.Point(20, 100)
$lblPollInterval.Size = New-Object System.Drawing.Size(150, 20)
$lblPollInterval.Text = "Poll Interval (seconds):"
$tabConfig.Controls.Add($lblPollInterval)

$numPollInterval = New-Object System.Windows.Forms.NumericUpDown
$numPollInterval.Location = New-Object System.Drawing.Point(180, 98)
$numPollInterval.Size = New-Object System.Drawing.Size(100, 25)
$numPollInterval.Minimum = 5
$numPollInterval.Maximum = 300
$numPollInterval.Value = 10
$tabConfig.Controls.Add($numPollInterval)

$btnSaveConfig = New-Object System.Windows.Forms.Button
$btnSaveConfig.Location = New-Object System.Drawing.Point(180, 140)
$btnSaveConfig.Size = New-Object System.Drawing.Size(150, 35)
$btnSaveConfig.Text = "Save Configuration"
$btnSaveConfig.BackColor = [System.Drawing.Color]::Green
$btnSaveConfig.ForeColor = [System.Drawing.Color]::White
$btnSaveConfig.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
$tabConfig.Controls.Add($btnSaveConfig)

# Current Config Display
$groupCurrentConfig = New-Object System.Windows.Forms.GroupBox
$groupCurrentConfig.Location = New-Object System.Drawing.Point(20, 200)
$groupCurrentConfig.Size = New-Object System.Drawing.Size(800, 380)
$groupCurrentConfig.Text = "Current VPN Configuration"
$tabConfig.Controls.Add($groupCurrentConfig)

$txtCurrentConfig = New-Object System.Windows.Forms.TextBox
$txtCurrentConfig.Location = New-Object System.Drawing.Point(10, 25)
$txtCurrentConfig.Size = New-Object System.Drawing.Size(780, 345)
$txtCurrentConfig.Multiline = $true
$txtCurrentConfig.ScrollBars = "Vertical"
$txtCurrentConfig.Font = New-Object System.Drawing.Font("Consolas", 9)
$txtCurrentConfig.ReadOnly = $true
$groupCurrentConfig.Controls.Add($txtCurrentConfig)

# ============== TAB 4: CUSTOM TUNNELS ==============
$tabCustom = New-Object System.Windows.Forms.TabPage
$tabCustom.Text = "Custom Tunnels"
$tabCustom.BackColor = [System.Drawing.Color]::WhiteSmoke
$tabControl.Controls.Add($tabCustom)

$groupNewTunnel = New-Object System.Windows.Forms.GroupBox
$groupNewTunnel.Location = New-Object System.Drawing.Point(10, 10)
$groupNewTunnel.Size = New-Object System.Drawing.Size(830, 180)
$groupNewTunnel.Text = "Create Wintun Tunnel"
$tabCustom.Controls.Add($groupNewTunnel)

$lblTunnelName = New-Object System.Windows.Forms.Label
$lblTunnelName.Location = New-Object System.Drawing.Point(10, 25)
$lblTunnelName.Size = New-Object System.Drawing.Size(120, 20)
$lblTunnelName.Text = "Tunnel Name:"
$groupNewTunnel.Controls.Add($lblTunnelName)

$txtTunnelName = New-Object System.Windows.Forms.TextBox
$txtTunnelName.Location = New-Object System.Drawing.Point(140, 23)
$txtTunnelName.Size = New-Object System.Drawing.Size(250, 25)
$txtTunnelName.Text = "tunnel-001"
$groupNewTunnel.Controls.Add($txtTunnelName)

$lblPeerAddress = New-Object System.Windows.Forms.Label
$lblPeerAddress.Location = New-Object System.Drawing.Point(10, 55)
$lblPeerAddress.Size = New-Object System.Drawing.Size(120, 20)
$lblPeerAddress.Text = "Peer Address:"
$groupNewTunnel.Controls.Add($lblPeerAddress)

$txtPeerAddress = New-Object System.Windows.Forms.TextBox
$txtPeerAddress.Location = New-Object System.Drawing.Point(140, 53)
$txtPeerAddress.Size = New-Object System.Drawing.Size(250, 25)
$txtPeerAddress.Text = "10.221.108.1"
$groupNewTunnel.Controls.Add($txtPeerAddress)

$lblPeerPort = New-Object System.Windows.Forms.Label
$lblPeerPort.Location = New-Object System.Drawing.Point(400, 55)
$lblPeerPort.Size = New-Object System.Drawing.Size(80, 20)
$lblPeerPort.Text = "Port:"
$groupNewTunnel.Controls.Add($lblPeerPort)

$txtPeerPort = New-Object System.Windows.Forms.TextBox
$txtPeerPort.Location = New-Object System.Drawing.Point(480, 53)
$txtPeerPort.Size = New-Object System.Drawing.Size(100, 25)
$txtPeerPort.Text = "5500"
$groupNewTunnel.Controls.Add($txtPeerPort)

$lblVirtualIP = New-Object System.Windows.Forms.Label
$lblVirtualIP.Location = New-Object System.Drawing.Point(10, 85)
$lblVirtualIP.Size = New-Object System.Drawing.Size(120, 20)
$lblVirtualIP.Text = "Local Virtual IP:"
$groupNewTunnel.Controls.Add($lblVirtualIP)

$txtVirtualIP = New-Object System.Windows.Forms.TextBox
$txtVirtualIP.Location = New-Object System.Drawing.Point(140, 83)
$txtVirtualIP.Size = New-Object System.Drawing.Size(250, 25)
$txtVirtualIP.Text = "10.255.0.5"
$groupNewTunnel.Controls.Add($txtVirtualIP)

$lblPeerVirtualIP = New-Object System.Windows.Forms.Label
$lblPeerVirtualIP.Location = New-Object System.Drawing.Point(400, 85)
$lblPeerVirtualIP.Size = New-Object System.Drawing.Size(80, 20)
$lblPeerVirtualIP.Text = "Peer IP:"
$groupNewTunnel.Controls.Add($lblPeerVirtualIP)

$txtPeerVirtualIP = New-Object System.Windows.Forms.TextBox
$txtPeerVirtualIP.Location = New-Object System.Drawing.Point(480, 83)
$txtPeerVirtualIP.Size = New-Object System.Drawing.Size(100, 25)
$txtPeerVirtualIP.Text = "10.255.0.6"
$groupNewTunnel.Controls.Add($txtPeerVirtualIP)

# Route all traffic checkbox
$chkRouteAllTraffic = New-Object System.Windows.Forms.CheckBox
$chkRouteAllTraffic.Location = New-Object System.Drawing.Point(25, 115)
$chkRouteAllTraffic.Size = New-Object System.Drawing.Size(250, 25)
$chkRouteAllTraffic.Text = "Route all internet traffic through tunnel"
$chkRouteAllTraffic.Checked = $false
$groupNewTunnel.Controls.Add($chkRouteAllTraffic)

$btnStartCustomTunnel = New-Object System.Windows.Forms.Button
$btnStartCustomTunnel.Location = New-Object System.Drawing.Point(140, 145)
$btnStartCustomTunnel.Size = New-Object System.Drawing.Size(120, 40)
$btnStartCustomTunnel.Text = "Start Tunnel"
$btnStartCustomTunnel.BackColor = [System.Drawing.Color]::Green
$btnStartCustomTunnel.ForeColor = [System.Drawing.Color]::White
$btnStartCustomTunnel.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
$groupNewTunnel.Controls.Add($btnStartCustomTunnel)

$btnStopCustomTunnel = New-Object System.Windows.Forms.Button
$btnStopCustomTunnel.Location = New-Object System.Drawing.Point(270, 145)
$btnStopCustomTunnel.Size = New-Object System.Drawing.Size(120, 40)
$btnStopCustomTunnel.Text = "Stop Tunnel"
$btnStopCustomTunnel.BackColor = [System.Drawing.Color]::Red
$btnStopCustomTunnel.ForeColor = [System.Drawing.Color]::White
$btnStopCustomTunnel.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
$groupNewTunnel.Controls.Add($btnStopCustomTunnel)

$groupCustomTunnelList = New-Object System.Windows.Forms.GroupBox
$groupCustomTunnelList.Location = New-Object System.Drawing.Point(10, 200)
$groupCustomTunnelList.Size = New-Object System.Drawing.Size(830, 390)
$groupCustomTunnelList.Text = "Active Custom Tunnels"
$tabCustom.Controls.Add($groupCustomTunnelList)

$listCustomTunnels = New-Object System.Windows.Forms.ListView
$listCustomTunnels.Location = New-Object System.Drawing.Point(10, 20)
$listCustomTunnels.Size = New-Object System.Drawing.Size(810, 320)
$listCustomTunnels.View = [System.Windows.Forms.View]::Details
$listCustomTunnels.FullRowSelect = $true
$listCustomTunnels.GridLines = $true
$listCustomTunnels.Columns.Add("Name", 150) | Out-Null
$listCustomTunnels.Columns.Add("Peer", 150) | Out-Null
$listCustomTunnels.Columns.Add("Virtual IPs", 180) | Out-Null
$listCustomTunnels.Columns.Add("Status", 100) | Out-Null
$listCustomTunnels.Columns.Add("Bytes In", 100) | Out-Null
$listCustomTunnels.Columns.Add("Bytes Out", 100) | Out-Null
$groupCustomTunnelList.Controls.Add($listCustomTunnels)

$lblCustomTunnelInfo = New-Object System.Windows.Forms.Label
$lblCustomTunnelInfo.Location = New-Object System.Drawing.Point(10, 350)
$lblCustomTunnelInfo.Size = New-Object System.Drawing.Size(810, 30)
$lblCustomTunnelInfo.Text = "Custom tunnels use Wintun virtual adapter with UDP encapsulation"
$lblCustomTunnelInfo.ForeColor = [System.Drawing.Color]::Gray
$groupCustomTunnelList.Controls.Add($lblCustomTunnelInfo)

# ============== TAB 5: DIAGNOSTICS ==============
$tabDiag = New-Object System.Windows.Forms.TabPage
$tabDiag.Text = "Diagnostics"
$tabDiag.BackColor = [System.Drawing.Color]::White
$tabControl.Controls.Add($tabDiag)

$groupPing = New-Object System.Windows.Forms.GroupBox
$groupPing.Location = New-Object System.Drawing.Point(10, 10)
$groupPing.Size = New-Object System.Drawing.Size(830, 100)
$groupPing.Text = "Connectivity Test"
$tabDiag.Controls.Add($groupPing)

$lblPingTarget = New-Object System.Windows.Forms.Label
$lblPingTarget.Location = New-Object System.Drawing.Point(10, 30)
$lblPingTarget.Size = New-Object System.Drawing.Size(100, 20)
$lblPingTarget.Text = "Target Host:"
$groupPing.Controls.Add($lblPingTarget)

$txtPingTarget = New-Object System.Windows.Forms.TextBox
$txtPingTarget.Location = New-Object System.Drawing.Point(120, 28)
$txtPingTarget.Size = New-Object System.Drawing.Size(250, 25)
$groupPing.Controls.Add($txtPingTarget)

$btnPing = New-Object System.Windows.Forms.Button
$btnPing.Location = New-Object System.Drawing.Point(380, 25)
$btnPing.Size = New-Object System.Drawing.Size(100, 30)
$btnPing.Text = "Ping"
$btnPing.BackColor = [System.Drawing.Color]::FromArgb(0, 120, 215)
$btnPing.ForeColor = [System.Drawing.Color]::White
$btnPing.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
$groupPing.Controls.Add($btnPing)

$btnTraceroute = New-Object System.Windows.Forms.Button
$btnTraceroute.Location = New-Object System.Drawing.Point(490, 25)
$btnTraceroute.Size = New-Object System.Drawing.Size(100, 30)
$btnTraceroute.Text = "Traceroute"
$btnTraceroute.BackColor = [System.Drawing.Color]::FromArgb(0, 120, 215)
$btnTraceroute.ForeColor = [System.Drawing.Color]::White
$btnTraceroute.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
$groupPing.Controls.Add($btnTraceroute)

$lblPingResult = New-Object System.Windows.Forms.Label
$lblPingResult.Location = New-Object System.Drawing.Point(10, 65)
$lblPingResult.Size = New-Object System.Drawing.Size(810, 25)
$lblPingResult.Text = "Result: -"
$groupPing.Controls.Add($lblPingResult)

# IPsec Status
$groupIPsec = New-Object System.Windows.Forms.GroupBox
$groupIPsec.Location = New-Object System.Drawing.Point(10, 120)
$groupIPsec.Size = New-Object System.Drawing.Size(830, 460)
$groupIPsec.Text = "IPsec Policy Status"
$tabDiag.Controls.Add($groupIPsec)

$txtIPsecStatus = New-Object System.Windows.Forms.TextBox
$txtIPsecStatus.Location = New-Object System.Drawing.Point(10, 60)
$txtIPsecStatus.Size = New-Object System.Drawing.Size(810, 385)
$txtIPsecStatus.Multiline = $true
$txtIPsecStatus.ScrollBars = "Vertical"
$txtIPsecStatus.Font = New-Object System.Drawing.Font("Consolas", 9)
$txtIPsecStatus.ReadOnly = $true
$groupIPsec.Controls.Add($txtIPsecStatus)

$btnCheckIPsec = New-Object System.Windows.Forms.Button
$btnCheckIPsec.Location = New-Object System.Drawing.Point(10, 20)
$btnCheckIPsec.Size = New-Object System.Drawing.Size(150, 30)
$btnCheckIPsec.Text = "Check IPsec Status"
$btnCheckIPsec.BackColor = [System.Drawing.Color]::FromArgb(0, 120, 215)
$btnCheckIPsec.ForeColor = [System.Drawing.Color]::White
$btnCheckIPsec.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
$groupIPsec.Controls.Add($btnCheckIPsec)

# ============== FUNCTIONS ==============

function Write-Log {
    param([string]$Message)
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $logEntry = "[$timestamp] $Message"
    $Script:LogBuffer.Add($logEntry) | Out-Null
    $txtLogs.AppendText($logEntry + "`r`n")
    $txtLogs.SelectionStart = $txtLogs.TextLength
    $txtLogs.ScrollToCaret()
}

function Start-CustomTunnel {
    param(
        [string]$Name,
        [string]$PeerAddress,
        [int]$PeerPort,
        [string]$LocalVIP,
        [string]$PeerVIP,
        [int]$RouteMetric = 10
    )
    
    try {
        Write-Log "[TUNNEL] Starting custom tunnel: $Name -> ${PeerAddress}:${PeerPort} (metric: $RouteMetric)"
        
        # Create Python script to start tunnel
        $scriptPath = Join-Path $PSScriptRoot "start_tunnel_$Name.py"
        
        $pythonScript = @"
import os
import sys
import time
import logging
import requests
import json
from datetime import datetime

# Fix Windows console encoding
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Configure logging
log_file = os.path.join(os.path.dirname(__file__), 'tunnel_$Name.log')
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler()
    ]
)

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from common.models import (
    TunnelConfig, ConnectionType, PeerConfig, LocalConfig,
    IKEProposal, ESPProposal, TrafficSelector, NetworkSubnet,
    AuthMethod, EncryptionAlgorithm, IntegrityAlgorithm, DHGroup
)
from wfp_manager import WFPManager
from policy_manager import WindowsPolicyManager
from tunnel_manager import WindowsTunnelManager

WINTUN_DLL_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'wintun.dll'))

print('=' * 60)
print('Creating tunnel $Name to ${PeerAddress}:${PeerPort}')
print('=' * 60)

# Initialize managers
print('[1/4] Initializing WFP manager...')
wfp = WFPManager()
wfp.initialize()

print('[2/4] Initializing policy manager...')
policy_mgr = WindowsPolicyManager(wfp)
policy_mgr.initialize()

print('[3/4] Initializing tunnel manager...')
tunnel_mgr = WindowsTunnelManager(
    wfp_manager=wfp,
    policy_manager=policy_mgr,
    wintun_dll_path=WINTUN_DLL_PATH
)

if not tunnel_mgr.initialize():
    print('ERROR: Failed to initialize tunnel manager')
    sys.exit(1)

# Create tunnel config
tunnel = TunnelConfig(
    id='$Name',
    name='Custom Tunnel $Name',
    type=ConnectionType.HOST_TO_HOST,
    local=LocalConfig(
        identifier='windows-client',
        address='0.0.0.0',
        port=$PeerPort,
        nat_t_port=$PeerPort
    ),
    peer=PeerConfig(
        identifier='peer-${PeerAddress}',
        address='$PeerAddress',
        port=$PeerPort,
        nat_t_port=$PeerPort,
        auth_method=AuthMethod.PSK,
        psk='test-shared-secret-123'
    ),
    ike_proposal=IKEProposal(
        encryption=EncryptionAlgorithm.AES_256_GCM,
        integrity=IntegrityAlgorithm.SHA256,
        dh_group=DHGroup.DH19,
        lifetime=28800
    ),
    esp_proposal=ESPProposal(
        encryption=EncryptionAlgorithm.AES_256_GCM,
        integrity=IntegrityAlgorithm.SHA256,
        lifetime=3600
    ),
    traffic_selectors=[
        TrafficSelector(
            local_subnets=[NetworkSubnet.from_cidr('0.0.0.0/0')],
            remote_subnets=[NetworkSubnet.from_cidr('0.0.0.0/0')],
            protocol='any'
        )
    ],
    enabled=True
)

print('[4/4] Creating tunnel to ${PeerAddress}...')
result = tunnel_mgr.add_tunnel(tunnel, route_metric=$RouteMetric)

if result:
    print('Tunnel created successfully!')
    print('Status: UP')
    print('=' * 60)
    
    # Dashboard configuration
    import socket
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    
    dashboard_base = 'http://${PeerAddress}:8443/api/v1'
    start_time = datetime.utcnow()
    device_id = None
    tunnel_id = None
    
    # Get local IP address
    local_ip = '0.0.0.0'
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('${PeerAddress}', ${PeerPort}))
        local_ip = s.getsockname()[0]
        s.close()
    except:
        pass
    
    hostname = socket.gethostname()
    
    # Step 1: Register device
    try:
        print(f'[DASHBOARD] Registering device {hostname} at {local_ip}...')
        device_payload = {
            'hostname': hostname,
            'os_type': 'windows',
            'os_version': 'Windows 11',
            'agent_version': '1.0.0',
            'ip_addresses': [local_ip]
        }
        resp = requests.post(f'{dashboard_base}/devices/register', json=device_payload, timeout=5, verify=False)
        if resp.status_code in [200, 201]:
            device_id = resp.json().get('device_id')
            print(f'[DASHBOARD] Device registered: ID={device_id}')
        else:
            print(f'[DASHBOARD] Device registration failed: {resp.status_code}')
    except Exception as e:
        print(f'[DASHBOARD] Device registration error: {e}')
    
    # Step 2: Create tunnel in dashboard
    if device_id:
        try:
            print(f'[DASHBOARD] Creating tunnel $Name...')
            tunnel_payload = {
                'name': 'Custom Tunnel $Name',
                'device_id': device_id,
                'local_address': local_ip,
                'local_subnet': '$LocalVIP/30',
                'remote_gateway': '${PeerAddress}',
                'remote_subnet': '$PeerVIP/30',
                'ipsec_mode': 'esp-tunnel',
                'encryption_algorithm': 'aes256gcm',
                'integrity_algorithm': 'sha256',
                'dh_group': 'ecdhp256',
                'psk': 'test-shared-secret-123',
                'auto_start': False
            }
            resp = requests.post(f'{dashboard_base}/tunnels', json=tunnel_payload, timeout=5, verify=False)
            if resp.status_code in [200, 201]:
                tunnel_id = resp.json().get('tunnel', {}).get('id')
                print(f'[DASHBOARD] Tunnel created: ID={tunnel_id}')
            else:
                print(f'[DASHBOARD] Tunnel creation failed: {resp.status_code} - {resp.text}')
        except Exception as e:
            print(f'[DASHBOARD] Tunnel creation error: {e}')
    
    # Step 3: Keep running and update stats
    try:
        while True:
            time.sleep(5)
            tunnels = tunnel_mgr.list_tunnels()
            for t in tunnels:
                if t['id'] == '$Name':
                    bytes_in = t['bytes_in']
                    bytes_out = t['bytes_out']
                    packets_in = t.get('packets_in', 0)
                    packets_out = t.get('packets_out', 0)
                    print(f'Stats - Bytes In: {bytes_in}, Bytes Out: {bytes_out}')
                    
                    # Update stats in dashboard
                    if tunnel_id:
                        try:
                            stats_payload = {
                                'ike_state': 'established',
                                'child_state': 'established',
                                'bytes_in': bytes_in,
                                'bytes_out': bytes_out,
                                'packets_in': packets_in,
                                'packets_out': packets_out
                            }
                            requests.post(f'{dashboard_base}/tunnels/{tunnel_id}/stats', 
                                        json=stats_payload, timeout=2, verify=False)
                        except Exception as e:
                            pass  # Silently ignore dashboard errors
    except KeyboardInterrupt:
        print('Stopping tunnel...')
else:
    print('ERROR: Failed to create tunnel')
    sys.exit(1)
"@
        
        $pythonScript | Out-File -FilePath $scriptPath -Encoding UTF8
        
        # Start process with elevated privileges (inherits from parent)
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = "python"
        $psi.Arguments = "`"$scriptPath`""
        $psi.WorkingDirectory = $PSScriptRoot
        $psi.WindowStyle = [System.Diagnostics.ProcessWindowStyle]::Minimized
        $psi.UseShellExecute = $true  # Required to inherit admin privileges
        
        $process = [System.Diagnostics.Process]::Start($psi)
        
        $Script:TunnelProcesses[$Name] = $process
        $Script:CustomTunnels[$Name] = @{
            PeerAddress = $PeerAddress
            PeerPort = $PeerPort
            LocalVIP = $LocalVIP
            PeerVIP = $PeerVIP
            Status = "UP"
            BytesIn = 0
            BytesOut = 0
            StartTime = Get-Date
        }
        
        Write-Log "[OK] Custom tunnel started: $Name (PID: $($process.Id))"
        Refresh-CustomTunnelList
        
        [System.Windows.Forms.MessageBox]::Show(
            "Tunnel '$Name' started successfully!`n`nPeer: ${PeerAddress}:${PeerPort}`nVirtual IPs: $LocalVIP <-> $PeerVIP",
            "Success",
            [System.Windows.Forms.MessageBoxButtons]::OK,
            [System.Windows.Forms.MessageBoxIcon]::Information
        )
    } catch {
        Write-Log "[ERROR] Failed to start tunnel: $($_.Exception.Message)"
        [System.Windows.Forms.MessageBox]::Show(
            "Failed to start tunnel: $($_.Exception.Message)",
            "Error",
            [System.Windows.Forms.MessageBoxButtons]::OK,
            [System.Windows.Forms.MessageBoxIcon]::Error
        )
    }
}

function Stop-CustomTunnel {
    param([string]$Name)
    
    try {
        Write-Log "[TUNNEL] Stopping custom tunnel: $Name"
        
        if ($Script:TunnelProcesses.ContainsKey($Name)) {
            $process = $Script:TunnelProcesses[$Name]
            
            if (-not $process.HasExited) {
                $process.Kill()
                $process.WaitForExit(5000)
            }
            
            $Script:TunnelProcesses.Remove($Name)
            $Script:CustomTunnels.Remove($Name)
            
            # Clean up script file
            $scriptPath = Join-Path $PSScriptRoot "start_tunnel_$Name.py"
            if (Test-Path $scriptPath) {
                Remove-Item $scriptPath -Force
            }
            
            Write-Log "[OK] Custom tunnel stopped: $Name"
            Refresh-CustomTunnelList
            
            [System.Windows.Forms.MessageBox]::Show(
                "Tunnel '$Name' stopped",
                "Success",
                [System.Windows.Forms.MessageBoxButtons]::OK,
                [System.Windows.Forms.MessageBoxIcon]::Information
            )
        } else {
            Write-Log "[WARN] Tunnel not found: $Name"
        }
    } catch {
        Write-Log "[ERROR] Failed to stop tunnel: $($_.Exception.Message)"
    }
}

function Refresh-CustomTunnelList {
    $listCustomTunnels.Items.Clear()
    
    foreach ($tunnelName in $Script:CustomTunnels.Keys) {
        $tunnel = $Script:CustomTunnels[$tunnelName]
        
        $item = New-Object System.Windows.Forms.ListViewItem($tunnelName)
        $item.SubItems.Add("$($tunnel.PeerAddress):$($tunnel.PeerPort)") | Out-Null
        $item.SubItems.Add("$($tunnel.LocalVIP) <-> $($tunnel.PeerVIP)") | Out-Null
        
        # Check if process is still running
        if ($Script:TunnelProcesses.ContainsKey($tunnelName)) {
            $process = $Script:TunnelProcesses[$tunnelName]
            if ($process.HasExited) {
                $item.SubItems.Add("DOWN") | Out-Null
                $item.ForeColor = [System.Drawing.Color]::Red
            } else {
                $item.SubItems.Add("UP") | Out-Null
                $item.ForeColor = [System.Drawing.Color]::Green
            }
        } else {
            $item.SubItems.Add("UNKNOWN") | Out-Null
        }
        
        $item.SubItems.Add("$($tunnel.BytesIn)") | Out-Null
        $item.SubItems.Add("$($tunnel.BytesOut)") | Out-Null
        
        $listCustomTunnels.Items.Add($item) | Out-Null
    }
}

function Refresh-TunnelList {
    $listTunnels.Items.Clear()
    
    try {
        $vpnConnections = Get-VpnConnection -ErrorAction SilentlyContinue
        
        $totalTunnels = 0
        $connectedCount = 0
        $disconnectedCount = 0
        $totalIn = 0
        $totalOut = 0
        
        # Pre-fetch all adapter statistics (including hidden) to ensure we catch the VPN adapter
        $allStats = Get-NetAdapter -IncludeHidden -ErrorAction SilentlyContinue | Get-NetAdapterStatistics -ErrorAction SilentlyContinue

        # Pre-fetch global IPsec stats as fallback
        $globalBytesIn = 0
        $globalBytesOut = 0
        try {
            $netshOutput = netsh ipsec dynamic show all
            $lIn = $netshOutput | Select-String "Bytes Received In Tunnels"
            if ($lIn) { 
                $val = $lIn.ToString().Split(":")[-1].Trim().Replace(",", "")
                if ($val -match "^\d+$") { $globalBytesIn = [long]$val }
            }
            $lOut = $netshOutput | Select-String "Bytes Sent In Tunnels"
            if ($lOut) { 
                $val = $lOut.ToString().Split(":")[-1].Trim().Replace(",", "")
                if ($val -match "^\d+$") { $globalBytesOut = [long]$val }
            }
        } catch {}

        foreach ($vpn in $vpnConnections) {
            $item = New-Object System.Windows.Forms.ListViewItem($vpn.Name)
            $item.SubItems.Add($vpn.ServerAddress) | Out-Null
            
            $status = $vpn.ConnectionStatus
            $item.SubItems.Add($status) | Out-Null
            
            $bytesIn = 0
            $bytesOut = 0

            if ($status -eq "Connected") {
                $item.ForeColor = [System.Drawing.Color]::Green
                $connectedCount++
                
                # Find matching statistics from the pre-fetched list
                $stats = $allStats | Where-Object { $_.Name -eq $vpn.Name } | Select-Object -First 1
                
                if ($stats -and ($stats.ReceivedBytes -gt 0 -or $stats.SentBytes -gt 0)) {
                    $bytesIn = $stats.ReceivedBytes
                    $bytesOut = $stats.SentBytes
                } else {
                    # Fallback to global stats
                    $bytesIn = $globalBytesIn
                    $bytesOut = $globalBytesOut
                }
            } else {
                $item.ForeColor = [System.Drawing.Color]::Red
                $disconnectedCount++
            }
            
            $totalIn += $bytesIn
            $totalOut += $bytesOut
            
            # Display raw bytes
            $item.SubItems.Add("$bytesIn") | Out-Null
            $item.SubItems.Add("$bytesOut") | Out-Null
            $item.SubItems.Add((Get-Date).ToString()) | Out-Null
            
            $listTunnels.Items.Add($item) | Out-Null
            $totalTunnels++
        }
        
        $lblTotalTunnels.Text = "Total Tunnels: $totalTunnels"
        $lblConnected.Text = "Connected: $connectedCount"
        $lblDisconnected.Text = "Disconnected: $disconnectedCount"
        $lblTotalTraffic.Text = "Total Traffic: In: $totalIn bytes | Out: $totalOut bytes"
        
        Write-Log "[OK] Refreshed tunnel list: $totalTunnels tunnels found"
    } catch {
        Write-Log "[ERROR] Error refreshing tunnels: $_"
    }
}

function Load-LocalVPNConfig {
    # Load local VPN configuration details
    try {
        $output = "=== Local VPN Connections ===`r`n`r`n"
        $vpnConnections = @(Get-VpnConnection -ErrorAction SilentlyContinue)
        
        if ($vpnConnections -and $vpnConnections.Count -gt 0) {
            foreach ($vpn in $vpnConnections) {
                $output += "Name: $($vpn.Name)`r`n"
                $output += "Server: $($vpn.ServerAddress)`r`n"
                $output += "Status: $($vpn.ConnectionStatus)`r`n"
                $output += "Tunnel Type: $($vpn.TunnelingProtocol)`r`n"
                $authMethods = if ($vpn.AuthenticationMethod) { $vpn.AuthenticationMethod -join ', ' } else { 'N/A' }
                $output += "Auth Method: $authMethods`r`n"
                $output += "Encryption: $($vpn.EncryptionLevel)`r`n"
                $output += "Split Tunneling: $($vpn.SplitTunneling)`r`n"
                $output += "Remember Credential: $($vpn.RememberCredential)`r`n"
                $output += ("-" * 40) + "`r`n`r`n"
            }
        } else {
            $output += "No VPN connections configured.`r`n"
        }
        
        $txtCurrentConfig.Text = $output
    } catch {
        $txtCurrentConfig.Text = "Error loading VPN config: $($_.Exception.Message)"
    }
}

function Register-Device {
    try {
        Write-Log "[INIT] Registering device with central server..."
        $url = "$($Script:ServerURL)/register"
        
        $localIP = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.InterfaceAlias -notlike "*Loopback*" -and $_.IPAddress -notlike "169.254.*"} | Select-Object -First 1).IPAddress
        if (-not $localIP) { $localIP = "127.0.0.1" }
        $osVersion = (Get-CimInstance Win32_OperatingSystem).Version
        
        $body = @{
            hostname = $env:COMPUTERNAME
            os_type = "windows"
            os_version = $osVersion
            agent_version = "1.0.0"
            ip_addresses = @($localIP)
            # We send our generated ID so the server uses it (or maps to it)
            # Note: The server might assign a NEW ID if we don't handle it, 
            # but for now we rely on the server accepting our registration.
            # If the server ignores our ID and gives a new one, we should update.
            # However, the current server implementation (checked in devices.py) 
            # generates a new ID if not found. 
            # To force our ID, we might need to adjust the server or just accept the server's ID.
            # Let's try to send it as metadata or just rely on hostname matching for now.
        } | ConvertTo-Json
        
        $response = Invoke-RestMethod -Uri $url -Method Post -Body $body -ContentType "application/json" -TimeoutSec 5 -ErrorAction Stop
        
        if ($response.status -eq "success") {
            if ($response.device_id) {
                $Script:DeviceID = $response.device_id
                # Save the server-assigned ID to ensure consistency
                $scriptPath = $PSScriptRoot
                if (-not $scriptPath) { $scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Definition }
                $idFile = Join-Path $scriptPath "device_id.txt"
                $Script:DeviceID | Out-File -FilePath $idFile -Encoding ascii -Force
                
                Write-Log "[OK] Device registered successfully. ID: $($Script:DeviceID)"
                $lblDeviceID.Text = "Device ID: $($Script:DeviceID)"
            }
        }
    } catch {
        Write-Log "[WARN] Device registration failed: $($_.Exception.Message)"
        Write-Log "[INFO] Continuing with local Device ID: $($Script:DeviceID)"
    }
}

function Sync-WithServer {
    try {
        Write-Log "[SYNC] Syncing with central server..."
        $url = "$($Script:ServerURL)/$($Script:DeviceID)/config"
        
        # Report current status during sync
        $vpnConnections = Get-VpnConnection -ErrorAction SilentlyContinue
        $isConnected = $false
        if ($vpnConnections) {
            foreach ($vpn in $vpnConnections) {
                if ($vpn.ConnectionStatus -eq "Connected") {
                    $isConnected = $true
                    break
                }
            }
        }
        
        $statusToReport = if ($isConnected) { "CONNECTED" } else { "DISCONNECTED" }
        Report-Status $statusToReport
        
        try {
            $response = Invoke-RestMethod -Uri $url -Method Get -TimeoutSec 5 -ErrorAction Stop
            
            if ($response -and $response.config_text) {
                $txtCurrentConfig.Text = $response.config_text
                Write-Log "[OK] Configuration synced successfully"
                $lblLastSync.Text = "Last Sync: $(Get-Date -Format 'HH:mm:ss')"
            } else {
                # No server config, load local
                Load-LocalVPNConfig
                $lblLastSync.Text = "Last Sync: $(Get-Date -Format 'HH:mm:ss') (local)"
                Write-Log "[OK] Loaded local VPN configuration"
            }
        } catch {
            Write-Log "[WARN] Server unavailable, loading local config"
            Load-LocalVPNConfig
            $lblLastSync.Text = "Offline Mode"
        }
    } catch {
        Write-Log "[ERROR] Sync error: $($_.Exception.Message)"
        $lblLastSync.Text = "Error"
    }
}

function Report-Status {
    param (
        [string]$Status
    )
    
    try {
        $url = "$($Script:ServerURL)/status"
        $body = @{
            id = $Script:DeviceID
            status = $Status
        } | ConvertTo-Json
        
        Invoke-RestMethod -Uri $url -Method Post -Body $body -ContentType "application/json" -TimeoutSec 5 -ErrorAction SilentlyContinue
        Write-Log "[REPORT] Reported status '$Status' to server"
    } catch {
        Write-Log "[WARN] Failed to report status: $($_.Exception.Message)"
    }
}

function Get-TunnelStats {
    param (
        [string]$TunnelName
    )
    
    $bytesIn = 0
    $bytesOut = 0
    
    try {
        # Method 1: Adapter Stats
        $allStats = Get-NetAdapter -IncludeHidden -ErrorAction SilentlyContinue | Get-NetAdapterStatistics -ErrorAction SilentlyContinue
        $stats = $allStats | Where-Object { $_.Name -eq $TunnelName } | Select-Object -First 1
        
        if ($stats) {
            $bytesIn = $stats.ReceivedBytes
            $bytesOut = $stats.SentBytes
        }
    } catch {
        Write-Log "[DEBUG] Failed to get adapter stats for ${TunnelName}: $_"
    }
    
    # Method 2: Fallback to netsh (Global IPsec stats)
    # Useful when Native IPsec is used and virtual adapter doesn't show traffic
    if ($bytesIn -eq 0 -and $bytesOut -eq 0) {
        try {
            $netshOutput = netsh ipsec dynamic show all
            
            $lIn = $netshOutput | Select-String "Bytes Received In Tunnels"
            if ($lIn) { 
                $val = $lIn.ToString().Split(":")[-1].Trim().Replace(",", "")
                if ($val -match "^\d+$") { $bytesIn = [long]$val }
            }
            
            $lOut = $netshOutput | Select-String "Bytes Sent In Tunnels"
            if ($lOut) { 
                $val = $lOut.ToString().Split(":")[-1].Trim().Replace(",", "")
                if ($val -match "^\d+$") { $bytesOut = [long]$val }
            }
        } catch {
            Write-Log "[DEBUG] Failed to get netsh stats: $_"
        }
    }
    
    return @{ BytesIn = $bytesIn; BytesOut = $bytesOut }
}

function Sync-Tunnel-Status {
    param (
        [string]$TunnelName,
        [string]$RemoteAddress,
        [string]$Status  # "ESTABLISHED" or "DISCONNECTED"
    )
    
    try {
        $cleanUrl = $Script:ServerURL.Trim()
        if ($cleanUrl.EndsWith("/devices")) {
            $baseUrl = $cleanUrl.Substring(0, $cleanUrl.Length - 8) + "/tunnels"
        } else {
            $baseUrl = $cleanUrl.Replace("/devices", "/tunnels")
        }
        
        # Ensure BaseURL is valid
        if ([string]::IsNullOrWhiteSpace($baseUrl)) {
            Write-Log "[ERROR] BaseURL is empty. ServerURL was: '$Script:ServerURL'"
            return
        }

        # Write-Log "[DEBUG] Sync-Tunnel-Status: BaseURL='$baseUrl' DeviceID='$($Script:DeviceID)'"
        
        # 1. Find Tunnel
        $uri = "$baseUrl" + "?device_id=" + $Script:DeviceID
        # Write-Log "[DEBUG] Checking tunnel at URI: $uri"
        
        try {
            $existingTunnels = Invoke-RestMethod -Uri $uri -Method Get -ErrorAction Stop
        } catch {
            # Write-Log "[DEBUG] Failed to fetch tunnels: $($_.Exception.Message)"
            $existingTunnels = $null
        }
        
        $tunnelId = $null
        
        if ($existingTunnels -and $existingTunnels.tunnels) {
            $match = $existingTunnels.tunnels | Where-Object { $_.name -eq $TunnelName }
            if ($match) { 
                $tunnelId = $match.id 
                # Write-Log "[DEBUG] Found existing tunnel ID: $tunnelId"
            }
        }
        
        # 2. Create if missing (only if we are connecting)
        if (-not $tunnelId) {
            if ($Status -eq "ESTABLISHED") {
                Write-Log "[INFO] Registering new tunnel '$TunnelName' on server..."
                
                $ipObj = Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.InterfaceAlias -notlike "*Loopback*" -and $_.IPAddress -notlike "169.254.*"} | Select-Object -First 1
                $localIP = if ($ipObj) { $ipObj.IPAddress } else { "127.0.0.1" }
                
                $body = @{
                    name = $TunnelName
                    device_id = $Script:DeviceID
                    local_address = $localIP
                    local_subnet = "$localIP/32"
                    remote_gateway = $RemoteAddress
                    remote_subnet = "$RemoteAddress/32"
                    ipsec_mode = "esp-tunnel"
                    auto_start = $true
                } | ConvertTo-Json
                
                Write-Log "[DEBUG] Creating tunnel at $baseUrl with body: $body"
                Invoke-RestMethod -Uri $baseUrl -Method Post -Body $body -ContentType "application/json"
                
                # Fetch ID
                Start-Sleep -Seconds 1
                $existingTunnels = Invoke-RestMethod -Uri $uri -Method Get -ErrorAction SilentlyContinue
                $match = $existingTunnels.tunnels | Where-Object { $_.name -eq $TunnelName }
                if ($match) { $tunnelId = $match.id }
            } else {
                # Write-Log "[WARN] Tunnel '$TunnelName' not found on server, cannot update status."
                return
            }
        }
        
        # 3. Update Status
        if ($tunnelId) {
            $statsUrl = "$baseUrl/$tunnelId/stats"
            
            # Fetch stats
            $bytesIn = 0
            $bytesOut = 0
            
            if ($Status -eq "ESTABLISHED") {
                $stats = Get-TunnelStats -TunnelName $TunnelName
                $bytesIn = $stats.BytesIn
                $bytesOut = $stats.BytesOut
            }

            $statsBody = @{
                ike_state = $Status
                child_state = $Status
                bytes_in = $bytesIn
                bytes_out = $bytesOut
            } | ConvertTo-Json
            
            # Write-Log "[DEBUG] Updating stats at $statsUrl"
            Invoke-RestMethod -Uri $statsUrl -Method Post -Body $statsBody -ContentType "application/json"
            # Write-Log "[REPORT] Updated tunnel '$TunnelName' status to $Status"
        }
        
    } catch {
        Write-Log "[WARN] Server sync failed for tunnel: $($_.Exception.Message)"
        # Write-Log "[DEBUG] Stack Trace: $($_.ScriptStackTrace)"
    }
}

function Connect-SelectedTunnel {
    if ($listTunnels.SelectedItems.Count -eq 0) {
        [System.Windows.Forms.MessageBox]::Show("Please select a tunnel to connect", "No Selection", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Warning)
        return
    }
    
    $tunnelName = $listTunnels.SelectedItems[0].Text
    
    try {
        Write-Log "[CONNECT] Connecting to tunnel: $tunnelName"
        
        # Use rasdial for command-line connection
        $result = & rasdial $tunnelName 2>&1
        
        # Wait for connection to establish
        Start-Sleep -Seconds 2
        
        # Check if connected
        $vpn = Get-VpnConnection -Name $tunnelName -ErrorAction SilentlyContinue
        if ($vpn -and $vpn.ConnectionStatus -eq "Connected") {
            Write-Log "[OK] Successfully connected to $tunnelName"
            Report-Status "CONNECTED"
            Sync-Tunnel-Status $tunnelName $vpn.ServerAddress "ESTABLISHED"
            [System.Windows.Forms.MessageBox]::Show("Connected to $tunnelName", "Success", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Information)
        } else {
            Write-Log "[ERROR] Failed to connect to $tunnelName"
            [System.Windows.Forms.MessageBox]::Show("Failed to connect to $tunnelName`n$result", "Connection Failed", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Error)
        }
    } catch {
        Write-Log "[ERROR] Error connecting to tunnel: $_"
        [System.Windows.Forms.MessageBox]::Show("Error connecting to tunnel: $_", "Error", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Error)
    } finally {
        Refresh-TunnelList
    }
}

function Disconnect-SelectedTunnel {
    if ($listTunnels.SelectedItems.Count -eq 0) {
        [System.Windows.Forms.MessageBox]::Show("Please select a tunnel to disconnect", "No Selection", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Warning)
        return
    }
    
    $tunnelName = $listTunnels.SelectedItems[0].Text
    
    try {
        Write-Log "[DISCONNECT] Disconnecting tunnel: $tunnelName"
        $result = & rasdial $tunnelName /disconnect 2>&1
        Start-Sleep -Seconds 1
        Write-Log "[OK] Disconnected from $tunnelName"
        Report-Status "DISCONNECTED"
        [System.Windows.Forms.MessageBox]::Show("Disconnected from $tunnelName", "Success", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Information)
    } catch {
        Write-Log "[ERROR] Error disconnecting tunnel: $_"
        [System.Windows.Forms.MessageBox]::Show("Error disconnecting tunnel: $_", "Error", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Error)
    } finally {
        Refresh-TunnelList
    }
}

function Test-Ping {
    if ($listTunnels.SelectedItems.Count -eq 0) {
        [System.Windows.Forms.MessageBox]::Show("Please select a tunnel to ping", "No Selection", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Warning)
        return
    }
    
    $tunnelName = $listTunnels.SelectedItems[0].Text
    $vpn = Get-VpnConnection -Name $tunnelName -ErrorAction SilentlyContinue
    
    if (-not $vpn) {
        [System.Windows.Forms.MessageBox]::Show("Tunnel not found", "Error", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Error)
        return
    }
    
    Write-Log "[PING] Testing connectivity to $($vpn.ServerAddress)"
    $pingResult = Test-Connection -ComputerName $vpn.ServerAddress -Count 4 -ErrorAction SilentlyContinue
    
    if ($pingResult) {
        $avgTime = ($pingResult | Measure-Object -Property ResponseTime -Average).Average
        $message = "Ping successful to $($vpn.ServerAddress)`nAverage response time: $([math]::Round($avgTime, 2)) ms"
        [System.Windows.Forms.MessageBox]::Show($message, "Ping Result", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Information)
    } else {
        [System.Windows.Forms.MessageBox]::Show("Ping failed to $($vpn.ServerAddress)", "Ping Result", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Warning)
    }
}

function Run-Traceroute {
    if ($listTunnels.SelectedItems.Count -eq 0) {
        [System.Windows.Forms.MessageBox]::Show("Please select a tunnel for traceroute", "No Selection", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Warning)
        return
    }
    
    $tunnelName = $listTunnels.SelectedItems[0].Text
    $vpn = Get-VpnConnection -Name $tunnelName -ErrorAction SilentlyContinue
    
    if (-not $vpn) {
        [System.Windows.Forms.MessageBox]::Show("Tunnel not found", "Error", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Error)
        return
    }
    
    Write-Log "[TRACEROUTE] Running traceroute to $($vpn.ServerAddress)"
    $trace = & tracert -d -h 5 $vpn.ServerAddress 2>&1
    [System.Windows.Forms.MessageBox]::Show($trace -join "`n", "Traceroute Result", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Information)
}

function Check-IPsecStatus {
    Write-Log "[STATUS] Checking IPsec status"
    
    $vpnConnections = Get-VpnConnection -ErrorAction SilentlyContinue
    $mainModeSAs = Get-NetIPsecMainModeSA -ErrorAction SilentlyContinue
    
    $status = "VPN Connections: $($vpnConnections.Count)`n"
    $status += "IPsec Main Mode SAs: $($mainModeSAs.Count)`n`n"
    
    foreach ($vpn in $vpnConnections) {
        $status += "Connection: $($vpn.Name)`n"
        $status += "  Status: $($vpn.ConnectionStatus)`n"
        $status += "  Server: $($vpn.ServerAddress)`n`n"
    }
    
    $netStats = Get-NetAdapter | Where-Object {$_.Status -eq "Up"} | Select-Object Name, LinkSpeed
    $status += "Active Network Adapters:`n"
    foreach ($adapter in $netStats) {
        $status += "  $($adapter.Name): $($adapter.LinkSpeed)`n"
    }
    
    [System.Windows.Forms.MessageBox]::Show($status, "IPsec Status", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Information)
}

# ============== EVENT HANDLERS ==============
$btnConnect.Add_Click({ Connect-SelectedTunnel })
$btnDisconnect.Add_Click({ Disconnect-SelectedTunnel })

$btnCreateTunnel.Add_Click({
    $tabControl.SelectedTab = $tabCustom
})

$btnStartCustomTunnel.Add_Click({
    $name = $txtTunnelName.Text
    $peer = $txtPeerAddress.Text
    $port = [int]$txtPeerPort.Text
    $localVIP = $txtVirtualIP.Text
    $peerVIP = $txtPeerVirtualIP.Text
    $routeMetric = if ($chkRouteAllTraffic.Checked) { 0 } else { 10 }
    
    if ([string]::IsNullOrWhiteSpace($name) -or [string]::IsNullOrWhiteSpace($peer)) {
        [System.Windows.Forms.MessageBox]::Show(
            "Please fill in tunnel name and peer address",
            "Missing Information",
            [System.Windows.Forms.MessageBoxButtons]::OK,
            [System.Windows.Forms.MessageBoxIcon]::Warning
        )
        return
    }
    
    Start-CustomTunnel -Name $name -PeerAddress $peer -PeerPort $port -LocalVIP $localVIP -PeerVIP $peerVIP -RouteMetric $routeMetric
})

$btnStopCustomTunnel.Add_Click({
    if ($listCustomTunnels.SelectedItems.Count -eq 0) {
        [System.Windows.Forms.MessageBox]::Show(
            "Please select a tunnel to stop",
            "No Selection",
            [System.Windows.Forms.MessageBoxButtons]::OK,
            [System.Windows.Forms.MessageBoxIcon]::Warning
        )
        return
    }
    
    $tunnelName = $listCustomTunnels.SelectedItems[0].Text
    Stop-CustomTunnel -Name $tunnelName
})

# Other event handlers
$btnManualSync.Add_Click({ Sync-WithServer })
$btnRefresh.Add_Click({ Refresh-TunnelList })

$btnClearLogs.Add_Click({ 
    $txtLogs.Clear()
    $Script:LogBuffer.Clear()
    Write-Log "[OK] Logs cleared"
})

$btnExportLogs.Add_Click({
    $saveDialog = New-Object System.Windows.Forms.SaveFileDialog
    $saveDialog.Filter = "Log Files (*.log)|*.log|Text Files (*.txt)|*.txt"
    $saveDialog.FileName = "agent-logs-$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
    
    if ($saveDialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
        $Script:LogBuffer | Out-File -FilePath $saveDialog.FileName
        Write-Log "[OK] Logs exported to: $($saveDialog.FileName)"
        [System.Windows.Forms.MessageBox]::Show("Logs exported successfully!", "Export Complete", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Information)
    }
})

$btnSaveConfig.Add_Click({
    $Script:ServerURL = $txtServerURL.Text
    $Script:DeviceID = $txtDeviceIDConfig.Text
    Write-Log "[OK] Configuration saved"
    [System.Windows.Forms.MessageBox]::Show("Configuration saved successfully!", "Saved", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Information)
})

$btnPing.Add_Click({ Test-Ping })
$btnTraceroute.Add_Click({ Run-Traceroute })
$btnCheckIPsec.Add_Click({ Check-IPsecStatus })

# ============== TIMER ==============
$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 30000 # 30 seconds (slower to allow user interaction)
$timer.Add_Tick({
    Refresh-TunnelList
    Refresh-CustomTunnelList
    
    # Sync stats for connected tunnels
    $vpnConnections = Get-VpnConnection -ErrorAction SilentlyContinue
    foreach ($vpn in $vpnConnections) {
        if ($vpn.ConnectionStatus -eq "Connected") {
            Sync-Tunnel-Status $vpn.Name $vpn.ServerAddress "ESTABLISHED"
        }
    }
    
    # Update uptime
    $uptime = (Get-Date) - $Script:StartTime
    $lblUptime.Text = "Agent Uptime: $([math]::Floor($uptime.TotalMinutes)) minutes"
})
$timer.Start()

# Cleanup on exit
$form.Add_FormClosing({
    Write-Log "[STOP] Shutting down agent..."
    
    # Stop all custom tunnels
    foreach ($tunnelName in $Script:TunnelProcesses.Keys) {
        try {
            $process = $Script:TunnelProcesses[$tunnelName]
            if (-not $process.HasExited) {
                Write-Log "[CLEANUP] Stopping tunnel: $tunnelName"
                $process.Kill()
            }
        } catch {
            Write-Log "[ERROR] Error stopping tunnel $tunnelName : $_"
        }
    }
    
    $timer.Stop()
})

# Initialize
Write-Log "[START] Windows IPsec Agent UI Started"
Write-Log "[INFO] Device ID: $Script:DeviceID"
Write-Log "[INFO] Server URL: $Script:ServerURL"
Refresh-TunnelList
Load-LocalVPNConfig
Register-Device
Sync-WithServer

# Show Form
[void]$form.ShowDialog()
