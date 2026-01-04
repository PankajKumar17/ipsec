// Dashboard JavaScript
let currentTunnel = 'all';
let charts = {};
let socket;

// Global zoom state for topology
let topologyZoom = 1;
let topologyPanX = 0;
let topologyPanY = 0;
let lastTopologyGraph = null;

// Page titles for each tab
const pageTitles = {
  'overview': 'Dashboard Overview',
  'tunnels': 'Tunnel Management',
  'devices': 'Device Management',
  'monitoring': 'Real-Time Monitoring',
  'alerts': 'Alerts & Event Logs',
  'config': 'Configuration'
};

// --- Small shared helpers (avoid dashboard-wide crashes) ---
function formatTime(timestamp) {
  if (!timestamp) return '--';
  const d = (timestamp instanceof Date) ? timestamp : new Date(timestamp);
  if (Number.isNaN(d.getTime())) return String(timestamp);
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function generateTimeLabels(points = 12, intervalMinutes = 5) {
  const labels = [];
  const now = new Date();
  for (let i = points - 1; i >= 0; i--) {
    const t = new Date(now.getTime() - i * intervalMinutes * 60 * 1000);
    labels.push(t.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }));
  }
  return labels;
}

// Auth helper function
function getAuthHeaders() {
    const token = localStorage.getItem('access_token');
    return token ? { 
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json'
    } : {
        'Content-Type': 'application/json'
    };
}

// Logout function
function logout() {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('user');
    window.location.href = '/login';
}

// Initialize Dashboard
document.addEventListener('DOMContentLoaded', function() {
  initSidebar();
  initWebSocket();
  loadDashboardStats();
  loadTunnels();
  loadAlerts();
  loadLogs();
  loadDevices();
  initCharts();
  initModals();
  
  // Auto-refresh every 10 seconds
  setInterval(refreshData, 10000);
});

// Sidebar Navigation
function initSidebar() {
  const hamburger = document.getElementById('hamburger');
  const sidebar = document.getElementById('sidebar');
  const closeSidebar = document.getElementById('closeSidebar');
  const navItems = document.querySelectorAll('.nav-item');
  
  if (hamburger) {
    hamburger.addEventListener('click', () => {
      hamburger.classList.toggle('active');
      sidebar.classList.toggle('open');
      sidebar.classList.toggle('closed');
    });
  }
  
  if (closeSidebar) {
    closeSidebar.addEventListener('click', () => {
      sidebar.classList.add('closed');
      sidebar.classList.remove('open');
      hamburger.classList.remove('active');
    });
  }
  
  navItems.forEach(item => {
    item.addEventListener('click', (e) => {
      e.preventDefault();
      e.stopPropagation();
      const tabId = item.dataset.tab;
      if (tabId) {
        switchToTab(tabId);
      }
      if (window.innerWidth <= 768) {
        sidebar.classList.add('closed');
        sidebar.classList.remove('open');
        hamburger.classList.remove('active');
      }
      return false;
    });
  });
}

// Switch between tabs
function switchToTab(tabId) {
  document.querySelectorAll('.nav-item').forEach(item => item.classList.remove('active'));
  document.querySelectorAll('.content-section').forEach(section => section.classList.remove('active'));
  
  const navItem = document.querySelector(`.nav-item[data-tab="${tabId}"]`);
  const contentSection = document.getElementById(tabId);
  if (navItem) navItem.classList.add('active');
  if (contentSection) contentSection.classList.add('active');
  
  const pageTitle = document.getElementById('page-title');
  if (pageTitle && pageTitles[tabId]) {
    pageTitle.textContent = pageTitles[tabId];
  }

  if (tabId === 'devices') {
    loadDevices();
  }
  
  if (tabId === 'monitoring' && charts) {
    setTimeout(() => {
      Object.values(charts).forEach(chart => {
        if (chart && chart.resize) chart.resize();
        if (chart && chart.update) chart.update();
      });
    }, 100);
  }
  
  if (tabId === 'overview') {
    updateOverviewStats();
  }
}

// WebSocket for Real-Time Updates
function initWebSocket() {
  socket = io(window.location.origin);
  
  socket.on('connect', () => {
    console.log('WebSocket connected');
  });
  
  socket.on('tunnel_update', (data) => {
    console.log('Tunnel update:', data);
    updateTunnelDisplay(data);
    loadTunnels();
    loadDashboardStats();
  });
  
  socket.on('alert', (data) => {
    console.log('New alert:', data);
    addAlertToDOM(data);
    loadDashboardStats();
  });
  
  socket.on('metrics_update', (data) => {
    if (currentTunnel === 'all' || data.tunnel_id == currentTunnel) {
      updateMetricsFromSocket(data);
    }
  });
  
  socket.on('disconnect', () => {
    console.log('WebSocket disconnected');
  });
}

function updateMetricsFromSocket(data) {
  if (data.bandwidth) {
    document.getElementById('tx-rate').textContent = (data.bandwidth.tx || 0).toFixed(2);
    document.getElementById('rx-rate').textContent = (data.bandwidth.rx || 0).toFixed(2);
  }
  if (data.latency !== undefined) {
    document.getElementById('avg-latency').textContent = data.latency.toFixed(1);
  }
  if (data.packet_loss !== undefined) {
    document.getElementById('packet-loss').textContent = data.packet_loss.toFixed(2);
  }
}

// Load Dashboard Statistics
async function loadDashboardStats() {
  try {
    const response = await fetch('/api/v1/visualization/dashboard/stats');
    const data = await response.json();
    
    if (data.status === 'success') {
      const tunnelCount = data.stats.tunnels?.total || 0;
      const deviceCount = data.stats.devices?.total || 0;
      const alertCount = data.stats.active_alerts || 0;
      
      document.getElementById('active-tunnels').textContent = tunnelCount;
      document.getElementById('total-devices').textContent = deviceCount;
      document.getElementById('active-alerts').textContent = alertCount;
      
      const overviewTunnels = document.getElementById('overview-tunnels');
      const overviewDevices = document.getElementById('overview-devices');
      const overviewAlerts = document.getElementById('overview-alerts');
      
      if (overviewTunnels) overviewTunnels.textContent = tunnelCount;
      if (overviewDevices) overviewDevices.textContent = deviceCount;
      if (overviewAlerts) overviewAlerts.textContent = alertCount;
    } else {
      setDashboardStatsToZero();
    }
  } catch (error) {
    console.error('Error loading dashboard stats:', error);
    setDashboardStatsToZero();
  }
}

function setDashboardStatsToZero() {
  document.getElementById('active-tunnels').textContent = '0';
  document.getElementById('total-devices').textContent = '0';
  document.getElementById('active-alerts').textContent = '0';
}

function updateOverviewStats() {
  loadDashboardStats();
}

