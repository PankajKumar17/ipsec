"""
Agent Utilities Module

Common utility functions for IPsec agents.
"""

import os
import sys
import uuid
import socket
import platform
import hashlib
import subprocess
import re
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime


def get_platform() -> str:
    """
    Get the current platform.
    
    Returns:
        Platform name: 'windows', 'linux', or 'darwin'
    """
    return sys.platform


def is_windows() -> bool:
    """Check if running on Windows."""
    return sys.platform == 'win32'


def is_linux() -> bool:
    """Check if running on Linux."""
    return sys.platform.startswith('linux')


def is_macos() -> bool:
    """Check if running on macOS."""
    return sys.platform == 'darwin'


def get_hostname() -> str:
    """Get the system hostname."""
    return socket.gethostname()


def get_fqdn() -> str:
    """Get the fully qualified domain name."""
    return socket.getfqdn()


def get_os_info() -> Dict[str, str]:
    """
    Get operating system information.
    
    Returns:
        Dictionary with OS details
    """
    info = {
        'system': platform.system(),
        'release': platform.release(),
        'version': platform.version(),
        'machine': platform.machine(),
        'processor': platform.processor()
    }
    
    if is_windows():
        info['edition'] = platform.win32_edition() if hasattr(platform, 'win32_edition') else 'Unknown'
    elif is_linux():
        try:
            with open('/etc/os-release', 'r') as f:
                for line in f:
                    if line.startswith('PRETTY_NAME='):
                        info['distribution'] = line.split('=')[1].strip().strip('"')
                        break
        except FileNotFoundError:
            info['distribution'] = 'Unknown'
    elif is_macos():
        info['version'] = platform.mac_ver()[0]
    
    return info


def get_ip_addresses() -> List[str]:
    """
    Get all IP addresses of the system.
    
    Returns:
        List of IP addresses
    """
    addresses = []
    
    try:
        # Get hostname-based IP
        hostname = socket.gethostname()
        addresses.extend(socket.gethostbyname_ex(hostname)[2])
    except socket.gaierror:
        pass
    
    # Try to get more addresses using different methods
    if is_linux() or is_macos():
        try:
            result = subprocess.run(
                ['ip', 'addr'] if is_linux() else ['ifconfig'],
                capture_output=True,
                text=True
            )
            # Parse output for IPv4 addresses
            for line in result.stdout.split('\n'):
                match = re.search(r'inet\s+(\d+\.\d+\.\d+\.\d+)', line)
                if match:
                    ip = match.group(1)
                    if ip not in addresses and not ip.startswith('127.'):
                        addresses.append(ip)
        except Exception:
            pass
    elif is_windows():
        try:
            result = subprocess.run(
                ['ipconfig'],
                capture_output=True,
                text=True
            )
            for line in result.stdout.split('\n'):
                match = re.search(r'IPv4.*?:\s*(\d+\.\d+\.\d+\.\d+)', line)
                if match:
                    ip = match.group(1)
                    if ip not in addresses and not ip.startswith('127.'):
                        addresses.append(ip)
        except Exception:
            pass
    
    return addresses


def get_mac_addresses() -> List[str]:
    """
    Get all MAC addresses of the system.
    
    Returns:
        List of MAC addresses
    """
    mac_addresses = []
    
    if is_linux():
        try:
            for interface in os.listdir('/sys/class/net/'):
                mac_path = f'/sys/class/net/{interface}/address'
                if os.path.exists(mac_path):
                    with open(mac_path, 'r') as f:
                        mac = f.read().strip()
                        if mac and mac != '00:00:00:00:00:00':
                            mac_addresses.append(mac)
        except Exception:
            pass
    elif is_macos():
        try:
            result = subprocess.run(
                ['ifconfig'],
                capture_output=True,
                text=True
            )
            for line in result.stdout.split('\n'):
                match = re.search(r'ether\s+([0-9a-fA-F:]{17})', line)
                if match:
                    mac_addresses.append(match.group(1))
        except Exception:
            pass
    elif is_windows():
        try:
            result = subprocess.run(
                ['getmac', '/v', '/fo', 'csv'],
                capture_output=True,
                text=True
            )
            for line in result.stdout.split('\n'):
                match = re.search(r'([0-9A-Fa-f]{2}[:-]){5}([0-9A-Fa-f]{2})', line)
                if match:
                    mac_addresses.append(match.group(0))
        except Exception:
            pass
    
    return mac_addresses


