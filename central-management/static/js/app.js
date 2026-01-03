// API Base URL
const API_BASE = '/api/v1';

// State Management
const state = {
    currentPage: 'dashboard',
    devices: [],
    policies: [],
    tunnels: [],
    alerts: []
};

// Initialize App
document.addEventListener('DOMContentLoaded', () => {
    initNavigation();
    loadDashboard();
    startAutoRefresh();
});

// Navigation
function initNavigation() {
    document.querySelectorAll('.nav-link').forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            const page = link.dataset.page;
            navigateTo(page);
        });
    });
}

function navigateTo(page) {
    state.currentPage = page;
    
    // Update active nav link
    document.querySelectorAll('.nav-link').forEach(link => {
        link.classList.remove('active');
        if (link.dataset.page === page) {
            link.classList.add('active');
        }
    });
    
    // Load page content
    switch(page) {
        case 'dashboard':
            loadDashboard();
            break;
        case 'devices':
            loadDevices();
            break;
        case 'policies':
            loadPolicies();
            break;
        case 'tunnels':
            loadTunnels();
            break;
        case 'certificates':
            loadCertificates();
            break;
        case 'monitoring':
            loadMonitoring();
            break;
    }
}

// Dashboard
async function loadDashboard() {
    const content = document.getElementById('page-content');
    content.innerHTML = `
        <div class="header">
            <h1>Dashboard</h1>
            <div class="header-actions">
                <button class="btn btn-primary" onclick="refreshDashboard()">
                    <i class="fas fa-sync-alt"></i> Refresh
                </button>
            </div>
        </div>
        
        <div class="stats-grid" id="stats-grid">
            <div class="stat-card">
                <div class="stat-header">
                    <span class="stat-title">Total Devices</span>
                    <div class="stat-icon primary">
                        <i class="fas fa-server"></i>
                    </div>
                </div>
                <div class="stat-value" id="stat-total-devices">-</div>
            </div>
            
            <div class="stat-card success">
                <div class="stat-header">
                    <span class="stat-title">Online Devices</span>
                    <div class="stat-icon success">
                        <i class="fas fa-check-circle"></i>
                    </div>
                </div>
                <div class="stat-value" id="stat-online-devices">-</div>
            </div>
            
            <div class="stat-card">
                <div class="stat-header">
                    <span class="stat-title">Active Tunnels</span>
                    <div class="stat-icon primary">
                        <i class="fas fa-network-wired"></i>
                    </div>
                </div>
                <div class="stat-value" id="stat-active-tunnels">-</div>
            </div>
            
            <div class="stat-card warning">
                <div class="stat-header">
                    <span class="stat-title">Active Policies</span>
                    <div class="stat-icon warning">
                        <i class="fas fa-shield-alt"></i>
                    </div>
                </div>
                <div class="stat-value" id="stat-active-policies">-</div>
            </div>
        </div>
        
        <div class="card">
            <div class="card-header">
                <h3 class="card-title">Recent Devices</h3>
                <a href="#" class="btn btn-sm btn-primary" onclick="navigateTo('devices'); return false;">View All</a>
            </div>
            <div class="card-body">
                <div id="recent-devices">Loading...</div>
            </div>
        </div>
        
        <div class="card">
            <div class="card-header">
                <h3 class="card-title">Active Tunnels</h3>
                <a href="#" class="btn btn-sm btn-primary" onclick="navigateTo('tunnels'); return false;">View All</a>
            </div>
            <div class="card-body">
                <div id="active-tunnels">Loading...</div>
            </div>
        </div>
    `;
    
    await refreshDashboard();
}