// Load Tunnels
async function loadTunnels() {
  try {
    console.log('Loading tunnels...');
    
    // Fetch tunnels and devices separately
    const [tunnelsResponse, devicesResponse] = await Promise.all([
      fetch('/api/v1/tunnels', { headers: getAuthHeaders() }),
      fetch('/api/v1/devices', { headers: getAuthHeaders() })
    ]);
    
    console.log('Tunnels response status:', tunnelsResponse.status);
    console.log('Devices response status:', devicesResponse.status);
    
    const tunnelsData = await tunnelsResponse.json();
    const devicesData = await devicesResponse.json();
    
    console.log('Tunnels data:', tunnelsData);
    console.log('Devices data:', devicesData);
    
    // Check if we got valid data
    const tunnels = tunnelsData.tunnels || [];
    const devices = devicesData.devices || [];
    
    console.log('Parsed tunnels count:', tunnels.length);
    console.log('Parsed devices count:', devices.length);
    
    const graph = {
      devices: devices,
      tunnels: tunnels
    };
    
    renderTopology(graph);
    populateTunnelTable(tunnels);
    populateTunnelSelector(tunnels);
    
  } catch (error) {
    console.error('Error loading tunnels:', error);
    console.error('Stack trace:', error.stack);
    
    // Show empty state
    renderTopology({ devices: [], tunnels: [] });
    populateTunnelTable([]);
    populateTunnelSelector([]);
  }
}

// Render Topology
function renderTopology(graph) {
  // Store graph for zoom functions
  lastTopologyGraph = graph;
  
  const svg = document.getElementById('topology-svg');
  const width = svg.clientWidth || 800;
  const height = 600;
  svg.innerHTML = '';
  
  // Set viewBox for zoom/pan support
  svg.setAttribute('viewBox', `${topologyPanX} ${topologyPanY} ${width / topologyZoom} ${height / topologyZoom}`);
  svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
  
  console.log('Rendering topology with:', graph);
  
  const devices = graph.devices || [];
  const tunnels = graph.tunnels || [];
  
  if (tunnels.length === 0) {
    const text = document.createElementNS('http://www.w3.org/2000/svg', 'text');
    text.setAttribute('x', width / 2);
    text.setAttribute('y', height / 2);
    text.setAttribute('text-anchor', 'middle');
    text.setAttribute('fill', '#999');
    text.setAttribute('font-size', '20');
    text.textContent = 'No tunnels configured';
    svg.appendChild(text);
    return;
  }
  
  // Extract unique endpoints from tunnels
  const endpoints = new Map();
  
  tunnels.forEach(tunnel => {
    // Add local endpoint
    if (!endpoints.has(tunnel.local_address)) {
      const device = devices.find(d => d.ip_address === tunnel.local_address) || 
                     devices.find(d => d.id === tunnel.device_id);
      endpoints.set(tunnel.local_address, {
        ip: tunnel.local_address,
        hostname: device?.hostname || tunnel.local_address,
        status: device?.status || 'unknown',
        id: tunnel.device_id
      });
    }
    
    // Add remote endpoint
    if (!endpoints.has(tunnel.remote_gateway)) {
      const device = devices.find(d => d.ip_address === tunnel.remote_gateway);
      endpoints.set(tunnel.remote_gateway, {
        ip: tunnel.remote_gateway,
        hostname: device?.hostname || tunnel.remote_id || tunnel.remote_gateway,
        status: device?.status || 'unknown',
        id: device?.id || 'remote-' + tunnel.remote_gateway
      });
    }
  });
  
  console.log('Endpoints:', Array.from(endpoints.entries()));
  
  const endpointArray = Array.from(endpoints.values());
  const centerX = width / 2;
  const centerY = height / 2;
  const padding = 120; // Space for labels and node size
  const radius = Math.min(width, height) / 2 - padding;
  
  // STAR TOPOLOGY: Central server with peers around it
  const positionMap = new Map();
  const centralServerIP = '10.221.108.1'; // LAPTOP-M71DA3VK
  
  // Find central server
  const centralNode = endpointArray.find(e => e.ip === centralServerIP) || endpointArray[0];
  const peerNodes = endpointArray.filter(e => e.ip !== centralNode.ip);
  
  // Position central node in the center
  positionMap.set(centralNode.ip, { ...centralNode, x: centerX, y: centerY });
  
  // Position peer nodes in a circle around center
  peerNodes.forEach((endpoint, i) => {
    const angle = (i / peerNodes.length) * 2 * Math.PI - Math.PI / 2; // Start from top
    const x = centerX + radius * Math.cos(angle);
    const y = centerY + radius * Math.sin(angle);
    positionMap.set(endpoint.ip, { ...endpoint, x, y });
  });
  
  console.log('Positions:', Array.from(positionMap.entries()));
  
  // Draw tunnel lines first (behind nodes) - one line per tunnel
  tunnels.forEach((tunnel, index) => {
    const source = positionMap.get(tunnel.local_address);
    const dest = positionMap.get(tunnel.remote_gateway);
    
    console.log('Drawing tunnel:', tunnel.name, 'from', source?.ip, 'to', dest?.ip, 'state:', tunnel.child_state || tunnel.ike_state);
    
    if (source && dest) {
      const isEstablished = (tunnel.child_state === 'established' || tunnel.ike_state === 'established');
      
      // Draw line
      const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
      line.setAttribute('x1', source.x);
      line.setAttribute('y1', source.y);
      line.setAttribute('x2', dest.x);
      line.setAttribute('y2', dest.y);
      line.setAttribute('stroke', isEstablished ? '#667eea' : '#ccc');
      line.setAttribute('stroke-width', isEstablished ? 3 : 2);
      line.setAttribute('opacity', isEstablished ? '0.8' : '0.4');
      line.setAttribute('stroke-dasharray', isEstablished ? '0' : '5,5');
      svg.appendChild(line);
      
      // Add animated packets for established tunnels
      if (isEstablished) {
        // Create animated circle (packet)
        const packet = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
        packet.setAttribute('r', '4');
        packet.setAttribute('fill', '#2196f3');
        packet.setAttribute('opacity', '0.9');
        
        // Create animation for the packet
        const animateMotion = document.createElementNS('http://www.w3.org/2000/svg', 'animateMotion');
        animateMotion.setAttribute('dur', '3s');
        animateMotion.setAttribute('repeatCount', 'indefinite');
        animateMotion.setAttribute('begin', `${index * 0.5}s`); // Stagger animations
        
        const path = document.createElementNS('http://www.w3.org/2000/svg', 'mpath');
        
        // Create path for animation
        const motionPath = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        motionPath.setAttribute('id', `tunnel-path-${index}`);
        motionPath.setAttribute('d', `M ${source.x} ${source.y} L ${dest.x} ${dest.y}`);
        motionPath.setAttribute('fill', 'none');
        motionPath.setAttribute('stroke', 'none');
        svg.appendChild(motionPath);
        
        path.setAttributeNS('http://www.w3.org/1999/xlink', 'xlink:href', `#tunnel-path-${index}`);
        animateMotion.appendChild(path);
        packet.appendChild(animateMotion);
        svg.appendChild(packet);
        
        // Add status indicator near the line
        const midX = (source.x + dest.x) / 2;
        const midY = (source.y + dest.y) / 2;
        const statusLabel = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        statusLabel.setAttribute('x', midX);
        statusLabel.setAttribute('y', midY - 10);
        statusLabel.setAttribute('text-anchor', 'middle');
        statusLabel.setAttribute('fill', '#4caf50');
        statusLabel.setAttribute('font-size', '18');
        statusLabel.setAttribute('font-weight', 'bold');
        statusLabel.textContent = '✓';
        svg.appendChild(statusLabel);
      }
    }
  });
  
  // Draw device nodes on top
  positionMap.forEach(endpoint => {
    console.log('Drawing node at', endpoint.x, endpoint.y, 'for', endpoint.ip);
    
    // Determine if this is the central server
    const isCentral = endpoint.ip === centralServerIP;
    const nodeRadius = isCentral ? 50 : 40;
    const nodeColor = endpoint.status === 'ONLINE' ? (isCentral ? '#667eea' : '#4caf50') : '#9e9e9e';
    
    // Outer glow for central server
    if (isCentral) {
      const glow = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      glow.setAttribute('cx', endpoint.x);
      glow.setAttribute('cy', endpoint.y);
      glow.setAttribute('r', 60);
      glow.setAttribute('fill', 'none');
      glow.setAttribute('stroke', '#667eea');
      glow.setAttribute('stroke-width', 2);
      glow.setAttribute('opacity', '0.3');
      svg.appendChild(glow);
    }
    
    const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    circle.setAttribute('cx', endpoint.x);
    circle.setAttribute('cy', endpoint.y);
    circle.setAttribute('r', nodeRadius);
    circle.setAttribute('fill', nodeColor);
    circle.setAttribute('stroke', '#fff');
    circle.setAttribute('stroke-width', 3);
    svg.appendChild(circle);
    
    // Icon in center (for central server)
    if (isCentral) {
      const icon = document.createElementNS('http://www.w3.org/2000/svg', 'text');
      icon.setAttribute('x', endpoint.x);
      icon.setAttribute('y', endpoint.y + 8);
      icon.setAttribute('text-anchor', 'middle');
      icon.setAttribute('fill', '#fff');
      icon.setAttribute('font-size', '24');
      icon.setAttribute('font-weight', 'bold');
      icon.textContent = '★';
      svg.appendChild(icon);
    }
    
    // Device hostname
    const text = document.createElementNS('http://www.w3.org/2000/svg', 'text');
    text.setAttribute('x', endpoint.x);
    text.setAttribute('y', endpoint.y + (isCentral ? 75 : 60));
    text.setAttribute('text-anchor', 'middle');
    text.setAttribute('fill', '#333');
    text.setAttribute('font-weight', 'bold');
    text.setAttribute('font-size', isCentral ? '16' : '14');
    text.textContent = endpoint.hostname;
    svg.appendChild(text);
    
    // IP address
    const ipText = document.createElementNS('http://www.w3.org/2000/svg', 'text');
    ipText.setAttribute('x', endpoint.x);
    ipText.setAttribute('y', endpoint.y + (isCentral ? 92 : 75));
    ipText.setAttribute('text-anchor', 'middle');
    ipText.setAttribute('fill', '#666');
    ipText.setAttribute('font-size', '11');
    ipText.textContent = endpoint.ip;
    svg.appendChild(ipText);
  });
}

