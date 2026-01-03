#!/usr/bin/env bash
#
# Health check script for Unified IPsec Solution
# Checks system health, tunnel status, and connectivity
#

set -e

# Configuration
CHECK_TIMEOUT="${CHECK_TIMEOUT:-5}"
API_URL="${API_URL:-http://localhost:5000}"
NAGIOS_OUTPUT="${NAGIOS_OUTPUT:-false}"

# Exit codes (Nagios compatible)
OK=0
WARNING=1
CRITICAL=2
UNKNOWN=3

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Results
declare -a WARNINGS
declare -a CRITICALS
declare -a OKS

log_ok() {
    OKS+=("$1")
    echo -e "${GREEN}[OK]${NC} $1"
}

log_warn() {
    WARNINGS+=("$1")
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_crit() {
    CRITICALS+=("$1")
    echo -e "${RED}[CRIT]${NC} $1"
}

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

# Check if service is running
check_service() {
    local service_name="$1"
    
    if systemctl is-active --quiet "$service_name" 2>/dev/null; then
        log_ok "Service $service_name is running"
        return 0
    else
        log_crit "Service $service_name is not running"
        return 1
    fi
}

# Check IPsec daemon
check_ipsec_daemon() {
    log_info "Checking IPsec daemon..."
    
    if command -v ipsec &> /dev/null; then
        if ipsec status &>/dev/null; then
            log_ok "IPsec daemon is running"
            return 0
        else
            log_crit "IPsec daemon is not responding"
            return 1
        fi
    fi
    
    # Check StrongSwan
    if pgrep -x "charon" &>/dev/null; then
        log_ok "StrongSwan charon daemon is running"
        return 0
    fi
    
    log_crit "No IPsec daemon found"
    return 1
}

# Check tunnel status
check_tunnels() {
    log_info "Checking tunnel status..."
    
    local total_tunnels=0
    local active_tunnels=0
    local failed_tunnels=0
    
    if command -v ipsec &> /dev/null; then
        while IFS= read -r line; do
            ((total_tunnels++))
            if echo "$line" | grep -q "ESTABLISHED"; then
                ((active_tunnels++))
            else
                ((failed_tunnels++))
            fi
        done < <(ipsec statusall 2>/dev/null | grep "ESTABLISHED\|CONNECTING\|CREATED" || true)
    fi
    
    if [ "$total_tunnels" -eq 0 ]; then
        log_warn "No tunnels configured"
        return 1
    elif [ "$failed_tunnels" -gt 0 ]; then
        log_warn "$failed_tunnels/$total_tunnels tunnels not established"
        return 1
    else
        log_ok "All $total_tunnels tunnels established"
        return 0
    fi
}

# Check XFRM state
check_xfrm() {
    log_info "Checking XFRM state..."
    
    local sa_count
    sa_count=$(ip xfrm state list 2>/dev/null | grep -c "proto" || echo "0")
    
    if [ "$sa_count" -gt 0 ]; then
        log_ok "XFRM: $sa_count Security Associations active"
        return 0
    else
        log_warn "No XFRM Security Associations found"
        return 1
    fi
}

# Check API server
check_api() {
    log_info "Checking API server..."
    
    local http_code
    http_code=$(curl -s -o /dev/null -w "%{http_code}" \
        --connect-timeout "$CHECK_TIMEOUT" \
        "$API_URL/api/health" 2>/dev/null || echo "000")
    
    case "$http_code" in
        200)
            log_ok "API server is healthy"
            return 0
            ;;
        401|403)
            log_ok "API server is responding (auth required)"
            return 0
            ;;
        000)
            log_crit "API server is not reachable"
            return 1
            ;;
        *)
            log_warn "API server returned HTTP $http_code"
            return 1
            ;;
    esac
}

# Check database connectivity
check_database() {
    log_info "Checking database connectivity..."
    
    local db_host="${DB_HOST:-localhost}"
    local db_port="${DB_PORT:-5432}"
    
    if timeout "$CHECK_TIMEOUT" bash -c "echo > /dev/tcp/$db_host/$db_port" 2>/dev/null; then
        log_ok "Database is reachable at $db_host:$db_port"
        return 0
    else
        log_crit "Database is not reachable at $db_host:$db_port"
        return 1
    fi
}