async function refreshDashboard() {
    try {
        // Get device summary
        const devicesRes = await fetch(`${API_BASE}/devices/summary`);
        const devicesData = await devicesRes.json();
        
        if (devicesData.status === 'success') {
            const summary = devicesData.summary;
            document.getElementById('stat-total-devices').textContent = summary.total;
            document.getElementById('stat-online-devices').textContent = summary.by_status.online;
        }
        
        // Get devices list
        const devicesListRes = await fetch(`${API_BASE}/devices`);
        const devicesListData = await devicesListRes.json();
        
        if (devicesListData.status === 'success') {
            state.devices = devicesListData.devices;
            renderRecentDevices(devicesListData.devices.slice(0, 5));
        }
        
        // Get tunnels
        const tunnelsRes = await fetch(`${API_BASE}/tunnels`);
        const tunnelsData = await tunnelsRes.json();
        
        if (tunnelsData.status === 'success') {
            state.tunnels = tunnelsData.tunnels || [];
            const activeTunnels = state.tunnels.filter(t => t.status === 'connected');
            document.getElementById('stat-active-tunnels').textContent = activeTunnels.length;
            renderActiveTunnels(activeTunnels.slice(0, 5));
        }
        
        // Get policies count
        const policiesRes = await fetch(`${API_BASE}/policies`);
        const policiesData = await policiesRes.json();
        
        if (policiesData.status === 'success') {
            const activePolicies = (policiesData.policies || []).filter(p => p.is_active);
            document.getElementById('stat-active-policies').textContent = activePolicies.length;
        }
        
    } catch (error) {
        console.error('Error loading dashboard:', error);
        showAlert('Error loading dashboard data', 'danger');
    }
}