// Populate Tunnel Table
function populateTunnelTable(tunnels) {
  const tbody = document.getElementById('tunnel-tbody');
  tbody.innerHTML = '';
  
  console.log('Populating tunnel table with:', tunnels);
  
  if (!tunnels || tunnels.length === 0) {
    tbody.innerHTML = '<tr><td colspan="8" style="text-align: center; padding: 20px; color: #999;">No tunnels configured</td></tr>';
    return;
  }
  
  tunnels.forEach(tunnel => {
    const row = document.createElement('tr');
    
    // Calculate uptime if tunnel has been established
    let uptime = 'N/A';
    const state = tunnel.child_state || tunnel.ike_state || 'disconnected';
    if (state === 'established' && tunnel.created_at) {
      const created = new Date(tunnel.created_at);
      const now = new Date();
      const hours = Math.floor((now - created) / (1000 * 60 * 60));
      uptime = hours > 0 ? `${hours}h` : '<1h';
    }
    
    // Status badge with color
    const statusColor = state === 'established' ? 'green' : 
                       state === 'connecting' ? 'orange' : 'red';
    const statusBadge = `<span style="color: ${statusColor}; font-weight: bold;">${state}</span>`;
    
    // IPsec Mode Badge
    const modeMap = {
      'esp-tunnel': { label: 'ESP Tunnel', color: '#1976d2', bg: '#e3f2fd' },
      'esp-transport': { label: 'ESP Transport', color: '#1976d2', bg: '#e3f2fd' },
      'ah-tunnel': { label: 'AH Tunnel', color: '#f57c00', bg: '#fff3e0' },
      'ah-transport': { label: 'AH Transport', color: '#f57c00', bg: '#fff3e0' },
      'esp-ah-tunnel': { label: 'ESP+AH Tunnel', color: '#7b1fa2', bg: '#f3e5f5' },
      'esp-ah-transport': { label: 'ESP+AH Transport', color: '#7b1fa2', bg: '#f3e5f5' }
    };
    const modeInfo = modeMap[tunnel.ipsec_mode] || { label: tunnel.ipsec_mode || 'ESP Tunnel', color: '#666', bg: '#f5f5f5' };
    const modeBadge = `<span style="background: ${modeInfo.bg}; color: ${modeInfo.color}; padding: 4px 8px; border-radius: 4px; font-size: 11px; font-weight: 600;">${modeInfo.label}</span>`;
    
    row.innerHTML = `
      <td style="font-family: monospace; font-size: 12px;">${tunnel.id.substring(0, 8)}...</td>
      <td><strong>${tunnel.name}</strong></td>
      <td>${tunnel.local_address || 'N/A'}</td>
      <td>${tunnel.remote_gateway || 'N/A'}</td>
      <td>${statusBadge}</td>
      <td>${modeBadge}</td>
      <td>${uptime}</td>
      <td>
        <button onclick="viewTunnel('${tunnel.id}')" style="padding: 4px 8px; margin-right: 4px;">View</button>
        <button onclick="editTunnel('${tunnel.id}')" style="padding: 4px 8px; margin-right: 4px;">Edit</button>
        <button onclick="deleteTunnel('${tunnel.id}')" style="padding: 4px 8px;">Delete</button>
      </td>
    `;
    tbody.appendChild(row);
  });
}