# Check disk space
check_disk_space() {
    log_info "Checking disk space..."
    
    local threshold="${DISK_THRESHOLD:-80}"
    local critical_threshold="${DISK_CRITICAL:-95}"
    
    while read -r line; do
        local usage
        local mount
        usage=$(echo "$line" | awk '{print $5}' | tr -d '%')
        mount=$(echo "$line" | awk '{print $6}')
        
        if [ "$usage" -ge "$critical_threshold" ]; then
            log_crit "Disk $mount is ${usage}% full (critical)"
        elif [ "$usage" -ge "$threshold" ]; then
            log_warn "Disk $mount is ${usage}% full"
        fi
    done < <(df -h | grep -E "^/dev" | grep -vE "loop|tmpfs")
    
    if [ ${#CRITICALS[@]} -eq 0 ] && [ ${#WARNINGS[@]} -eq 0 ]; then
        log_ok "Disk space is within limits"
    fi
    
    return 0
}

# Check memory
check_memory() {
    log_info "Checking memory usage..."
    
    local mem_info
    mem_info=$(free -m | grep "Mem:")
    local total
    local used
    local percentage
    
    total=$(echo "$mem_info" | awk '{print $2}')
    used=$(echo "$mem_info" | awk '{print $3}')
    percentage=$((used * 100 / total))
    
    if [ "$percentage" -ge 95 ]; then
        log_crit "Memory usage is ${percentage}% (${used}MB/${total}MB)"
        return 1
    elif [ "$percentage" -ge 85 ]; then
        log_warn "Memory usage is ${percentage}% (${used}MB/${total}MB)"
        return 1
    else
        log_ok "Memory usage is ${percentage}% (${used}MB/${total}MB)"
        return 0
    fi
}

# Check certificate expiry
check_certificates() {
    log_info "Checking certificate expiry..."
    
    local cert_dir="${CERT_DIR:-/etc/ipsec-agent/certs}"
    local warning_days="${CERT_WARNING_DAYS:-30}"
    local critical_days="${CERT_CRITICAL_DAYS:-7}"
    
    local warning_seconds=$((warning_days * 86400))
    local critical_seconds=$((critical_days * 86400))
    local now
    now=$(date +%s)
    
    if [ ! -d "$cert_dir" ]; then
        log_warn "Certificate directory $cert_dir not found"
        return 1
    fi
    
    local cert_count=0
    local expiring_count=0
    
    for cert in "$cert_dir"/*.crt "$cert_dir"/*.pem; do
        [ -f "$cert" ] || continue
        ((cert_count++))
        
        local expiry
        expiry=$(openssl x509 -enddate -noout -in "$cert" 2>/dev/null | cut -d= -f2)
        local expiry_epoch
        expiry_epoch=$(date -d "$expiry" +%s 2>/dev/null || echo "0")
        
        if [ "$expiry_epoch" -eq 0 ]; then
            continue
        fi
        
        local seconds_left=$((expiry_epoch - now))
        local days_left=$((seconds_left / 86400))
        
        local cert_name
        cert_name=$(basename "$cert")
        
        if [ "$seconds_left" -le 0 ]; then
            log_crit "Certificate $cert_name has EXPIRED"
            ((expiring_count++))
        elif [ "$seconds_left" -le "$critical_seconds" ]; then
            log_crit "Certificate $cert_name expires in $days_left days"
            ((expiring_count++))
        elif [ "$seconds_left" -le "$warning_seconds" ]; then
            log_warn "Certificate $cert_name expires in $days_left days"
            ((expiring_count++))
        fi
    done
    
    if [ "$cert_count" -eq 0 ]; then
        log_warn "No certificates found in $cert_dir"
        return 1
    elif [ "$expiring_count" -eq 0 ]; then
        log_ok "All $cert_count certificates are valid"
        return 0
    fi
    
    return 1
}

# Check network connectivity to peers
check_peer_connectivity() {
    log_info "Checking peer connectivity..."
    
    local peers_file="${PEERS_FILE:-/etc/ipsec-agent/peers.txt}"
    
    if [ ! -f "$peers_file" ]; then
        log_info "No peers file found at $peers_file"
        return 0
    fi
    
    local reachable=0
    local unreachable=0
    
    while read -r peer; do
        [ -z "$peer" ] && continue
        [[ "$peer" == \#* ]] && continue
        
        if ping -c 1 -W "$CHECK_TIMEOUT" "$peer" &>/dev/null; then
            ((reachable++))
        else
            log_warn "Peer $peer is unreachable"
            ((unreachable++))
        fi
    done < "$peers_file"
    
    if [ "$unreachable" -gt 0 ]; then
        log_warn "$unreachable peers unreachable"
        return 1
    elif [ "$reachable" -gt 0 ]; then
        log_ok "All $reachable peers reachable"
        return 0
    fi
    
    return 0
}

# Check log errors
check_logs() {
    log_info "Checking recent log errors..."
    
    local error_count=0
    local log_file="/var/log/ipsec-agent/agent.log"
    
    if [ -f "$log_file" ]; then
        # Check for errors in last hour
        local one_hour_ago
        one_hour_ago=$(date -d '1 hour ago' '+%Y-%m-%d %H:%M:%S' 2>/dev/null || date -v-1H '+%Y-%m-%d %H:%M:%S')
        
        error_count=$(grep -c "ERROR\|CRITICAL" "$log_file" 2>/dev/null | tail -1 || echo "0")
    fi
    
    if [ "$error_count" -gt 10 ]; then
        log_warn "$error_count errors in recent logs"
        return 1
    else
        log_ok "Log errors within acceptable limits"
        return 0
    fi
}

# Generate summary
generate_summary() {
    echo ""
    echo "=============================="
    echo "       HEALTH CHECK SUMMARY"
    echo "=============================="
    echo ""
    echo -e "OK:       ${GREEN}${#OKS[@]}${NC}"
    echo -e "Warnings: ${YELLOW}${#WARNINGS[@]}${NC}"
    echo -e "Critical: ${RED}${#CRITICALS[@]}${NC}"
    echo ""
    
    local exit_code=$OK
    
    if [ ${#CRITICALS[@]} -gt 0 ]; then
        exit_code=$CRITICAL
        echo -e "${RED}Critical issues:${NC}"
        for msg in "${CRITICALS[@]}"; do
            echo "  - $msg"
        done
        echo ""
    fi
    
    if [ ${#WARNINGS[@]} -gt 0 ]; then
        [ $exit_code -eq $OK ] && exit_code=$WARNING
        echo -e "${YELLOW}Warnings:${NC}"
        for msg in "${WARNINGS[@]}"; do
            echo "  - $msg"
        done
        echo ""
    fi
    
    return $exit_code
}

# Nagios-compatible output
nagios_output() {
    local status="OK"
    local exit_code=$OK
    local output=""
    
    if [ ${#CRITICALS[@]} -gt 0 ]; then
        status="CRITICAL"
        exit_code=$CRITICAL
        output="${CRITICALS[*]}"
    elif [ ${#WARNINGS[@]} -gt 0 ]; then
        status="WARNING"
        exit_code=$WARNING
        output="${WARNINGS[*]}"
    else
        output="All ${#OKS[@]} checks passed"
    fi
    
    echo "IPSEC $status - $output | ok=${#OKS[@]} warn=${#WARNINGS[@]} crit=${#CRITICALS[@]}"
    exit $exit_code
}

# Run all checks
run_all_checks() {
    echo "=============================="
    echo "   IPsec Health Check"
    echo "   $(date)"
    echo "=============================="
    echo ""
    
    check_ipsec_daemon
    check_tunnels
    check_xfrm
    check_api
    check_database
    check_disk_space
    check_memory
    check_certificates
    check_peer_connectivity
    check_logs
    
    if [ "$NAGIOS_OUTPUT" = "true" ]; then
        nagios_output
    else
        generate_summary
    fi
}

# Show usage
usage() {
    cat << EOF
IPsec Health Check Script

Usage: $0 [command] [options]

Commands:
    all         Run all health checks (default)
    ipsec       Check IPsec daemon
    tunnels     Check tunnel status
    api         Check API server
    database    Check database connectivity
    disk        Check disk space
    memory      Check memory usage
    certs       Check certificate expiry
    peers       Check peer connectivity
    logs        Check log errors

Options:
    --nagios    Output in Nagios-compatible format
    --timeout   Set check timeout in seconds (default: 5)

Environment Variables:
    API_URL             API server URL
    DB_HOST             Database host
    DB_PORT             Database port
    CERT_DIR            Certificate directory
    DISK_THRESHOLD      Disk warning threshold (%)
    CERT_WARNING_DAYS   Certificate warning days
    PEERS_FILE          File containing peer IPs

Examples:
    $0                      # Run all checks
    $0 tunnels              # Check tunnels only
    $0 --nagios all         # Nagios-compatible output

EOF
}

# Parse arguments
while [[ $# -gt 0 ]]; do
    case "$1" in
        --nagios)
            NAGIOS_OUTPUT="true"
            shift
            ;;
        --timeout)
            CHECK_TIMEOUT="$2"
            shift 2
            ;;
        all)
            run_all_checks
            exit $?
            ;;
        ipsec)
            check_ipsec_daemon
            exit $?
            ;;
        tunnels)
            check_tunnels
            exit $?
            ;;
        api)
            check_api
            exit $?
            ;;
        database)
            check_database
            exit $?
            ;;
        disk)
            check_disk_space
            generate_summary
            exit $?
            ;;
        memory)
            check_memory
            exit $?
            ;;
        certs)
            check_certificates
            generate_summary
            exit $?
            ;;
        peers)
            check_peer_connectivity
            generate_summary
            exit $?
            ;;
        logs)
            check_logs
            exit $?
            ;;
        -h|--help|help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            usage
            exit 1
            ;;
    esac
done

# Default: run all checks
run_all_checks
