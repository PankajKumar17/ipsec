# Request Administrator elevation
if (-NOT ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole] "Administrator"))
{
    $arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`""
    Start-Process powershell -Verb runAs -ArgumentList $arguments
    exit
}

Write-Host "Running as Administrator..." -ForegroundColor Green
Write-Host ""

# Change to the correct directory
Set-Location "E:\navy\navy\unified-ipsec-solution\agents\windows\src"

# Run the Python script
python ipsec_wfp.py

Write-Host ""
Write-Host "Press any key to continue..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