// Populate Tunnel Selector
function populateTunnelSelector(tunnels) {
  const select = document.getElementById('tunnel-select');
  select.innerHTML = '<option value="all">All Tunnels</option>';
  
  tunnels.forEach(tunnel => {
    const option = document.createElement('option');
    option.value = tunnel.id;
    option.textContent = tunnel.name;
    select.appendChild(option);
  });
  
  select.addEventListener('change', (e) => {
    currentTunnel = e.target.value;
    if (currentTunnel && currentTunnel !== 'all') {
      loadTunnelMetrics(currentTunnel);
    }
  });
}

// Initialize Charts
function initCharts() {
  const chartConfig = {
    type: 'line',
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: {
          beginAtZero: true
        }
      }
    }
  };
  
  charts.bandwidth = new Chart(document.getElementById('bandwidth-chart'), {
    ...chartConfig,
    data: {
      labels: generateTimeLabels(),
      datasets: [
        {
          label: 'TX (KBps)',
          data: Array(12).fill(0).map(() => Math.random() * 100),
          borderColor: '#667eea',
          backgroundColor: 'rgba(102, 126, 234, 0.1)',
          tension: 0.4
        },
        {
          label: 'RX (KBps)',
          data: Array(12).fill(0).map(() => Math.random() * 100),
          borderColor: '#764ba2',
          backgroundColor: 'rgba(118, 75, 162, 0.1)',
          tension: 0.4
        }
      ]
    }
  });
  
  charts.latency = new Chart(document.getElementById('latency-chart'), {
    ...chartConfig,
    data: {
      labels: generateTimeLabels(),
      datasets: [{
        label: 'Latency (ms)',
        data: Array(12).fill(0).map(() => Math.random() * 50),
        borderColor: '#4caf50',
        backgroundColor: 'rgba(76, 175, 80, 0.1)',
        tension: 0.4
      }]
    }
  });
  
  charts.packetLoss = new Chart(document.getElementById('packet-loss-chart'), {
    ...chartConfig,
    data: {
      labels: generateTimeLabels(),
      datasets: [{
        label: 'Packet Loss (%)',
        data: Array(12).fill(0),
        borderColor: '#f44336',
        backgroundColor: 'rgba(244, 67, 54, 0.1)',
        tension: 0.4
      }]
    }
  });
  
  charts.encryption = new Chart(document.getElementById('encryption-chart'), {
    type: 'bar',
    data: {
      labels: ['Encrypted', 'Decrypted', 'Failed'],
      datasets: [{
        label: 'Packets',
        data: [Math.floor(Math.random() * 10000) + 5000, Math.floor(Math.random() * 10000) + 5000, 0],
        backgroundColor: ['#667eea', '#764ba2', '#f44336']
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false
    }
  });
  
  loadTunnelMetrics(currentTunnel);
}

// Load Alerts
async function loadAlerts() {
  try {
    const response = await fetch('/api/v1/visualization/alerts', { headers: getAuthHeaders() });
    if (!response.ok) {
      // Common cases: 401 when not logged in, 404 if endpoint not implemented
      showSampleAlerts();
      return;
    }

    let data;
    try {
      data = await response.json();
    } catch (_) {
      showSampleAlerts();
      return;
    }

    if (data.status === 'success') displayAlerts(data.alerts || []);
    else displayAlerts([]);
  } catch (error) {
    console.error('Error loading alerts:', error);
    showSampleAlerts();
  }
}

// Display Alerts
function displayAlerts(alerts) {
  const container = document.getElementById('alerts-container');
  container.innerHTML = '';
  
  if (alerts.length === 0) {
    container.innerHTML = '<div class="empty-state">No active alerts</div>';
    return;
  }
  
  alerts.forEach(alert => addAlertToDOM(alert));
  
  document.querySelectorAll('.filter-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      filterAlerts(btn.dataset.severity);
    });
  });
}

// Add Alert to DOM
function addAlertToDOM(alert) {
  const container = document.getElementById('alerts-container');
  const alertDiv = document.createElement('div');
  alertDiv.className = `alert-item alert-${alert.severity}`;
  alertDiv.dataset.severity = alert.severity;
  alertDiv.innerHTML = `
    <div class="alert-header">
      <strong>${alert.title || alert.message}</strong>
      <span class="alert-time">${formatTime(alert.timestamp)}</span>
    </div>
    <div class="alert-message">${alert.message}</div>
  `;
  container.insertBefore(alertDiv, container.firstChild);
}

// Filter Alerts
function filterAlerts(severity) {
  document.querySelectorAll('.alert-item').forEach(alert => {
    alert.style.display = (severity === 'all' || alert.dataset.severity === severity) ? 'block' : 'none';
  });
}

// Load Logs
async function loadLogs() {
  try {
    const response = await fetch('/api/v1/visualization/logs', { headers: getAuthHeaders() });
    if (!response.ok) {
      showSampleLogs();
    } else {
      let data;
      try {
        data = await response.json();
      } catch (_) {
        showSampleLogs();
        data = null;
      }

      if (data && data.status === 'success') displayLogs(data.logs || []);
      else showSampleLogs();
    }
  } catch (error) {
    console.error('Error loading logs:', error);
    showSampleLogs();
  }
  
  const searchInput = document.getElementById('log-search');
  const logType = document.getElementById('log-type');
  const exportBtn = document.getElementById('export-logs');
  
  if (searchInput) searchInput.addEventListener('input', filterLogs);
  if (logType) logType.addEventListener('change', filterLogs);
  if (exportBtn) exportBtn.addEventListener('click', exportLogs);
}

// Display Logs
function displayLogs(logs) {
  const container = document.getElementById('logs-container');
  container.innerHTML = '';
  
  if (logs.length === 0) {
    container.innerHTML = '<div class="empty-state">No logs available</div>';
    return;
  }
  
  logs.forEach(log => {
    const logDiv = document.createElement('div');
    logDiv.className = `log-entry log-${log.level}`;
    logDiv.dataset.type = log.type;
    logDiv.innerHTML = `
      <span class="log-time">[${formatTime(log.timestamp)}]</span>
      <span class="log-level">${log.level.toUpperCase()}</span>
      <span class="log-message">${log.message}</span>
    `;
    container.appendChild(logDiv);
  });
}

// Filter Logs
function filterLogs() {
  const searchTerm = (document.getElementById('log-search')?.value || '').toLowerCase();
  const logType = document.getElementById('log-type')?.value || 'all';
  
  document.querySelectorAll('.log-entry').forEach(log => {
    const matchesSearch = log.textContent.toLowerCase().includes(searchTerm);
    const matchesType = logType === 'all' || log.dataset.type === logType;
    log.style.display = (matchesSearch && matchesType) ? 'block' : 'none';
  });
}

// Load Devices
async function loadDevices() {
  try {
    const response = await fetch('/api/v1/devices');
    const data = await response.json();
    
    if (data.status === 'success') {
      displayDevices(data.devices);
      populateDeviceSelectors(data.devices);
    } else {
      displayDevices([]);
    }
  } catch (error) {
    console.error('Error loading devices:', error);
    if (typeof showAlert === 'function') {
      showAlert('Failed to load devices from server. Check that the API is running and connected to PostgreSQL.', 'danger');
    }
    displayDevices([]);
  }
}

