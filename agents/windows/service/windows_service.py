"""
Windows IPsec Agent Service

Windows service wrapper for the IPsec agent using pywin32.
"""

import os
import sys
import time
import logging

try:
    import win32serviceutil
    import win32service
    import win32event
    import servicemanager
    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False

from agents.windows.src.main import WindowsIPsecAgent

logger = logging.getLogger(__name__)


class IPsecAgentService:
    """
    Windows Service wrapper for IPsec Agent.
    
    Can be installed, started, stopped, and managed through the
    Windows Services console (services.msc).
    """
    
    _svc_name_ = "UnifiedIPsecAgent"
    _svc_display_name_ = "Unified IPsec Agent"
    _svc_description_ = "Cross-platform IPsec VPN management agent"
    
    def __init__(self):
        """Initialize service."""
        self.agent = None
        self.running = False
    
    def start(self):
        """Start the service."""
        logger.info("Starting IPsec Agent service")
        
        # Get config path from registry or use default
        config_path = self._get_config_path()
        
        # Create and start agent
        self.agent = WindowsIPsecAgent(config_path)
        self.running = True
        self.agent.start()
    
    def stop(self):
        """Stop the service."""
        logger.info("Stopping IPsec Agent service")
        self.running = False
        
        if self.agent:
            self.agent.stop()
    
    def _get_config_path(self) -> str:
        """Get configuration file path."""
        # Try to read from registry
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\UnifiedIPsec"
            )
            config_path, _ = winreg.QueryValueEx(key, "ConfigPath")
            winreg.CloseKey(key)
            return config_path
        except Exception:
            pass
        
        # Default path
        return os.path.join(
            os.environ.get('PROGRAMDATA', 'C:\\ProgramData'),
            'UnifiedIPsec',
            'config.yaml'
        )


if HAS_WIN32:
    class WindowsIPsecService(win32serviceutil.ServiceFramework):
        """
        Windows Service Framework implementation.
        """
        
        _svc_name_ = IPsecAgentService._svc_name_
        _svc_display_name_ = IPsecAgentService._svc_display_name_
        _svc_description_ = IPsecAgentService._svc_description_
        
        def __init__(self, args):
            """Initialize service framework."""
            win32serviceutil.ServiceFramework.__init__(self, args)
            self.stop_event = win32event.CreateEvent(None, 0, 0, None)
            self.service = IPsecAgentService()
        
        def SvcStop(self):
            """Handle service stop request."""
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
            win32event.SetEvent(self.stop_event)
            self.service.stop()
        
        def SvcDoRun(self):
            """Main service run method."""
            servicemanager.LogMsg(
                servicemanager.EVENTLOG_INFORMATION_TYPE,
                servicemanager.PYS_SERVICE_STARTED,
                (self._svc_name_, '')
            )
            
            self.service.start()
            
            # Wait for stop signal
            win32event.WaitForSingleObject(self.stop_event, win32event.INFINITE)
            
            servicemanager.LogMsg(
                servicemanager.EVENTLOG_INFORMATION_TYPE,
                servicemanager.PYS_SERVICE_STOPPED,
                (self._svc_name_, '')
            )


def install_service():
    """Install the Windows service."""
    if not HAS_WIN32:
        print("pywin32 is required for Windows service support")
        print("Install with: pip install pywin32")
        return False
    
    try:
        # Get the path to this script
        module_path = os.path.abspath(__file__)
        
        # Install the service
        win32serviceutil.InstallService(
            WindowsIPsecService._svc_name_,
            WindowsIPsecService._svc_name_,
            WindowsIPsecService._svc_display_name_,
            startType=win32service.SERVICE_AUTO_START,
            description=WindowsIPsecService._svc_description_
        )
        
        print(f"Service '{WindowsIPsecService._svc_display_name_}' installed successfully")
        return True
        
    except Exception as e:
        print(f"Failed to install service: {e}")
        return False


def uninstall_service():
    """Uninstall the Windows service."""
    if not HAS_WIN32:
        print("pywin32 is required for Windows service support")
        return False
    
    try:
        win32serviceutil.RemoveService(WindowsIPsecService._svc_name_)
        print(f"Service '{WindowsIPsecService._svc_display_name_}' removed successfully")
        return True
    except Exception as e:
        print(f"Failed to remove service: {e}")
        return False


def start_service():
    """Start the Windows service."""
    if not HAS_WIN32:
        print("pywin32 is required for Windows service support")
        return False
    
    try:
        win32serviceutil.StartService(WindowsIPsecService._svc_name_)
        print(f"Service '{WindowsIPsecService._svc_display_name_}' started")
        return True
    except Exception as e:
        print(f"Failed to start service: {e}")
        return False


def stop_service():
    """Stop the Windows service."""
    if not HAS_WIN32:
        print("pywin32 is required for Windows service support")
        return False
    
    try:
        win32serviceutil.StopService(WindowsIPsecService._svc_name_)
        print(f"Service '{WindowsIPsecService._svc_display_name_}' stopped")
        return True
    except Exception as e:
        print(f"Failed to stop service: {e}")
        return False


def main():
    """Service entry point."""
    if not HAS_WIN32:
        print("pywin32 is required for Windows service support")
        print("Running in console mode instead...")
        
        service = IPsecAgentService()
        service.start()
        
        try:
            while service.running:
                time.sleep(1)
        except KeyboardInterrupt:
            service.stop()
        return
    
    if len(sys.argv) == 1:
        # Running as a service
        servicemanager.Initialize()
        servicemanager.PrepareToHostSingle(WindowsIPsecService)
        servicemanager.StartServiceCtrlDispatcher()
    else:
        # Handle command line arguments
        if sys.argv[1] == 'install':
            install_service()
        elif sys.argv[1] == 'remove' or sys.argv[1] == 'uninstall':
            uninstall_service()
        elif sys.argv[1] == 'start':
            start_service()
        elif sys.argv[1] == 'stop':
            stop_service()
        elif sys.argv[1] == 'debug':
            # Run in debug/console mode
            service = IPsecAgentService()
            service.start()
            try:
                while service.running:
                    time.sleep(1)
            except KeyboardInterrupt:
                service.stop()
        else:
            # Let win32serviceutil handle other commands
            win32serviceutil.HandleCommandLine(WindowsIPsecService)


if __name__ == '__main__':
    main()
