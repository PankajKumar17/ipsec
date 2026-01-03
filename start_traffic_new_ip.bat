@echo off
echo Starting traffic generator with new IPs...
echo.
echo Device 1 (This PC): 10.221.108.81
echo Device 2 (Target): 10.221.108.1
echo.
python generate_traffic.py --local-ip 10.221.108.81 --remote-ip 10.221.108.1 --remote-port 5500