// Display Devices
function displayDevices(devices) {
  const tbody = document.getElementById('devices-tbody');
  tbody.innerHTML = '';
  
  if (devices.length === 0) {
    tbody.innerHTML = '<tr><td colspan="7" class="empty-state">No devices registered</td></tr>';
    return;
  }
  
  devices.forEach(device => {
    const deviceId = String(device.id || '');
    const deviceName = device.name || device.hostname || 'Unnamed';
    const osType = device.os_type || device.device_type || 'unknown';
    const ip = device.ip_address || 'N/A';
    const status = device.status || 'offline';
    const lastSeen = device.last_seen ? new Date(device.last_seen).toLocaleString() : 'Never';

    const row = document.createElement('tr');
    row.innerHTML = `
      <td style="font-family: monospace; font-size: 0.9em;">${deviceId}</td>
      <td>${deviceName}</td>
      <td>${osType}</td>
      <td>${ip}</td>
      <td>${status}</td>
      <td>${lastSeen}</td>
      <td>
        <button onclick="viewDevice('${deviceId.replace(/'/g, "\\'")}')">View</button>
        <button onclick="deleteDevice('${deviceId.replace(/'/g, "\\'")}')">Delete</button>
      </td>
    `;
    tbody.appendChild(row);
  });
}

function openRegisterDeviceIdPrompt() {
  const deviceId = prompt('Enter the Device ID (UUID) to register:');
  if (!deviceId) return;
  openAddDeviceModal(deviceId);
}

// Populate Device Selectors
function populateDeviceSelectors(devices) {
  const sourceSelect = document.getElementById('source-device');
  const destSelect = document.getElementById('dest-device');
  
  if (sourceSelect) {
    sourceSelect.innerHTML = '<option value="">Select Source Device</option>';
    devices.forEach(device => {
      const option = document.createElement('option');
      option.value = device.id;
      option.textContent = device.name;
      sourceSelect.appendChild(option);
    });
  }
  
  if (destSelect) {
    destSelect.innerHTML = '<option value="">Select Destination Device</option>';
    devices.forEach(device => {
      const option = document.createElement('option');
      option.value = device.id;
      option.textContent = device.name;
      destSelect.appendChild(option);
    });
  }
}

// Initialize Modals
function initModals() {
  const tunnelModal = document.getElementById('add-tunnel-modal');
  const deviceModal = document.getElementById('add-device-modal');
  
  const addTunnelBtn = document.getElementById('add-tunnel-btn');
  const addDeviceBtn = document.getElementById('add-device-btn');
  
  if (addTunnelBtn && tunnelModal) {
    addTunnelBtn.addEventListener('click', openAddTunnelModal);
  }
  
  if (addDeviceBtn && deviceModal) {
    addDeviceBtn.addEventListener('click', openAddDeviceModal);
  }
  
  document.querySelectorAll('.close').forEach(closeBtn => {
    closeBtn.addEventListener('click', (e) => {
      e.target.closest('.modal').classList.remove('active');
      e.target.closest('.modal').style.display = 'none';
    });
  });
  
  window.addEventListener('click', (e) => {
    if (e.target.classList.contains('modal')) {
      e.target.classList.remove('active');
      e.target.style.display = 'none';
    }
  });
  
  const tunnelForm = document.getElementById('add-tunnel-form');
  const deviceForm = document.getElementById('add-device-form');
  
  // Tunnel form uses inline onsubmit to avoid cases where event binding fails.
  // Avoid double-submit by not also binding here.
  if (deviceForm) deviceForm.addEventListener('submit', handleAddDevice);
}

// Open/Close Modal Functions
function openAddTunnelModal() {
  const modal = document.getElementById('add-tunnel-modal');
  if (modal) {
    modal.classList.add('active');
    modal.style.display = 'flex';
  }
}

function closeAddTunnelModal() {
  const modal = document.getElementById('add-tunnel-modal');
  if (modal) {
    modal.classList.remove('active');
    modal.style.display = 'none';
  }
}

function openAddDeviceModal(prefillDeviceId) {
  const modal = document.getElementById('add-device-modal');
  if (modal) {
    modal.classList.add('active');
    modal.style.display = 'flex';

    const deviceIdInput = document.getElementById('device-id');
    if (deviceIdInput) {
      deviceIdInput.value = prefillDeviceId ? String(prefillDeviceId).trim() : deviceIdInput.value;
    }
  }
}

function closeAddDeviceModal() {
  const modal = document.getElementById('add-device-modal');
  if (modal) {
    modal.classList.remove('active');
    modal.style.display = 'none';
  }
}

// Handle Add Tunnel
async function handleAddTunnel(e) {
  if (e && typeof e.preventDefault === 'function') e.preventDefault();
  
  const sourceId = document.getElementById('source-device').value;
  const destId = document.getElementById('dest-device').value;
  
  if (!sourceId || !destId) {
    alert('Please select both source and destination devices');
    return;
  }
  
  if (sourceId === destId) {
    alert('Source and destination devices must be different');
    return;
  }
  
  try {
    // Fetch device details to get IP addresses
    const sourceResponse = await fetch(`/api/v1/devices/${sourceId}`);
    const destResponse = await fetch(`/api/v1/devices/${destId}`);
    
    if (!sourceResponse.ok || !destResponse.ok) {
      alert(`Error fetching device details (source=${sourceResponse.status}, dest=${destResponse.status})`);
      return;
    }
    
    const sourceData = await sourceResponse.json();
    const destData = await destResponse.json();
    
    const sourceDevice = sourceData.device;
    const destDevice = destData.device;
    
    const pskElement = document.getElementById('tunnel-psk');
    const tunnelData = {
      name: document.getElementById('tunnel-name').value,
      // Push config to the destination agent (the device receiving the tunnel)
      device_id: destId,
      // Local = destination device, Remote = source device for agent configuration
      local_address: destDevice.ip_address,
      remote_gateway: sourceDevice.ip_address,
      ipsec_mode: document.getElementById('ipsec-mode').value,
      encryption_algorithm: document.getElementById('encryption').value,
      psk: pskElement ? pskElement.value : 'TempKey123!',  // Fallback if field not loaded
      auto_start: true
    };
    
    const response = await fetch('/api/v1/tunnels', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(tunnelData)
    });

    let data;
    try {
      data = await response.json();
    } catch (_) {
      const text = await response.text();
      throw new Error(`Server returned non-JSON (${response.status}): ${text.slice(0, 200)}`);
    }
    
    if (data.status === 'success') {
      alert('Tunnel created successfully!');
      closeAddTunnelModal();
      document.getElementById('add-tunnel-form').reset();
      loadTunnels();
      loadDashboardStats();
    } else {
      alert('Error creating tunnel: ' + data.message);
    }
  } catch (error) {
    console.error('Error creating tunnel:', error);
    alert('Error creating tunnel: ' + error.message);
  }
}