def generate_device_id() -> str:
    """
    Generate a unique device identifier.
    
    Returns:
        UUID string
    """
    # Try to generate a deterministic ID based on hardware
    hardware_info = f"{get_hostname()}-{platform.machine()}"
    mac_addresses = get_mac_addresses()
    
    if mac_addresses:
        hardware_info += f"-{mac_addresses[0]}"
    
    # Generate UUID based on hardware info
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, hardware_info))


def run_command(
    command: List[str],
    timeout: int = 60,
    check: bool = True,
    capture_output: bool = True
) -> subprocess.CompletedProcess:
    """
    Run a shell command.
    
    Args:
        command: Command and arguments as list
        timeout: Timeout in seconds
        check: Raise exception on non-zero exit
        capture_output: Capture stdout and stderr
    
    Returns:
        CompletedProcess instance
    """
    return subprocess.run(
        command,
        timeout=timeout,
        check=check,
        capture_output=capture_output,
        text=True
    )


def run_command_elevated(
    command: List[str],
    timeout: int = 60
) -> subprocess.CompletedProcess:
    """
    Run a command with elevated privileges.
    
    Args:
        command: Command and arguments
        timeout: Timeout in seconds
    
    Returns:
        CompletedProcess instance
    """
    if is_windows():
        # Use PowerShell to run elevated
        ps_command = f'Start-Process -FilePath "{command[0]}" -ArgumentList "{" ".join(command[1:])}" -Verb RunAs -Wait'
        return run_command(['powershell', '-Command', ps_command], timeout=timeout)
    else:
        # Use sudo on Unix
        return run_command(['sudo'] + command, timeout=timeout)


def is_admin() -> bool:
    """
    Check if running with administrator/root privileges.
    
    Returns:
        True if running as admin/root
    """
    try:
        if is_windows():
            import ctypes
            return ctypes.windll.shell32.IsUserAnAdmin() != 0
        else:
            return os.geteuid() == 0
    except Exception:
        return False


def validate_ip_address(ip: str) -> bool:
    """
    Validate an IP address.
    
    Args:
        ip: IP address string
    
    Returns:
        True if valid
    """
    try:
        socket.inet_pton(socket.AF_INET, ip)
        return True
    except socket.error:
        try:
            socket.inet_pton(socket.AF_INET6, ip)
            return True
        except socket.error:
            return False


def validate_cidr(cidr: str) -> bool:
    """
    Validate a CIDR notation string.
    
    Args:
        cidr: CIDR string (e.g., '192.168.1.0/24')
    
    Returns:
        True if valid
    """
    try:
        parts = cidr.split('/')
        if len(parts) != 2:
            return False
        
        ip = parts[0]
        prefix = int(parts[1])
        
        if not validate_ip_address(ip):
            return False
        
        # Check prefix length
        if ':' in ip:  # IPv6
            return 0 <= prefix <= 128
        else:  # IPv4
            return 0 <= prefix <= 32
            
    except (ValueError, IndexError):
        return False


def calculate_checksum(data: bytes) -> str:
    """
    Calculate SHA256 checksum of data.
    
    Args:
        data: Binary data
    
    Returns:
        Hexadecimal checksum string
    """
    return hashlib.sha256(data).hexdigest()