function renderRecentDevices(devices) {
    const container = document.getElementById('recent-devices');
    
    if (devices.length === 0) {
        container.innerHTML = '<div class="empty-state"><p>No devices registered yet</p></div>';
        return;
    }
    
    container.innerHTML = `
        <table class="table">
            <thead>
                <tr>
                    <th>Device Name</th>
                    <th>OS</th>
                    <th>IP Address</th>
                    <th>Status</th>
                    <th>Last Seen</th>
                </tr>
            </thead>
            <tbody>
                ${devices.map(device => `
                    <tr>
                        <td><strong>${device.name}</strong></td>
                        <td>${device.os_type}</td>
                        <td>${device.ip_address}</td>
                        <td><span class="badge ${getStatusBadgeClass(device.status)}">${device.status}</span></td>
                        <td>${formatDate(device.last_seen)}</td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

function renderActiveTunnels(tunnels) {
    const container = document.getElementById('active-tunnels');
    
    if (tunnels.length === 0) {
        container.innerHTML = '<div class="empty-state"><p>No active tunnels</p></div>';
        return;
    }
    
    container.innerHTML = `
        <table class="table">
            <thead>
                <tr>
                    <th>Tunnel Name</th>
                    <th>Device</th>
                    <th>Remote Address</th>
                    <th>Status</th>
                    <th>Uptime</th>
                </tr>
            </thead>
            <tbody>
                ${tunnels.map(tunnel => `
                    <tr>
                        <td><strong>${tunnel.name || tunnel.id}</strong></td>
                        <td>${tunnel.device_name || 'N/A'}</td>
                        <td>${tunnel.remote_gateway || 'N/A'}</td>
                        <td><span class="badge ${getStatusBadgeClass(tunnel.status)}">${tunnel.status}</span></td>
                        <td>${tunnel.uptime || 'N/A'}</td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

// Devices Page
async function loadDevices() {
    const content = document.getElementById('page-content');
    content.innerHTML = `
        <div class="header">
            <h1>Devices</h1>
            <div class="header-actions">
                <button class="btn btn-primary" onclick="showAddDeviceModal()">
                    <i class="fas fa-plus"></i> Add Device
                </button>
            </div>
        </div>
        
        <div class="card">
            <div class="card-body">
                <div id="devices-list">Loading...</div>
            </div>
        </div>
    `;
    
    await refreshDevices();
}

async function refreshDevices() {
    try {
        const res = await fetch(`${API_BASE}/devices`);
        const data = await res.json();
        
        if (data.status === 'success') {
            state.devices = data.devices;
            renderDevicesList(data.devices);
        }
    } catch (error) {
        console.error('Error loading devices:', error);
        showAlert('Error loading devices', 'danger');
    }
}

function renderDevicesList(devices) {
    const container = document.getElementById('devices-list');
    
    if (devices.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-server"></i>
                <h3>No Devices</h3>
                <p>Get started by adding your first device</p>
                <button class="btn btn-primary" onclick="showAddDeviceModal()">Add Device</button>
            </div>
        `;
        return;
    }
    
    container.innerHTML = `
        <table class="table">
            <thead>
                <tr>
                    <th>Device Name</th>
                    <th>Hostname</th>
                    <th>OS</th>
                    <th>IP Address</th>
                    <th>Status</th>
                    <th>Agent Version</th>
                    <th>Last Seen</th>
                    <th>Actions</th>
                </tr>
            </thead>
            <tbody>
                ${devices.map(device => `
                    <tr>
                        <td><strong>${device.name}</strong></td>
                        <td>${device.hostname}</td>
                        <td>${device.os_type} ${device.os_version || ''}</td>
                        <td>${device.ip_address}</td>
                        <td><span class="badge ${getStatusBadgeClass(device.status)}">${device.status}</span></td>
                        <td>${device.agent_version || 'N/A'}</td>
                        <td>${formatDate(device.last_seen)}</td>
                        <td>
                            <button class="btn btn-sm btn-secondary" onclick="viewDevice('${device.id}')">
                                <i class="fas fa-eye"></i>
                            </button>
                            <button class="btn btn-sm btn-danger" onclick="deleteDevice('${device.id}')">
                                <i class="fas fa-trash"></i>
                            </button>
                        </td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

// Policies Page
async function loadPolicies() {
    const content = document.getElementById('page-content');
    content.innerHTML = `
        <div class="header">
            <h1>IPsec Policies</h1>
            <div class="header-actions">
                <button class="btn btn-primary" onclick="showAddPolicyModal()">
                    <i class="fas fa-plus"></i> Create Policy
                </button>
            </div>
        </div>
        
        <div class="card">
            <div class="card-body">
                <div id="policies-list">Loading...</div>
            </div>
        </div>
    `;
    
    await refreshPolicies();
}

async function refreshPolicies() {
    try {
        const res = await fetch(`${API_BASE}/policies`);
        const data = await res.json();
        
        if (data.status === 'success') {
            state.policies = data.policies || [];
            renderPoliciesList(data.policies || []);
        }
    } catch (error) {
        console.error('Error loading policies:', error);
        showAlert('Error loading policies', 'danger');
    }
}

function renderPoliciesList(policies) {
    const container = document.getElementById('policies-list');
    
    if (policies.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-shield-alt"></i>
                <h3>No Policies</h3>
                <p>Create your first IPsec policy</p>
                <button class="btn btn-primary" onclick="showAddPolicyModal()">Create Policy</button>
            </div>
        `;
        return;
    }
    
    container.innerHTML = `
        <table class="table">
            <thead>
                <tr>
                    <th>Policy Name</th>
                    <th>Description</th>
                    <th>IKE Version</th>
                    <th>Encryption</th>
                    <th>Status</th>
                    <th>Devices</th>
                    <th>Actions</th>
                </tr>
            </thead>
            <tbody>
                ${policies.map(policy => `
                    <tr>
                        <td><strong>${policy.name}</strong></td>
                        <td>${policy.description || 'N/A'}</td>
                        <td>IKEv${policy.ike_version || 2}</td>
                        <td>${policy.encryption_algorithm || 'N/A'}</td>
                        <td><span class="badge ${policy.is_active ? 'success' : 'secondary'}">${policy.is_active ? 'Active' : 'Inactive'}</span></td>
                        <td>${policy.device_count || 0}</td>
                        <td>
                            <button class="btn btn-sm btn-secondary" onclick="viewPolicy('${policy.id}')">
                                <i class="fas fa-eye"></i>
                            </button>
                            <button class="btn btn-sm btn-danger" onclick="deletePolicy('${policy.id}')">
                                <i class="fas fa-trash"></i>
                            </button>
                        </td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

// Tunnels Page
async function loadTunnels() {
    const content = document.getElementById('page-content');
    content.innerHTML = `
        <div class="header">
            <h1>VPN Tunnels</h1>
            <div class="header-actions">
                <button class="btn btn-primary" onclick="refreshTunnels()">
                    <i class="fas fa-sync-alt"></i> Refresh
                </button>
            </div>
        </div>
        
        <div class="card">
            <div class="card-body">
                <div id="tunnels-list">Loading...</div>
            </div>
        </div>
    `;
    
    await refreshTunnels();
}

async function refreshTunnels() {
    try {
        const res = await fetch(`${API_BASE}/tunnels`);
        const data = await res.json();
        
        if (data.status === 'success') {
            state.tunnels = data.tunnels || [];
            renderTunnelsList(data.tunnels || []);
        }
    } catch (error) {
        console.error('Error loading tunnels:', error);
        showAlert('Error loading tunnels', 'danger');
    }
}

function renderTunnelsList(tunnels) {
    const container = document.getElementById('tunnels-list');
    
    if (tunnels.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-network-wired"></i>
                <h3>No Tunnels</h3>
                <p>No VPN tunnels configured yet</p>
            </div>
        `;
        return;
    }
    
    container.innerHTML = `
        <table class="table">
            <thead>
                <tr>
                    <th>Tunnel Name</th>
                    <th>Device</th>
                    <th>Local Gateway</th>
                    <th>Remote Gateway</th>
                    <th>Status</th>
                    <th>Bytes In/Out</th>
                    <th>Uptime</th>
                    <th>Actions</th>
                </tr>
            </thead>
            <tbody>
                ${tunnels.map(tunnel => `
                    <tr>
                        <td><strong>${tunnel.name || tunnel.id}</strong></td>
                        <td>${tunnel.device_name || 'N/A'}</td>
                        <td>${tunnel.local_gateway || 'N/A'}</td>
                        <td>${tunnel.remote_gateway || 'N/A'}</td>
                        <td><span class="badge ${getStatusBadgeClass(tunnel.status)}">${tunnel.status}</span></td>
                        <td>${formatBytes(tunnel.bytes_in || 0)} / ${formatBytes(tunnel.bytes_out || 0)}</td>
                        <td>${tunnel.uptime || 'N/A'}</td>
                        <td>
                            <button class="btn btn-sm btn-secondary" onclick="viewTunnel('${tunnel.id}')">
                                <i class="fas fa-eye"></i>
                            </button>
                        </td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

// Certificates Page
async function loadCertificates() {
    const content = document.getElementById('page-content');
    content.innerHTML = `
        <div class="header">
            <h1>Certificates</h1>
            <div class="header-actions">
                <button class="btn btn-primary">
                    <i class="fas fa-plus"></i> Generate Certificate
                </button>
            </div>
        </div>
        
        <div class="card">
            <div class="card-body">
                <div class="empty-state">
                    <i class="fas fa-certificate"></i>
                    <h3>Certificate Management</h3>
                    <p>Certificate management features coming soon</p>
                </div>
            </div>
        </div>
    `;
}

// Monitoring Page
async function loadMonitoring() {
    const content = document.getElementById('page-content');
    content.innerHTML = `
        <div class="header">
            <h1>Real-Time Monitoring</h1>
            <div class="header-actions">
                <select id="tunnel-select-monitoring" class="form-control" style="width: 250px; margin-right: 10px;">
                    <option value="all">All Tunnels</option>
                </select>
                <button class="btn btn-primary" onclick="loadMonitoring()">
                    <i class="fas fa-sync-alt"></i> Refresh
                </button>
            </div>
        </div>
        
        <!-- Live Stats Cards -->
        <div class="stats-grid" style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 20px;">
            <div class="stat-card">
                <div class="stat-icon" style="background: #667eea;">
                    <i class="fas fa-arrow-up"></i>
                </div>
                <div class="stat-details">
                    <div class="stat-value" id="live-tx-rate">0.00</div>
                    <div class="stat-label">TX Total (KB)</div>
                </div>
            </div>
            
            <div class="stat-card">
                <div class="stat-icon" style="background: #4caf50;">
                    <i class="fas fa-arrow-down"></i>
                </div>
                <div class="stat-details">
                    <div class="stat-value" id="live-rx-rate">0.00</div>
                    <div class="stat-label">RX Total (KB)</div>
                </div>
            </div>
            
            <div class="stat-card">
                <div class="stat-icon" style="background: #f59e0b;">
                    <i class="fas fa-clock"></i>
                </div>
                <div class="stat-details">
                    <div class="stat-value" id="live-latency">0</div>
                    <div class="stat-label">Latency (ms)</div>
                </div>
            </div>
            
            <div class="stat-card">
                <div class="stat-icon" style="background: #ef4444;">
                    <i class="fas fa-exclamation-triangle"></i>
                </div>
                <div class="stat-details">
                    <div class="stat-value" id="live-packet-loss">0.0%</div>
                    <div class="stat-label">Packet Loss</div>
                </div>
            </div>
        </div>
        
        <!-- Tunnel Statistics Table -->
        <div class="card">
            <div class="card-header">
                <h3>Tunnel Statistics</h3>
            </div>
            <div class="card-body">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Tunnel Name</th>
                            <th>Status</th>
                            <th>Packets In</th>
                            <th>Packets Out</th>
                            <th>Bytes In</th>
                            <th>Bytes Out</th>
                            <th>Last Updated</th>
                        </tr>
                    </thead>
                    <tbody id="monitoring-stats-tbody">
                        <tr><td colspan="7">Loading...</td></tr>
                    </tbody>
                </table>
            </div>
        </div>
    `;
    
    // Load tunnels for selector
    loadTunnelsForMonitoring();
    
    // Load initial statistics
    updateMonitoringStats();
    
    // Set up auto-refresh every 5 seconds
    if (window.monitoringInterval) {
        clearInterval(window.monitoringInterval);
    }
    window.monitoringInterval = setInterval(updateMonitoringStats, 5000);
}

async function loadTunnelsForMonitoring() {
    try {
        const response = await fetch(`${API_BASE}/tunnels`);
        const data = await response.json();
        
        if (data.status === 'success') {
            const select = document.getElementById('tunnel-select-monitoring');
            if (select) {
                data.tunnels.forEach(tunnel => {
                    const option = document.createElement('option');
                    option.value = tunnel.id;
                    option.textContent = tunnel.name;
                    select.appendChild(option);
                });
                
                select.addEventListener('change', updateMonitoringStats);
            }
        }
    } catch (error) {
        console.error('Error loading tunnels:', error);
    }
}

async function updateMonitoringStats() {
    try {
        const response = await fetch(`${API_BASE}/tunnels`);
        const data = await response.json();
        
        if (data.status === 'success') {
            const tunnels = data.tunnels;
            const tbody = document.getElementById('monitoring-stats-tbody');
            
            if (tunnels.length === 0) {
                tbody.innerHTML = '<tr><td colspan="7">No tunnels available</td></tr>';
                return;
            }
            
            // Calculate aggregate stats
            let totalTxRate = 0;
            let totalRxRate = 0;
            let avgLatency = 0;
            let totalPacketLoss = 0;
            
            tbody.innerHTML = '';
            tunnels.forEach(tunnel => {
                const stats = tunnel.stats || {};
                const row = document.createElement('tr');
                
                console.log('Processing tunnel:', tunnel.name, 'stats:', stats);
                
                // Accumulate totals from cumulative counters
                totalTxRate += (stats.bytes_out || 0);
                totalRxRate += (stats.bytes_in || 0);
                
                const statusColor = tunnel.ike_state === 'established' ? 'green' : 'red';
                const statusText = tunnel.ike_state === 'established' ? 'Active' : 'Inactive';
                
                row.innerHTML = `
                    <td>${tunnel.name}</td>
                    <td><span style="color: ${statusColor}; font-weight: bold;">${statusText}</span></td>
                    <td>${stats.packets_in || 0}</td>
                    <td>${stats.packets_out || 0}</td>
                    <td>${formatBytes(stats.bytes_in || 0)}</td>
                    <td>${formatBytes(stats.bytes_out || 0)}</td>
                    <td>${tunnel.last_status_update ? new Date(tunnel.last_status_update).toLocaleString() : 'N/A'}</td>
                `;
                tbody.appendChild(row);
            });
            
            // Update live stats cards - show cumulative data in KB
            document.getElementById('live-tx-rate').textContent = (totalTxRate / 1024).toFixed(2);
            document.getElementById('live-rx-rate').textContent = (totalRxRate / 1024).toFixed(2);
            document.getElementById('live-latency').textContent = avgLatency.toFixed(0);
            document.getElementById('live-packet-loss').textContent = totalPacketLoss.toFixed(1) + '%';
            
            console.log('Updated live stats - TX:', (totalTxRate / 1024).toFixed(2), 'KB, RX:', (totalRxRate / 1024).toFixed(2), 'KB');
        }
    } catch (error) {
        console.error('Error updating monitoring stats:', error);
    }
}

// Utility Functions
function getStatusBadgeClass(status) {
    const statusMap = {
        'online': 'success',
        'connected': 'success',
        'active': 'success',
        'offline': 'secondary',
        'disconnected': 'secondary',
        'inactive': 'secondary',
        'pending': 'warning',
        'error': 'danger',
        'failed': 'danger'
    };
    return statusMap[status?.toLowerCase()] || 'secondary';
}

function formatDate(dateString) {
    if (!dateString) return 'Never';
    const date = new Date(dateString);
    const now = new Date();
    const diff = now - date;
    
    if (diff < 60000) return 'Just now';
    if (diff < 3600000) return `${Math.floor(diff / 60000)}m ago`;
    if (diff < 86400000) return `${Math.floor(diff / 3600000)}h ago`;
    return date.toLocaleDateString();
}

function formatBytes(bytes) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}

function showAlert(message, type = 'info') {
    const alert = document.createElement('div');
    alert.className = `alert alert-${type}`;
    alert.textContent = message;
    alert.style.position = 'fixed';
    alert.style.top = '20px';
    alert.style.right = '20px';
    alert.style.zIndex = '9999';
    alert.style.minWidth = '300px';
    
    document.body.appendChild(alert);
    
    setTimeout(() => {
        alert.remove();
    }, 5000);
}

// Modal Functions
function showAddDeviceModal() {
    showAlert('Device registration is done via agent installation', 'info');
}

function showAddPolicyModal() {
    showAlert('Policy creation UI coming soon', 'info');
}

function viewDevice(id) {
    showAlert(`Viewing device: ${id}`, 'info');
}

function deleteDevice(id) {
    if (confirm('Are you sure you want to delete this device?')) {
        fetch(`${API_BASE}/devices/${id}`, { method: 'DELETE' })
            .then(() => {
                showAlert('Device deleted successfully', 'success');
                refreshDevices();
            })
            .catch(error => showAlert('Error deleting device', 'danger'));
    }
}

function viewPolicy(id) {
    showAlert(`Viewing policy: ${id}`, 'info');
}

function deletePolicy(id) {
    if (confirm('Are you sure you want to delete this policy?')) {
        showAlert('Policy deletion coming soon', 'info');
    }
}

function viewTunnel(id) {
    showAlert(`Viewing tunnel: ${id}`, 'info');
}

// Auto-refresh
function startAutoRefresh() {
    setInterval(() => {
        if (state.currentPage === 'dashboard') {
            refreshDashboard();
        }
    }, 30000); // Refresh every 30 seconds
}