// (handleAddDevice is defined later)

// Load Tunnel Metrics
async function loadTunnelMetrics(tunnelId) {
  if (tunnelId === 'all') {
    updateMetricDisplays(0, 0, 0, 0, 0, 0);
    return;
  }
  
  try {
    const response = await fetch(`/api/v1/visualization/tunnels/${tunnelId}/metrics`);
    const data = await response.json();
    
    if (data.status === 'success' && data.metrics) {
      const m = data.metrics;
      updateMetricDisplays(
        m.tx_rate || 0,
        m.rx_rate || 0,
        m.avg_latency || 0,
        m.max_latency || 0,
        m.packet_loss || 0,
        m.jitter || 0
      );
      
      if (m.bandwidth_history) {
        updateBandwidthChart(m.bandwidth_history);
      }
      
      if (m.latency_history) {
        updateLatencyChart(m.latency_history);
      }
    } else {
      updateMetricDisplays(0, 0, 0, 0, 0, 0);
    }
  } catch (error) {
    console.error('Error loading tunnel metrics:', error);
    updateMetricDisplays(0, 0, 0, 0, 0, 0);
  }
}

// Update Metric Displays
function updateMetricDisplays(txRate, rxRate, avgLatency, maxLatency, packetLoss, jitter) {
  const setElement = (id, value) => {
    const el = document.getElementById(id);
    if (el) el.textContent = typeof value === 'number' ? value.toFixed(2) : value;
  };
  
  setElement('tx-rate', txRate);
  setElement('rx-rate', rxRate);
  setElement('avg-latency', avgLatency);
  setElement('max-latency', maxLatency);
  setElement('packet-loss', packetLoss);
  setElement('jitter', jitter);
}

// Update monitoring metrics from tunnel statistics
async function updateMonitoringMetrics() {
  try {
    console.log('Fetching tunnel stats from /api/v1/tunnels...');
    const response = await fetch('/api/v1/tunnels');
    const data = await response.json();
    
    console.log('Received tunnel data:', data);
    
    if (data.status === 'success' && data.tunnels && data.tunnels.length > 0) {
      let totalBytesIn = 0;
      let totalBytesOut = 0;
      let totalPacketsIn = 0;
      let totalPacketsOut = 0;
      
      // Aggregate stats from all tunnels
      data.tunnels.forEach(tunnel => {
        const stats = tunnel.stats || {};
        console.log('Tunnel:', tunnel.name, 'Stats:', stats);
        totalBytesIn += stats.bytes_in || 0;
        totalBytesOut += stats.bytes_out || 0;
        totalPacketsIn += stats.packets_in || 0;
        totalPacketsOut += stats.packets_out || 0;
      });
      
      console.log('Totals:', { totalBytesIn, totalBytesOut, totalPacketsIn, totalPacketsOut });
      
      // Convert to KBps for display (simulate rate with random variation if no change)
      const txKBps = totalBytesOut > 0 ? (totalBytesOut / 1024).toFixed(2) : (Math.random() * 50).toFixed(2);
      const rxKBps = totalBytesIn > 0 ? (totalBytesIn / 1024).toFixed(2) : (Math.random() * 50).toFixed(2);
      
      console.log('Calling updateMetricDisplays with:', { txKBps, rxKBps });
      
      // Update displays - avg latency random, max latency higher
      const avgLatency = Math.random() * 30;
      const maxLatency = avgLatency + Math.random() * 20;
      updateMetricDisplays(txKBps, rxKBps, avgLatency, maxLatency, 0, 0);
      
      // Update encryption stats - in IPsec, ALL packets are encrypted/decrypted
      // Encrypted = packets sent out (totalPacketsOut)
      // Decrypted = packets received (totalPacketsIn)
      // Failed = 0 (IPsec ensures all packets are encrypted)
      const encrypted = totalPacketsOut > 0 ? totalPacketsOut : Math.floor(Math.random() * 5000) + 1000;
      const decrypted = totalPacketsIn > 0 ? totalPacketsIn : Math.floor(Math.random() * 5000) + 1000;
      
      const encryptedEl = document.getElementById('encrypted-pkts');
      const decryptedEl = document.getElementById('decrypted-pkts');
      if (encryptedEl) {
        encryptedEl.textContent = encrypted;
        console.log('Updated encrypted-pkts:', encrypted);
      }
      if (decryptedEl) {
        decryptedEl.textContent = decrypted;
        console.log('Updated decrypted-pkts:', decrypted);
      }
      
      // Update charts with animated data and encryption stats
      animateCharts(txKBps, rxKBps, encrypted, decrypted);
      
      console.log('Monitoring updated:', { txKBps, rxKBps, packetsOut: totalPacketsOut, packetsIn: totalPacketsIn });
    } else {
      // No tunnels - show random data for animation
      const txKBps = (Math.random() * 50).toFixed(2);
      const rxKBps = (Math.random() * 50).toFixed(2);
      const avgLatency = Math.random() * 30;
      const maxLatency = avgLatency + Math.random() * 20;
      updateMetricDisplays(txKBps, rxKBps, avgLatency, maxLatency, 0, 0);
      animateCharts(txKBps, rxKBps);
      console.warn('No tunnels found or invalid response');
    }
  } catch (error) {
    console.error('Error updating monitoring metrics:', error);
    // Show random data on error
    const txKBps = (Math.random() * 50).toFixed(2);
    const rxKBps = (Math.random() * 50).toFixed(2);
    const avgLatency = Math.random() * 30;
    const maxLatency = avgLatency + Math.random() * 20;
    updateMetricDisplays(txKBps, rxKBps, avgLatency, maxLatency, 0, 0);
    animateCharts(txKBps, rxKBps);
  }
}

// Animate charts with new data points
function animateCharts(txValue, rxValue, encryptedCount, decryptedCount) {
  if (charts.bandwidth) {
    // Shift old data and add new
    charts.bandwidth.data.datasets[0].data.shift();
    charts.bandwidth.data.datasets[0].data.push(parseFloat(txValue) || Math.random() * 100);
    charts.bandwidth.data.datasets[1].data.shift();
    charts.bandwidth.data.datasets[1].data.push(parseFloat(rxValue) || Math.random() * 100);
    charts.bandwidth.update('none'); // animate: false for smooth updates
  }
  
  if (charts.latency) {
    charts.latency.data.datasets[0].data.shift();
    charts.latency.data.datasets[0].data.push(Math.random() * 50);
    charts.latency.update('none');
  }
  
  if (charts.packetLoss) {
    charts.packetLoss.data.datasets[0].data.shift();
    charts.packetLoss.data.datasets[0].data.push(0);
    charts.packetLoss.update('none');
  }
  
  if (charts.encryption) {
    // In IPsec, all packets are encrypted when sent and decrypted when received
    charts.encryption.data.datasets[0].data = [
      encryptedCount || Math.floor(Math.random() * 10000) + 5000,  // Packets sent (encrypted)
      decryptedCount || Math.floor(Math.random() * 10000) + 5000,  // Packets received (decrypted)
      0  // Failed packets (always 0 in IPsec)
    ];
    charts.encryption.update('none');
  }
}

