-- IPsec Management Database Schema
-- PostgreSQL 13+

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- =====================================================
-- Users and Authentication
-- =====================================================

CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    username VARCHAR(64) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    first_name VARCHAR(64),
    last_name VARCHAR(64),
    role VARCHAR(32) DEFAULT 'user' CHECK (role IN ('admin', 'operator', 'viewer', 'user')),
    is_active BOOLEAN DEFAULT true,
    is_verified BOOLEAN DEFAULT false,
    mfa_enabled BOOLEAN DEFAULT false,
    mfa_secret VARCHAR(64),
    last_login TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_users_username ON users(username);
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_role ON users(role);

-- API Keys
CREATE TABLE api_keys (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(128) NOT NULL,
    key_hash VARCHAR(255) NOT NULL,
    prefix VARCHAR(8) NOT NULL,  -- First 8 chars for identification
    permissions JSONB DEFAULT '[]'::jsonb,
    expires_at TIMESTAMP WITH TIME ZONE,
    last_used_at TIMESTAMP WITH TIME ZONE,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_api_keys_prefix ON api_keys(prefix);
CREATE INDEX idx_api_keys_user ON api_keys(user_id);

-- Refresh Tokens
CREATE TABLE refresh_tokens (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    token_hash VARCHAR(255) NOT NULL,
    device_info JSONB,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_refresh_tokens_user ON refresh_tokens(user_id);

-- =====================================================
-- Devices
-- =====================================================

CREATE TABLE devices (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    device_id VARCHAR(128) UNIQUE NOT NULL,
    hostname VARCHAR(255) NOT NULL,
    platform VARCHAR(32) NOT NULL CHECK (platform IN ('windows', 'linux', 'macos')),
    os_version VARCHAR(64),
    agent_version VARCHAR(32),
    
    -- Network info
    ip_address INET,
    public_ip INET,
    mac_address MACADDR,
    
    -- Status
    status VARCHAR(32) DEFAULT 'offline' CHECK (status IN ('online', 'offline', 'error', 'maintenance')),
    last_seen TIMESTAMP WITH TIME ZONE,
    last_heartbeat TIMESTAMP WITH TIME ZONE,
    
    -- Capabilities
    capabilities JSONB DEFAULT '[]'::jsonb,
    
    -- Configuration
    config JSONB DEFAULT '{}'::jsonb,
    
    -- Location (optional)
    location VARCHAR(128),
    site VARCHAR(128),
    
    -- Metadata
    tags JSONB DEFAULT '[]'::jsonb,
    notes TEXT,
    
    -- Ownership
    owner_id UUID REFERENCES users(id),
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_devices_device_id ON devices(device_id);
CREATE INDEX idx_devices_platform ON devices(platform);
CREATE INDEX idx_devices_status ON devices(status);
CREATE INDEX idx_devices_site ON devices(site);
CREATE INDEX idx_devices_owner ON devices(owner_id);

-- Device Groups
CREATE TABLE device_groups (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(128) UNIQUE NOT NULL,
    description TEXT,
    parent_id UUID REFERENCES device_groups(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE device_group_members (
    device_id UUID REFERENCES devices(id) ON DELETE CASCADE,
    group_id UUID REFERENCES device_groups(id) ON DELETE CASCADE,
    PRIMARY KEY (device_id, group_id)
);

-- =====================================================
-- Certificates
-- =====================================================

CREATE TABLE certificates (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(128) NOT NULL,
    type VARCHAR(32) NOT NULL CHECK (type IN ('ca', 'server', 'client', 'intermediate')),
    
    -- Certificate details
    common_name VARCHAR(255) NOT NULL,
    subject VARCHAR(512),
    issuer VARCHAR(512),
    serial_number VARCHAR(64),
    
    -- Key info
    key_type VARCHAR(16) DEFAULT 'rsa',
    key_size INTEGER DEFAULT 2048,
    
    -- Validity
    not_before TIMESTAMP WITH TIME ZONE NOT NULL,
    not_after TIMESTAMP WITH TIME ZONE NOT NULL,
    
    -- Fingerprints
    fingerprint_sha1 VARCHAR(64),
    fingerprint_sha256 VARCHAR(128),
    
    -- Storage (encrypted)
    certificate_pem TEXT NOT NULL,
    private_key_pem TEXT,  -- Encrypted with system key
    
    -- Chain
    chain_pem TEXT,
    parent_id UUID REFERENCES certificates(id),
    
    -- Status
    status VARCHAR(32) DEFAULT 'active' CHECK (status IN ('active', 'revoked', 'expired', 'pending')),
    revoked_at TIMESTAMP WITH TIME ZONE,
    revocation_reason VARCHAR(64),
    
    -- Metadata
    tags JSONB DEFAULT '[]'::jsonb,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_certificates_type ON certificates(type);
CREATE INDEX idx_certificates_cn ON certificates(common_name);
CREATE INDEX idx_certificates_status ON certificates(status);
CREATE INDEX idx_certificates_not_after ON certificates(not_after);

-- Certificate-Device associations
CREATE TABLE device_certificates (
    device_id UUID REFERENCES devices(id) ON DELETE CASCADE,
    certificate_id UUID REFERENCES certificates(id) ON DELETE CASCADE,
    is_primary BOOLEAN DEFAULT false,
    installed_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (device_id, certificate_id)
);

-- Certificate Revocation List entries
CREATE TABLE crl_entries (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    certificate_id UUID REFERENCES certificates(id),
    serial_number VARCHAR(64) NOT NULL,
    revocation_date TIMESTAMP WITH TIME ZONE NOT NULL,
    reason VARCHAR(64),
    ca_id UUID REFERENCES certificates(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- =====================================================
-- Policies
-- =====================================================

CREATE TABLE policies (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(128) UNIQUE NOT NULL,
    description TEXT,
    
    -- Type and priority
    type VARCHAR(32) DEFAULT 'ipsec' CHECK (type IN ('ipsec', 'firewall', 'routing')),
    priority INTEGER DEFAULT 1000,
    
    -- Status
    enabled BOOLEAN DEFAULT true,
    
    -- Version control
    version INTEGER DEFAULT 1,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    created_by UUID REFERENCES users(id),
    updated_by UUID REFERENCES users(id)
);

CREATE INDEX idx_policies_name ON policies(name);
CREATE INDEX idx_policies_type ON policies(type);
CREATE INDEX idx_policies_enabled ON policies(enabled);

-- Policy Rules
CREATE TABLE policy_rules (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    policy_id UUID REFERENCES policies(id) ON DELETE CASCADE,
    
    -- Rule order
    sequence INTEGER NOT NULL,
    
    -- Action
    action VARCHAR(32) NOT NULL CHECK (action IN ('allow', 'deny', 'encrypt', 'bypass', 'log')),
    
    -- Source
    source_type VARCHAR(32) DEFAULT 'any' CHECK (source_type IN ('any', 'ip', 'network', 'group')),
    source_value VARCHAR(255),
    source_port VARCHAR(32),  -- Port or range
    
    -- Destination
    dest_type VARCHAR(32) DEFAULT 'any' CHECK (dest_type IN ('any', 'ip', 'network', 'group')),
    dest_value VARCHAR(255),
    dest_port VARCHAR(32),
    
    -- Protocol
    protocol VARCHAR(16) DEFAULT 'any',
    
    -- IPsec settings (for encrypt action)
    tunnel_template_id UUID,
    
    -- Logging
    log_enabled BOOLEAN DEFAULT false,
    
    -- Status
    enabled BOOLEAN DEFAULT true,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_policy_rules_policy ON policy_rules(policy_id);
CREATE INDEX idx_policy_rules_sequence ON policy_rules(policy_id, sequence);

-- Policy-Device/Group assignments
CREATE TABLE policy_assignments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    policy_id UUID REFERENCES policies(id) ON DELETE CASCADE,
    target_type VARCHAR(32) NOT NULL CHECK (target_type IN ('device', 'group', 'site')),
    target_id UUID NOT NULL,
    enabled BOOLEAN DEFAULT true,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_policy_assignments_policy ON policy_assignments(policy_id);
CREATE INDEX idx_policy_assignments_target ON policy_assignments(target_type, target_id);

-- =====================================================
-- Tunnels
-- =====================================================

CREATE TABLE tunnel_templates (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(128) UNIQUE NOT NULL,
    description TEXT,
    
    -- IKE settings
    ike_version INTEGER DEFAULT 2 CHECK (ike_version IN (1, 2)),
    ike_encryption VARCHAR(32) DEFAULT 'aes256',
    ike_integrity VARCHAR(32) DEFAULT 'sha256',
    ike_dh_group INTEGER DEFAULT 14,
    ike_lifetime INTEGER DEFAULT 86400,
    
    -- ESP settings
    esp_encryption VARCHAR(32) DEFAULT 'aes256',
    esp_integrity VARCHAR(32) DEFAULT 'sha256',
    esp_dh_group INTEGER DEFAULT 14,
    esp_lifetime INTEGER DEFAULT 3600,
    
    -- Authentication
    auth_method VARCHAR(32) DEFAULT 'certificate' CHECK (auth_method IN ('certificate', 'psk', 'eap')),
    
    -- Options
    dpd_enabled BOOLEAN DEFAULT true,
    dpd_interval INTEGER DEFAULT 30,
    dpd_timeout INTEGER DEFAULT 150,
    nat_traversal BOOLEAN DEFAULT true,
    mobike BOOLEAN DEFAULT true,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE tunnels (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(128) NOT NULL,
    description TEXT,
    
    -- Template reference
    template_id UUID REFERENCES tunnel_templates(id),
    
    -- Endpoints
    local_device_id UUID REFERENCES devices(id),
    remote_device_id UUID REFERENCES devices(id),
    remote_address VARCHAR(255),
    remote_id VARCHAR(255),
    local_id VARCHAR(255),
    
    -- Traffic selectors
    local_subnets JSONB DEFAULT '[]'::jsonb,
    remote_subnets JSONB DEFAULT '[]'::jsonb,
    
    -- Authentication
    auth_method VARCHAR(32) DEFAULT 'certificate',
    certificate_id UUID REFERENCES certificates(id),
    psk_encrypted TEXT,  -- Encrypted PSK
    
    -- Status
    status VARCHAR(32) DEFAULT 'down' CHECK (status IN ('up', 'down', 'connecting', 'error')),
    last_established TIMESTAMP WITH TIME ZONE,
    
    -- Statistics
    bytes_in BIGINT DEFAULT 0,
    bytes_out BIGINT DEFAULT 0,
    packets_in BIGINT DEFAULT 0,
    packets_out BIGINT DEFAULT 0,
    
    -- Options
    auto_connect BOOLEAN DEFAULT false,
    enabled BOOLEAN DEFAULT true,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_tunnels_local_device ON tunnels(local_device_id);
CREATE INDEX idx_tunnels_remote_device ON tunnels(remote_device_id);
CREATE INDEX idx_tunnels_status ON tunnels(status);
CREATE INDEX idx_tunnels_template ON tunnels(template_id);

-- Tunnel history/events
CREATE TABLE tunnel_events (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tunnel_id UUID REFERENCES tunnels(id) ON DELETE CASCADE,
    event_type VARCHAR(32) NOT NULL,
    old_status VARCHAR(32),
    new_status VARCHAR(32),
    message TEXT,
    details JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_tunnel_events_tunnel ON tunnel_events(tunnel_id);
CREATE INDEX idx_tunnel_events_created ON tunnel_events(created_at);

-- =====================================================
-- Monitoring and Metrics
-- =====================================================

CREATE TABLE device_metrics (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    device_id UUID REFERENCES devices(id) ON DELETE CASCADE,
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    -- System metrics
    cpu_usage REAL,
    memory_usage REAL,
    disk_usage REAL,
    
    -- Network metrics
    bytes_in BIGINT,
    bytes_out BIGINT,
    packets_in BIGINT,
    packets_out BIGINT,
    
    -- IPsec metrics
    active_tunnels INTEGER,
    active_sas INTEGER,
    
    -- Custom metrics
    custom_metrics JSONB DEFAULT '{}'::jsonb
);

CREATE INDEX idx_device_metrics_device ON device_metrics(device_id);
CREATE INDEX idx_device_metrics_timestamp ON device_metrics(timestamp);

-- Create hypertable for time-series data (if using TimescaleDB)
-- SELECT create_hypertable('device_metrics', 'timestamp');

-- Alerts
CREATE TABLE alerts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    type VARCHAR(64) NOT NULL,
    severity VARCHAR(16) NOT NULL CHECK (severity IN ('critical', 'high', 'medium', 'low', 'info')),
    
    -- Source
    source_type VARCHAR(32),  -- device, tunnel, certificate, etc.
    source_id UUID,
    
    -- Content
    title VARCHAR(255) NOT NULL,
    message TEXT,
    details JSONB,
    
    -- Status
    status VARCHAR(16) DEFAULT 'new' CHECK (status IN ('new', 'acknowledged', 'resolved', 'suppressed')),
    acknowledged_by UUID REFERENCES users(id),
    acknowledged_at TIMESTAMP WITH TIME ZONE,
    resolved_at TIMESTAMP WITH TIME ZONE,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_alerts_type ON alerts(type);
CREATE INDEX idx_alerts_severity ON alerts(severity);
CREATE INDEX idx_alerts_status ON alerts(status);
CREATE INDEX idx_alerts_source ON alerts(source_type, source_id);
CREATE INDEX idx_alerts_created ON alerts(created_at);

-- =====================================================
-- Audit Log
-- =====================================================

CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    
    -- Actor
    user_id UUID REFERENCES users(id),
    username VARCHAR(64),
    ip_address INET,
    user_agent TEXT,
    
    -- Action
    action VARCHAR(64) NOT NULL,
    resource_type VARCHAR(64),
    resource_id UUID,
    resource_name VARCHAR(255),
    
    -- Details
    old_value JSONB,
    new_value JSONB,
    details JSONB,
    
    -- Result
    success BOOLEAN DEFAULT true,
    error_message TEXT,
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_audit_logs_user ON audit_logs(user_id);
CREATE INDEX idx_audit_logs_action ON audit_logs(action);
CREATE INDEX idx_audit_logs_resource ON audit_logs(resource_type, resource_id);
CREATE INDEX idx_audit_logs_created ON audit_logs(created_at);

-- =====================================================
-- Configuration Management
-- =====================================================

CREATE TABLE system_config (
    key VARCHAR(128) PRIMARY KEY,
    value JSONB NOT NULL,
    description TEXT,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_by UUID REFERENCES users(id)
);

-- Scheduled Tasks
CREATE TABLE scheduled_tasks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(128) NOT NULL,
    task_type VARCHAR(64) NOT NULL,
    schedule VARCHAR(128) NOT NULL,  -- Cron expression
    parameters JSONB DEFAULT '{}'::jsonb,
    enabled BOOLEAN DEFAULT true,
    last_run TIMESTAMP WITH TIME ZONE,
    next_run TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- =====================================================
-- Functions and Triggers
-- =====================================================

-- Update timestamp trigger function
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply update trigger to relevant tables
CREATE TRIGGER update_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_devices_updated_at
    BEFORE UPDATE ON devices
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_certificates_updated_at
    BEFORE UPDATE ON certificates
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_policies_updated_at
    BEFORE UPDATE ON policies
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER update_tunnels_updated_at
    BEFORE UPDATE ON tunnels
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

-- Device status update function
CREATE OR REPLACE FUNCTION update_device_status()
RETURNS TRIGGER AS $$
BEGIN
    -- Mark device as offline if no heartbeat for 5 minutes
    UPDATE devices
    SET status = 'offline'
    WHERE last_heartbeat < NOW() - INTERVAL '5 minutes'
    AND status = 'online';
    
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- =====================================================
-- Initial Data
-- =====================================================

-- Default admin user (password: admin123 - CHANGE THIS!)
INSERT INTO users (username, email, password_hash, first_name, last_name, role, is_active, is_verified)
VALUES (
    'admin',
    'admin@example.com',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.JkKQY3r3/P5E6.',  -- bcrypt hash of 'admin123'
    'System',
    'Administrator',
    'admin',
    true,
    true
);

-- Default tunnel template
INSERT INTO tunnel_templates (name, description, ike_version, ike_encryption, ike_integrity, ike_dh_group, esp_encryption, esp_integrity, esp_dh_group)
VALUES (
    'default',
    'Default IKEv2 tunnel template with AES-256 encryption',
    2,
    'aes256',
    'sha256',
    14,
    'aes256',
    'sha256',
    14
);

-- Default system configuration
INSERT INTO system_config (key, value, description) VALUES
('certificate_defaults', '{"key_type": "rsa", "key_size": 2048, "validity_days": 365}', 'Default certificate settings'),
('notification_settings', '{"email_enabled": false, "slack_enabled": false}', 'Notification configuration'),
('retention_policy', '{"metrics_days": 30, "audit_logs_days": 365, "events_days": 90}', 'Data retention settings');

-- =====================================================
-- Views
-- =====================================================

-- Active tunnels view
CREATE VIEW v_active_tunnels AS
SELECT 
    t.id,
    t.name,
    t.status,
    t.last_established,
    d1.hostname as local_hostname,
    d2.hostname as remote_hostname,
    t.remote_address,
    t.bytes_in,
    t.bytes_out
FROM tunnels t
LEFT JOIN devices d1 ON t.local_device_id = d1.id
LEFT JOIN devices d2 ON t.remote_device_id = d2.id
WHERE t.enabled = true;

-- Device summary view
CREATE VIEW v_device_summary AS
SELECT 
    d.id,
    d.hostname,
    d.platform,
    d.status,
    d.last_seen,
    COUNT(DISTINCT dc.certificate_id) as certificate_count,
    COUNT(DISTINCT t.id) FILTER (WHERE t.status = 'up') as active_tunnels
FROM devices d
LEFT JOIN device_certificates dc ON d.id = dc.device_id
LEFT JOIN tunnels t ON d.id = t.local_device_id
GROUP BY d.id;

-- Expiring certificates view
CREATE VIEW v_expiring_certificates AS
SELECT 
    id,
    name,
    common_name,
    type,
    not_after,
    EXTRACT(DAY FROM not_after - NOW()) as days_until_expiry
FROM certificates
WHERE status = 'active'
AND not_after > NOW()
ORDER BY not_after;

-- =====================================================
-- Partitioning for large tables (optional)
-- =====================================================

-- Partition audit_logs by month
-- CREATE TABLE audit_logs_y2024m01 PARTITION OF audit_logs
--     FOR VALUES FROM ('2024-01-01') TO ('2024-02-01');

-- Partition device_metrics by day
-- CREATE TABLE device_metrics_y2024m01d01 PARTITION OF device_metrics
--     FOR VALUES FROM ('2024-01-01') TO ('2024-01-02');
