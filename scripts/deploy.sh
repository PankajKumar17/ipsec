#!/usr/bin/env bash
#
# Deploy script for Unified IPsec Solution
#

set -e

# Configuration
INSTALL_DIR="/opt/unified-ipsec"
CONFIG_DIR="/etc/unified-ipsec"
LOG_DIR="/var/log/unified-ipsec"
SERVICE_USER="ipsec-agent"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running as root
check_root() {
    if [ "$EUID" -ne 0 ]; then
        log_error "Please run as root"
        exit 1
    fi
}

# Detect OS
detect_os() {
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        OS=$ID
        VERSION=$VERSION_ID
    else
        log_error "Cannot detect OS"
        exit 1
    fi
    
    log_info "Detected OS: $OS $VERSION"
}

# Install dependencies
install_dependencies() {
    log_info "Installing dependencies..."
    
    case $OS in
        ubuntu|debian)
            apt-get update
            apt-get install -y python3 python3-pip python3-venv \
                strongswan strongswan-swanctl libcharon-extra-plugins \
                openssl curl
            ;;
        centos|rhel|fedora)
            if [ "$OS" = "fedora" ]; then
                dnf install -y python3 python3-pip \
                    strongswan strongswan-swanctl \
                    openssl curl
            else
                yum install -y python3 python3-pip \
                    strongswan strongswan-swanctl \
                    openssl curl
            fi
            ;;
        *)
            log_error "Unsupported OS: $OS"
            exit 1
            ;;
    esac
}

# Create directories
create_directories() {
    log_info "Creating directories..."
    
    mkdir -p "$INSTALL_DIR"
    mkdir -p "$CONFIG_DIR/certs"
    mkdir -p "$LOG_DIR"
    
    # Set permissions
    chmod 750 "$CONFIG_DIR"
    chmod 750 "$CONFIG_DIR/certs"
}

# Install application
install_application() {
    log_info "Installing application..."
    
    # Copy application files
    cp -r . "$INSTALL_DIR/"
    
    # Create virtual environment
    python3 -m venv "$INSTALL_DIR/venv"
    
    # Install Python dependencies
    "$INSTALL_DIR/venv/bin/pip" install --upgrade pip
    "$INSTALL_DIR/venv/bin/pip" install -r "$INSTALL_DIR/requirements.txt"
    
    # Create symlinks
    ln -sf "$INSTALL_DIR/venv/bin/python" /usr/local/bin/ipsec-agent
    ln -sf "$INSTALL_DIR/cli/ipsec_cli.py" /usr/local/bin/ipsec-cli
    
    chmod +x /usr/local/bin/ipsec-agent
    chmod +x /usr/local/bin/ipsec-cli
}

# Install configuration
install_config() {
    log_info "Installing configuration..."
    
    if [ ! -f "$CONFIG_DIR/config.yaml" ]; then
        cp "$INSTALL_DIR/agents/linux/config/config.yaml" "$CONFIG_DIR/config.yaml"
        log_info "Created default configuration at $CONFIG_DIR/config.yaml"
        log_warn "Please edit the configuration before starting the service"
    else
        log_info "Configuration already exists, skipping"
    fi
}

# Install systemd service
install_service() {
    log_info "Installing systemd service..."
    
    cp "$INSTALL_DIR/agents/linux/service/ipsec-agent.service" /etc/systemd/system/
    
    # Update service file paths
    sed -i "s|/usr/local/bin/ipsec-agent|$INSTALL_DIR/venv/bin/python $INSTALL_DIR/agents/linux/src/main.py|g" \
        /etc/systemd/system/ipsec-agent.service
    
    systemctl daemon-reload
    systemctl enable ipsec-agent
    
    log_info "Service installed and enabled"
}

# Configure StrongSwan
configure_strongswan() {
    log_info "Configuring StrongSwan..."
    
    # Enable StrongSwan service
    systemctl enable strongswan
    
    # Create swanctl directories
    mkdir -p /etc/swanctl/conf.d
    mkdir -p /etc/swanctl/x509
    mkdir -p /etc/swanctl/x509ca
    mkdir -p /etc/swanctl/private
    
    log_info "StrongSwan configured"
}

# Main installation
main() {
    log_info "Starting Unified IPsec Agent installation..."
    
    check_root
    detect_os
    install_dependencies
    create_directories
    install_application
    install_config
    configure_strongswan
    install_service
    
    log_info "Installation complete!"
    log_info ""
    log_info "Next steps:"
    log_info "1. Edit configuration: $CONFIG_DIR/config.yaml"
    log_info "2. Add certificates to: $CONFIG_DIR/certs/"
    log_info "3. Start the service: systemctl start ipsec-agent"
    log_info ""
}

# Parse arguments
case "${1:-install}" in
    install)
        main
        ;;
    uninstall)
        log_info "Uninstalling..."
        systemctl stop ipsec-agent || true
        systemctl disable ipsec-agent || true
        rm -f /etc/systemd/system/ipsec-agent.service
        rm -rf "$INSTALL_DIR"
        rm -f /usr/local/bin/ipsec-agent
        rm -f /usr/local/bin/ipsec-cli
        systemctl daemon-reload
        log_info "Uninstallation complete"
        ;;
    *)
        echo "Usage: $0 {install|uninstall}"
        exit 1
        ;;
esac