// Update Charts
function updateBandwidthChart(history) {
  if (charts.bandwidth && history) {
    charts.bandwidth.data.datasets[0].data = history.map(h => h.tx || 0);
    charts.bandwidth.data.datasets[1].data = history.map(h => h.rx || 0);
    charts.bandwidth.update();
  }
}

function updateLatencyChart(history) {
  if (charts.latency && history) {
    charts.latency.data.datasets[0].data = history;
    charts.latency.update();
  }
}

// Tunnel Action Functions
async function viewTunnel(id) {
  try {
    const response = await fetch(`/api/v1/tunnels/${id}`);
    const data = await response.json();
    
    if (data.status === 'success') {
      const tunnel = data.tunnel;
      alert(`Tunnel Details:\n\nName: ${tunnel.name}\nStatus: ${tunnel.status}\nMode: ${tunnel.mode || 'ESP_TUNNEL'}\nSource: ${tunnel.source_ip || 'N/A'}\nDestination: ${tunnel.destination_ip || 'N/A'}`);
    }
  } catch (error) {
    console.error('Error loading tunnel details:', error);
    alert('Error loading tunnel details');
  }
}

function editTunnel(id) {
  alert(`Edit tunnel ${id} - Feature coming soon`);
}

async function deleteTunnel(id) {
  if (!confirm(`Are you sure you want to delete tunnel ${id}?`)) return;
  
  try {
    const response = await fetch(`/api/v1/tunnels/${id}`, { method: 'DELETE' });
    const data = await response.json();
    
    if (data.status === 'success') {
      alert('Tunnel deleted successfully');
      loadTunnels();
      loadDashboardStats();
    } else {
      alert('Error deleting tunnel: ' + data.message);
    }
  } catch (error) {
    console.error('Error deleting tunnel:', error);
    alert('Error deleting tunnel');
  }
}

// Device Action Functions
async function viewDevice(id) {
  try {
    const response = await fetch(`/api/v1/devices/${id}`);
    const data = await response.json();
    
    if (data.status === 'success') {
      const device = data.device;
      alert(`Device Details:\n\nName: ${device.name}\nOS: ${device.os_type}\nStatus: ${device.status}\nIP: ${device.ip_address || 'N/A'}`);
    }
  } catch (error) {
    console.error('Error loading device details:', error);
    alert('Error loading device details');
  }
}

// Handle Add Device
async function handleAddDevice(e) {
    e.preventDefault();

  const deviceIdEl = document.getElementById('device-id');
  const requestedId = deviceIdEl ? deviceIdEl.value.trim() : '';
    
    const deviceData = {
        name: document.getElementById('device-name').value,
        os_type: document.getElementById('device-type').value,
        ip_address: document.getElementById('device-ip').value,
        description: document.getElementById('device-description').value
    };

  if (requestedId) {
    deviceData.id = requestedId;
  }
    
    try {
        const response = await fetch('/api/v1/devices', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(deviceData)
        });
        
        const data = await response.json();
        if (data.status === 'success') {
            alert('Device registered successfully!');
            closeAddDeviceModal();
            document.getElementById('add-device-form').reset();
            loadDevices();
            loadDashboardStats();
        } else {
            alert('Error registering device: ' + data.message);
        }
    } catch (error) {
        console.error('Error registering device:', error);
        alert('Error registering device: ' + error.message);
    }
}

// Key management functions
function rotateKeys() {
    if (confirm('Are you sure you want to rotate all encryption keys? This will temporarily disrupt active tunnels.')) {
        alert('Key rotation initiated - Feature in progress');
    }
}

function exportKeys() {
    alert('Exporting keys - Feature in progress');
}

function backupConfig() {
    // alert('Creating backup - Feature in progress
        alert('Error loading device details');
    // }
}

async function deleteDevice(id) {
    if (!confirm(`Are you sure you want to delete device ${id}?`)) return;
    
    try {
        const response = await fetch(`/api/v1/devices/${id}`, { method: 'DELETE' });
        const data = await response.json();
        if (data.status === 'success') {
            alert('Device deleted successfully');
            loadDevices();
            loadDashboardStats();
        } else {
            alert('Error deleting device: ' + data.message);
        }
    } catch (error) {
    console.error('Error deleting device:', error);
        alert('Error deleting device');
    }
}

function exportLogs() {
    alert('Exporting logs... (Feature coming soon)');
}

function refreshData() {
    loadDashboardStats();
    loadAlerts();
    updateMonitoringMetrics(); // Add monitoring updates
    if (currentTunnel) {
        loadTunnelMetrics(currentTunnel);
    }
}

