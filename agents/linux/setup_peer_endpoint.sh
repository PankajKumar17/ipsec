#!/bin/bash
#
# Linux Peer Endpoint Setup Script
# Installs and manages the IPsec peer endpoint service
#

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_DIR="/opt/ipsec-agent/linux"
SERVICE_NAME="ipsec-peer-endpoint"
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

print_header() {
    echo -e "${GREEN}========================================${NC}"
    echo -e "${GREEN}$1${NC}"
    echo -e "${GREEN}========================================${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_info() {
    echo -e "${YELLOW}ℹ $1${NC}"
}

check_root() {
    if [[ $EUID -ne 0 ]]; then
        print_error "This script must be run as root (use sudo)"
        exit 1
    fi
}

install_service() {
    print_header "Installing IPsec Peer Endpoint Service"
    
    # Create installation directory
    print_info "Creating installation directory..."
    mkdir -p "$INSTALL_DIR/src"
    mkdir -p "$INSTALL_DIR/logs"
    
    # Copy files
    print_info "Copying files..."
    cp "$SCRIPT_DIR/src/peer_endpoint.py" "$INSTALL_DIR/src/"
    chmod +x "$INSTALL_DIR/src/peer_endpoint.py"
    
    # Install systemd service
    print_info "Installing systemd service..."
    cp "$SCRIPT_DIR/service/ipsec-peer-endpoint.service" "$SERVICE_FILE"
    
    # Reload systemd
    print_info "Reloading systemd daemon..."
    systemctl daemon-reload
    
    print_success "Installation complete!"
    print_info "To start the service, run: sudo systemctl start $SERVICE_NAME"
    print_info "To enable on boot, run: sudo systemctl enable $SERVICE_NAME"
}

uninstall_service() {
    print_header "Uninstalling IPsec Peer Endpoint Service"
    
    # Stop and disable service
    if systemctl is-active --quiet "$SERVICE_NAME"; then
        print_info "Stopping service..."
        systemctl stop "$SERVICE_NAME"
    fi
    
    if systemctl is-enabled --quiet "$SERVICE_NAME" 2>/dev/null; then
        print_info "Disabling service..."
        systemctl disable "$SERVICE_NAME"
    fi
    
    # Remove service file
    if [ -f "$SERVICE_FILE" ]; then
        print_info "Removing service file..."
        rm "$SERVICE_FILE"
        systemctl daemon-reload
    fi
    
    # Remove installation directory
    if [ -d "$INSTALL_DIR" ]; then
        print_info "Removing installation directory..."
        rm -rf "$INSTALL_DIR"
    fi
    
    print_success "Uninstallation complete!"
}

start_service() {
    print_header "Starting IPsec Peer Endpoint Service"
    systemctl start "$SERVICE_NAME"
    print_success "Service started"
    systemctl status "$SERVICE_NAME" --no-pager
}

stop_service() {
    print_header "Stopping IPsec Peer Endpoint Service"
    systemctl stop "$SERVICE_NAME"
    print_success "Service stopped"
}

restart_service() {
    print_header "Restarting IPsec Peer Endpoint Service"
    systemctl restart "$SERVICE_NAME"
    print_success "Service restarted"
    systemctl status "$SERVICE_NAME" --no-pager
}

status_service() {
    print_header "IPsec Peer Endpoint Service Status"
    systemctl status "$SERVICE_NAME" --no-pager
}

enable_service() {
    print_header "Enabling IPsec Peer Endpoint Service"
    systemctl enable "$SERVICE_NAME"
    print_success "Service enabled (will start on boot)"
}

disable_service() {
    print_header "Disabling IPsec Peer Endpoint Service"
    systemctl disable "$SERVICE_NAME"
    print_success "Service disabled"
}

show_logs() {
    print_header "IPsec Peer Endpoint Service Logs"
    journalctl -u "$SERVICE_NAME" -f
}

run_interactive() {
    print_header "Running Peer Endpoint Interactively"
    print_info "Press Ctrl+C to stop"
    echo ""
    
    cd "$SCRIPT_DIR"
    python3 src/peer_endpoint.py
}

show_help() {
    cat << EOF
Usage: $0 [COMMAND]

Commands:
    install         Install the peer endpoint service
    uninstall       Uninstall the peer endpoint service
    start           Start the service
    stop            Stop the service
    restart         Restart the service
    status          Show service status
    enable          Enable service to start on boot
    disable         Disable service from starting on boot
    logs            Show service logs (follow mode)
    run             Run peer endpoint interactively (for testing)
    help            Show this help message

Examples:
    sudo $0 install
    sudo $0 start
    sudo $0 status
    sudo $0 logs
    $0 run

EOF
}

# Main
case "${1:-}" in
    install)
        check_root
        install_service
        ;;
    uninstall)
        check_root
        uninstall_service
        ;;
    start)
        check_root
        start_service
        ;;
    stop)
        check_root
        stop_service
        ;;
    restart)
        check_root
        restart_service
        ;;
    status)
        status_service
        ;;
    enable)
        check_root
        enable_service
        ;;
    disable)
        check_root
        disable_service
        ;;
    logs)
        show_logs
        ;;
    run)
        run_interactive
        ;;
    help|--help|-h)
        show_help
        ;;
    *)
        print_error "Unknown command: ${1:-}"
        echo ""
        show_help
        exit 1
        ;;
esac