def file_checksum(filepath: str) -> str:
    """
    Calculate SHA256 checksum of a file.
    
    Args:
        filepath: Path to file
    
    Returns:
        Hexadecimal checksum string
    """
    sha256 = hashlib.sha256()
    with open(filepath, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            sha256.update(chunk)
    return sha256.hexdigest()


def ensure_directory(path: str) -> str:
    """
    Ensure a directory exists.
    
    Args:
        path: Directory path
    
    Returns:
        Absolute path to directory
    """
    abs_path = os.path.abspath(path)
    os.makedirs(abs_path, exist_ok=True)
    return abs_path


def safe_write_file(filepath: str, content: str, mode: int = 0o600) -> bool:
    """
    Safely write content to a file with proper permissions.
    
    Args:
        filepath: Path to file
        content: Content to write
        mode: File permissions
    
    Returns:
        True if successful
    """
    try:
        # Ensure directory exists
        ensure_directory(os.path.dirname(filepath))
        
        # Write to temp file first
        temp_path = f"{filepath}.tmp"
        with open(temp_path, 'w') as f:
            f.write(content)
        
        # Set permissions
        if not is_windows():
            os.chmod(temp_path, mode)
        
        # Atomic rename
        os.replace(temp_path, filepath)
        return True
        
    except Exception:
        return False


def parse_time_duration(duration: str) -> int:
    """
    Parse a time duration string to seconds.
    
    Args:
        duration: Duration string (e.g., '1h', '30m', '1d')
    
    Returns:
        Duration in seconds
    """
    units = {
        's': 1,
        'm': 60,
        'h': 3600,
        'd': 86400,
        'w': 604800
    }
    
    match = re.match(r'^(\d+)([smhdw])?$', duration.lower())
    if match:
        value = int(match.group(1))
        unit = match.group(2) or 's'
        return value * units.get(unit, 1)
    
    return int(duration)


def format_bytes(bytes_value: int) -> str:
    """
    Format bytes to human-readable string.
    
    Args:
        bytes_value: Number of bytes
    
    Returns:
        Human-readable string (e.g., '1.5 MB')
    """
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if abs(bytes_value) < 1024:
            return f"{bytes_value:.1f} {unit}"
        bytes_value /= 1024
    return f"{bytes_value:.1f} PB"


def format_duration(seconds: int) -> str:
    """
    Format seconds to human-readable duration.
    
    Args:
        seconds: Number of seconds
    
    Returns:
        Human-readable duration (e.g., '2h 30m')
    """
    if seconds < 60:
        return f"{seconds}s"
    elif seconds < 3600:
        return f"{seconds // 60}m {seconds % 60}s"
    elif seconds < 86400:
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        return f"{hours}h {minutes}m"
    else:
        days = seconds // 86400
        hours = (seconds % 86400) // 3600
        return f"{days}d {hours}h"


def get_system_resources() -> Dict[str, float]:
    """
    Get current system resource usage.
    
    Returns:
        Dictionary with cpu, memory, disk usage percentages
    """
    resources = {
        'cpu': 0.0,
        'memory': 0.0,
        'disk': 0.0
    }
    
    try:
        # Try using psutil if available
        import psutil
        resources['cpu'] = psutil.cpu_percent(interval=0.1)
        resources['memory'] = psutil.virtual_memory().percent
        resources['disk'] = psutil.disk_usage('/').percent
    except ImportError:
        # Fallback for basic info
        if is_linux():
            try:
                # CPU from /proc/stat
                with open('/proc/stat', 'r') as f:
                    line = f.readline()
                    values = [int(x) for x in line.split()[1:]]
                    idle = values[3]
                    total = sum(values)
                    resources['cpu'] = (1 - idle / total) * 100 if total > 0 else 0
                
                # Memory from /proc/meminfo
                with open('/proc/meminfo', 'r') as f:
                    meminfo = {}
                    for line in f:
                        parts = line.split(':')
                        if len(parts) == 2:
                            key = parts[0].strip()
                            value = int(parts[1].strip().split()[0])
                            meminfo[key] = value
                    
                    total = meminfo.get('MemTotal', 1)
                    available = meminfo.get('MemAvailable', 0)
                    resources['memory'] = (1 - available / total) * 100
                
                # Disk usage
                statvfs = os.statvfs('/')
                total = statvfs.f_blocks * statvfs.f_frsize
                free = statvfs.f_bfree * statvfs.f_frsize
                resources['disk'] = (1 - free / total) * 100 if total > 0 else 0
                
            except Exception:
                pass
    
    return resources


def retry_with_backoff(
    func,
    max_retries: int = 3,
    initial_delay: float = 1.0,
    backoff_factor: float = 2.0,
    exceptions: Tuple = (Exception,)
):
    """
    Retry a function with exponential backoff.
    
    Args:
        func: Function to call
        max_retries: Maximum number of retries
        initial_delay: Initial delay in seconds
        backoff_factor: Multiplier for delay
        exceptions: Tuple of exceptions to catch
    
    Returns:
        Function result
    """
    import time
    
    delay = initial_delay
    last_exception = None
    
    for attempt in range(max_retries + 1):
        try:
            return func()
        except exceptions as e:
            last_exception = e
            if attempt < max_retries:
                time.sleep(delay)
                delay *= backoff_factor
    
    raise last_exception


class Singleton(type):
    """
    Singleton metaclass.
    """
    _instances = {}
    
    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]