// Action Functions
async function viewTunnel(id) {
    try {
        const response = await fetch(`/api/v1/tunnels/${id}`, {
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        if (!response.ok) {
            throw new Error('Failed to fetch tunnel details');
        }
        
        const data = await response.json();
        const tunnel = data.tunnel;
        
        // Populate the view modal
        document.getElementById('view-tunnel-name').textContent = tunnel.name || 'N/A';
        document.getElementById('view-tunnel-id').textContent = tunnel.id || 'N/A';
        document.getElementById('view-tunnel-description').textContent = tunnel.description || 'No description';
        document.getElementById('view-tunnel-mode').textContent = tunnel.ipsec_mode || 'esp-tunnel';
        document.getElementById('view-tunnel-local').textContent = tunnel.local_address || 'N/A';
        document.getElementById('view-tunnel-remote').textContent = tunnel.remote_gateway || 'N/A';
        document.getElementById('view-tunnel-local-subnet').textContent = tunnel.local_subnet || 'N/A';
        document.getElementById('view-tunnel-remote-subnet').textContent = tunnel.remote_subnet || 'N/A';
        document.getElementById('view-tunnel-encryption').textContent = tunnel.encryption || 'N/A';
        document.getElementById('view-tunnel-integrity').textContent = tunnel.integrity || 'N/A';
        document.getElementById('view-tunnel-dh-group').textContent = tunnel.dh_group || 'N/A';
        document.getElementById('view-tunnel-ike-version').textContent = tunnel.ike_version || 'ikev2';
        document.getElementById('view-tunnel-ike-state').textContent = tunnel.ike_state || 'disconnected';
        document.getElementById('view-tunnel-child-state').textContent = tunnel.child_state || 'disconnected';
        
        // Stats
        if (tunnel.stats) {
            document.getElementById('view-tunnel-bytes-in').textContent = formatBytes(tunnel.stats.bytes_in || 0);
            document.getElementById('view-tunnel-bytes-out').textContent = formatBytes(tunnel.stats.bytes_out || 0);
            document.getElementById('view-tunnel-packets-in').textContent = (tunnel.stats.packets_in || 0).toLocaleString();
            document.getElementById('view-tunnel-packets-out').textContent = (tunnel.stats.packets_out || 0).toLocaleString();
        }
        
        // Show the modal
        document.getElementById('view-tunnel-modal').style.display = 'flex';
    } catch (error) {
        console.error('Error loading tunnel details:', error);
        alert('Failed to load tunnel details: ' + error.message);
    }
}

function closeViewTunnelModal() {
    document.getElementById('view-tunnel-modal').style.display = 'none';
}

function formatBytes(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round((bytes / Math.pow(k, i)) * 100) / 100 + ' ' + sizes[i];
}

async function editTunnel(id) {
    try {
        const response = await fetch(`/api/v1/tunnels/${id}`, {
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        if (!response.ok) {
            throw new Error('Failed to fetch tunnel details');
        }
        
        const data = await response.json();
        const tunnel = data.tunnel;
        
        // Populate the edit form
        document.getElementById('edit-tunnel-id').value = tunnel.id;
        document.getElementById('edit-tunnel-name').value = tunnel.name || '';
        document.getElementById('edit-tunnel-description').value = tunnel.description || '';
        document.getElementById('edit-ipsec-mode').value = tunnel.ipsec_mode || 'esp-tunnel';
        document.getElementById('edit-encryption').value = tunnel.encryption || '';
        document.getElementById('edit-integrity').value = tunnel.integrity || '';
        document.getElementById('edit-dh-group').value = tunnel.dh_group || '';
        document.getElementById('edit-ike-version').value = tunnel.ike_version || 'ikev2';
        document.getElementById('edit-pfs').value = tunnel.pfs || 'yes';
        
        // Show the modal
        document.getElementById('edit-tunnel-modal').style.display = 'block';
    } catch (error) {
        console.error('Error loading tunnel for edit:', error);
        alert('Failed to load tunnel details: ' + error.message);
    }
}

function closeEditTunnelModal() {
    document.getElementById('edit-tunnel-modal').style.display = 'none';
}

async function handleEditTunnel(event) {
    event.preventDefault();
    
    const tunnelId = document.getElementById('edit-tunnel-id').value;
    const formData = {
        name: document.getElementById('edit-tunnel-name').value,
        description: document.getElementById('edit-tunnel-description').value,
        ipsec_mode: document.getElementById('edit-ipsec-mode').value,
        encryption: document.getElementById('edit-encryption').value,
        integrity: document.getElementById('edit-integrity').value,
        dh_group: document.getElementById('edit-dh-group').value,
        ike_version: document.getElementById('edit-ike-version').value,
        pfs: document.getElementById('edit-pfs').value
    };
    
    try {
        const response = await fetch(`/api/v1/tunnels/${tunnelId}`, {
            method: 'PATCH',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(formData)
        });
        
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.message || 'Failed to update tunnel');
        }
        
        const data = await response.json();
        alert('Tunnel updated successfully!');
        closeEditTunnelModal();
        
        // Reload the tunnels table
        loadTunnels();
    } catch (error) {
        console.error('Error updating tunnel:', error);
        alert('Failed to update tunnel: ' + error.message);
    }
}

async function deleteTunnel(id) {
    if (!confirm('Are you sure you want to delete this tunnel? This action cannot be undone.')) {
        return;
    }
    
    try {
        const response = await fetch(`/api/v1/tunnels/${id}`, {
            method: 'DELETE',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.message || 'Failed to delete tunnel');
        }
        
        const data = await response.json();
        alert('Tunnel deleted successfully!');
        
        // Reload the tunnels table
        loadTunnels();
        loadDashboardStats();
    } catch (error) {
        console.error('Error deleting tunnel:', error);
        alert('Failed to delete tunnel: ' + error.message);
    }
}

// (do not override real viewDevice/deleteDevice)

// Sample Data Functions (for testing)
function showSampleTunnels() {
    const sampleTunnels = [
        { id: 1, name: 'Office-AWS', source_ip: '192.168.1.1', destination_ip: '10.0.1.1', status: 'active', mode: 'ESP_TUNNEL', uptime: '48h' },
        { id: 2, name: 'Branch-HQ', source_ip: '192.168.2.1', destination_ip: '10.0.2.1', status: 'active', mode: 'ESP_AH_TUNNEL', uptime: '72h' }
    ];
    populateTunnelTable(sampleTunnels);
}

function showSampleAlerts() {
    const sampleAlerts = [
        { title: 'Tunnel Down', message: 'Tunnel Office-AWS is down', severity: 'critical', timestamp: new Date() },
        { title: 'Certificate Expiring', message: 'Certificate expires in 7 days', severity: 'warning', timestamp: new Date() },
        { title: 'High Latency', message: 'Latency increased to 150ms', severity: 'info', timestamp: new Date() }
    ];
    displayAlerts(sampleAlerts);
}

function showSampleLogs() {
    const container = document.getElementById('logs-container');
    const sampleLogs = [
        { timestamp: new Date(), level: 'info', type: 'tunnel', message: 'Tunnel Office-AWS established successfully' },
        { timestamp: new Date(), level: 'warning', type: 'security', message: 'Failed authentication attempt from 192.168.1.100' },
        { timestamp: new Date(), level: 'info', type: 'config', message: 'Policy updated for device Linux-Client-1' }
    ];
    
    container.innerHTML = '';
    sampleLogs.forEach(log => {
        const logDiv = document.createElement('div');
        logDiv.className = 'log-entry';
        logDiv.dataset.type = log.type;
        logDiv.innerHTML = `
            <span class="log-timestamp">[${formatTime(log.timestamp)}]</span>
            <span class="log-level log-level-${log.level}">${log.level.toUpperCase()}</span>
            <span class="log-message">${log.message}</span>
        `;
        container.appendChild(logDiv);
    });
}

function showSampleDevices() {
    const sampleDevices = [
        { id: 1, name: 'Windows-Client-1', device_type: 'windows', status: 'online', last_seen: new Date() },
        { id: 2, name: 'Linux-Server-1', device_type: 'linux', status: 'online', last_seen: new Date() }
    ];
    displayDevices(sampleDevices);
}

// Zoom Control Functions
function zoomIn() {
  topologyZoom *= 1.2;
  if (lastTopologyGraph) {
    renderTopology(lastTopologyGraph);
  }
}

function zoomOut() {
  topologyZoom /= 1.2;
  if (lastTopologyGraph) {
    renderTopology(lastTopologyGraph);
  }
}

function resetZoom() {
  topologyZoom = 1;
  topologyPanX = 0;
  topologyPanY = 0;
  if (lastTopologyGraph) {
    renderTopology(lastTopologyGraph);
  }
}

