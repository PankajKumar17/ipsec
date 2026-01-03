#!/usr/bin/env bash
#
# Backup script for Unified IPsec Solution
# Creates backups of configurations, certificates, and database
#

set -e

# Configuration
BACKUP_DIR="${BACKUP_DIR:-/var/backups/ipsec}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_NAME="ipsec_backup_${TIMESTAMP}"

# Component paths
CONFIG_DIR="/etc/ipsec-agent"
CERT_DIR="/etc/ipsec-agent/certs"
DB_HOST="${DB_HOST:-localhost}"
DB_PORT="${DB_PORT:-5432}"
DB_NAME="${DB_NAME:-ipsec_manager}"
DB_USER="${DB_USER:-ipsec_user}"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() {
    echo -e "${GREEN}[INFO]${NC} $(date '+%Y-%m-%d %H:%M:%S') $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $(date '+%Y-%m-%d %H:%M:%S') $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $(date '+%Y-%m-%d %H:%M:%S') $1"
}

# Create backup directory
setup() {
    mkdir -p "$BACKUP_DIR/$BACKUP_NAME"
    log_info "Created backup directory: $BACKUP_DIR/$BACKUP_NAME"
}

# Backup configurations
backup_configs() {
    log_info "Backing up configurations..."
    
    local config_backup="$BACKUP_DIR/$BACKUP_NAME/configs"
    mkdir -p "$config_backup"
    
    # Agent configuration
    if [ -d "$CONFIG_DIR" ]; then
        cp -r "$CONFIG_DIR" "$config_backup/agent/"
        log_info "Agent configuration backed up"
    fi
    
    # StrongSwan configuration
    if [ -d "/etc/strongswan" ]; then
        cp -r /etc/strongswan "$config_backup/strongswan/"
        log_info "StrongSwan configuration backed up"
    fi
    
    # IPsec configuration (Libreswan)
    if [ -d "/etc/ipsec.d" ]; then
        cp -r /etc/ipsec.d "$config_backup/ipsec.d/"
        log_info "IPsec.d configuration backed up"
    fi
    
    if [ -f "/etc/ipsec.conf" ]; then
        cp /etc/ipsec.conf "$config_backup/"
        log_info "ipsec.conf backed up"
    fi
}

# Backup certificates
backup_certs() {
    log_info "Backing up certificates..."
    
    local cert_backup="$BACKUP_DIR/$BACKUP_NAME/certs"
    mkdir -p "$cert_backup"
    
    # Agent certificates
    if [ -d "$CERT_DIR" ]; then
        # Exclude private keys from regular backup
        find "$CERT_DIR" -name "*.crt" -o -name "*.pem" | while read -r cert; do
            cp "$cert" "$cert_backup/"
        done
        log_info "Agent certificates backed up"
    fi
    
    # StrongSwan certificates
    local strongswan_certs="/etc/strongswan/ipsec.d"
    if [ -d "$strongswan_certs" ]; then
        mkdir -p "$cert_backup/strongswan"
        cp -r "$strongswan_certs/cacerts" "$cert_backup/strongswan/" 2>/dev/null || true
        cp -r "$strongswan_certs/certs" "$cert_backup/strongswan/" 2>/dev/null || true
        log_info "StrongSwan certificates backed up"
    fi
}

# Backup private keys (encrypted)
backup_private_keys() {
    log_info "Backing up private keys (encrypted)..."
    
    local key_backup="$BACKUP_DIR/$BACKUP_NAME/keys"
    mkdir -p "$key_backup"
    
    # Get encryption password
    if [ -z "$BACKUP_ENCRYPTION_KEY" ]; then
        log_error "BACKUP_ENCRYPTION_KEY not set, skipping private key backup"
        return 1
    fi
    
    # Backup agent private keys
    if [ -d "$CERT_DIR" ]; then
        tar -czf - "$CERT_DIR"/*.key 2>/dev/null | \
            openssl enc -aes-256-cbc -salt -pbkdf2 \
                -pass env:BACKUP_ENCRYPTION_KEY \
                -out "$key_backup/agent_keys.tar.gz.enc" || true
    fi
    
    # Backup StrongSwan private keys
    local strongswan_keys="/etc/strongswan/ipsec.d/private"
    if [ -d "$strongswan_keys" ]; then
        tar -czf - "$strongswan_keys" 2>/dev/null | \
            openssl enc -aes-256-cbc -salt -pbkdf2 \
                -pass env:BACKUP_ENCRYPTION_KEY \
                -out "$key_backup/strongswan_keys.tar.gz.enc" || true
    fi
    
    log_info "Private keys backed up (encrypted)"
}

# Backup database
backup_database() {
    log_info "Backing up database..."
    
    local db_backup="$BACKUP_DIR/$BACKUP_NAME/database"
    mkdir -p "$db_backup"
    
    if command -v pg_dump &> /dev/null; then
        PGPASSWORD="${DB_PASSWORD}" pg_dump \
            -h "$DB_HOST" \
            -p "$DB_PORT" \
            -U "$DB_USER" \
            -d "$DB_NAME" \
            -F c \
            -f "$db_backup/${DB_NAME}.dump"
        
        log_info "Database backed up: $db_backup/${DB_NAME}.dump"
    else
        log_warn "pg_dump not found, skipping database backup"
    fi
}

# Backup tunnel state
backup_state() {
    log_info "Backing up tunnel state..."
    
    local state_backup="$BACKUP_DIR/$BACKUP_NAME/state"
    mkdir -p "$state_backup"
    
    # Current IPsec status
    if command -v ipsec &> /dev/null; then
        ipsec statusall > "$state_backup/ipsec_status.txt" 2>&1 || true
    fi
    
    # XFRM state
    if command -v ip &> /dev/null; then
        ip xfrm state > "$state_backup/xfrm_state.txt" 2>&1 || true
        ip xfrm policy > "$state_backup/xfrm_policy.txt" 2>&1 || true
    fi
    
    # Network interfaces
    ip addr > "$state_backup/interfaces.txt" 2>&1 || true
    ip route > "$state_backup/routes.txt" 2>&1 || true
    
    log_info "State information backed up"
}

# Create backup archive
create_archive() {
    log_info "Creating backup archive..."
    
    cd "$BACKUP_DIR"
    tar -czf "${BACKUP_NAME}.tar.gz" "$BACKUP_NAME"
    rm -rf "$BACKUP_NAME"
    
    # Calculate checksum
    sha256sum "${BACKUP_NAME}.tar.gz" > "${BACKUP_NAME}.tar.gz.sha256"
    
    log_info "Backup archive created: $BACKUP_DIR/${BACKUP_NAME}.tar.gz"
}

# Clean old backups
cleanup_old() {
    log_info "Cleaning backups older than $RETENTION_DAYS days..."
    
    find "$BACKUP_DIR" -name "ipsec_backup_*.tar.gz" -mtime "+$RETENTION_DAYS" -delete
    find "$BACKUP_DIR" -name "ipsec_backup_*.tar.gz.sha256" -mtime "+$RETENTION_DAYS" -delete
    
    log_info "Old backups cleaned up"
}

# Restore from backup
restore() {
    local backup_file="$1"
    
    if [ -z "$backup_file" ]; then
        log_error "Backup file not specified"
        echo "Usage: $0 restore <backup_file.tar.gz>"
        exit 1
    fi
    
    if [ ! -f "$backup_file" ]; then
        log_error "Backup file not found: $backup_file"
        exit 1
    fi
    
    log_info "Restoring from backup: $backup_file"
    
    # Verify checksum
    if [ -f "${backup_file}.sha256" ]; then
        sha256sum -c "${backup_file}.sha256" || {
            log_error "Checksum verification failed"
            exit 1
        }
    fi
    
    # Extract backup
    local restore_dir="/tmp/ipsec_restore_$$"
    mkdir -p "$restore_dir"
    tar -xzf "$backup_file" -C "$restore_dir"
    
    local backup_content
    backup_content=$(ls "$restore_dir")
    
    # Restore configurations
    if [ -d "$restore_dir/$backup_content/configs/agent" ]; then
        log_info "Restoring agent configuration..."
        cp -r "$restore_dir/$backup_content/configs/agent/"* "$CONFIG_DIR/" 2>/dev/null || true
    fi
    
    if [ -d "$restore_dir/$backup_content/configs/strongswan" ]; then
        log_info "Restoring StrongSwan configuration..."
        cp -r "$restore_dir/$backup_content/configs/strongswan/"* /etc/strongswan/ 2>/dev/null || true
    fi
    
    # Restore certificates
    if [ -d "$restore_dir/$backup_content/certs" ]; then
        log_info "Restoring certificates..."
        cp -r "$restore_dir/$backup_content/certs/"*.crt "$CERT_DIR/" 2>/dev/null || true
        cp -r "$restore_dir/$backup_content/certs/"*.pem "$CERT_DIR/" 2>/dev/null || true
    fi
    
    # Cleanup
    rm -rf "$restore_dir"
    
    log_info "Restore completed"
    log_warn "You may need to restart services manually"
}

# Restore database
restore_database() {
    local dump_file="$1"
    
    if [ -z "$dump_file" ]; then
        log_error "Database dump file not specified"
        exit 1
    fi
    
    log_info "Restoring database from: $dump_file"
    
    PGPASSWORD="${DB_PASSWORD}" pg_restore \
        -h "$DB_HOST" \
        -p "$DB_PORT" \
        -U "$DB_USER" \
        -d "$DB_NAME" \
        -c \
        "$dump_file"
    
    log_info "Database restored"
}

# List available backups
list_backups() {
    log_info "Available backups in $BACKUP_DIR:"
    
    if [ -d "$BACKUP_DIR" ]; then
        ls -la "$BACKUP_DIR"/*.tar.gz 2>/dev/null || echo "No backups found"
    else
        echo "Backup directory does not exist"
    fi
}

# Full backup
full_backup() {
    log_info "Starting full backup..."
    
    setup
    backup_configs
    backup_certs
    backup_private_keys
    backup_database
    backup_state
    create_archive
    cleanup_old
    
    log_info "Full backup completed: $BACKUP_DIR/${BACKUP_NAME}.tar.gz"
}

# Show usage
usage() {
    cat << EOF
IPsec Solution Backup Script

Usage: $0 <command> [options]

Commands:
    full            Create full backup (default)
    configs         Backup configurations only
    certs           Backup certificates only
    database        Backup database only
    state           Backup current state
    restore         Restore from backup
    restore-db      Restore database from dump
    list            List available backups
    cleanup         Clean old backups

Environment Variables:
    BACKUP_DIR              Backup directory (default: /var/backups/ipsec)
    RETENTION_DAYS          Days to keep backups (default: 30)
    BACKUP_ENCRYPTION_KEY   Key for encrypting private keys
    DB_HOST                 Database host (default: localhost)
    DB_PORT                 Database port (default: 5432)
    DB_NAME                 Database name (default: ipsec_manager)
    DB_USER                 Database user (default: ipsec_user)
    DB_PASSWORD             Database password

Examples:
    $0 full
    $0 restore /var/backups/ipsec/ipsec_backup_20240101_120000.tar.gz
    BACKUP_ENCRYPTION_KEY=secret $0 full

EOF
}

# Parse arguments
case "${1:-full}" in
    full)
        full_backup
        ;;
    configs)
        setup
        backup_configs
        create_archive
        ;;
    certs)
        setup
        backup_certs
        backup_private_keys
        create_archive
        ;;
    database)
        setup
        backup_database
        create_archive
        ;;
    state)
        setup
        backup_state
        create_archive
        ;;
    restore)
        restore "$2"
        ;;
    restore-db)
        restore_database "$2"
        ;;
    list)
        list_backups
        ;;
    cleanup)
        cleanup_old
        ;;
    -h|--help|help)
        usage
        ;;
    *)
        log_error "Unknown command: $1"
        usage
        exit 1
        ;;
esac
