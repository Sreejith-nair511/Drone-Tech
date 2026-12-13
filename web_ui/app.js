// HomingSim Control Center - Main Application
const UPDATE_RATE = 50;
const SCALE = 25;

const canvas = document.getElementById('map-canvas');
const ctx = canvas.getContext('2d');
let centerX, centerY;

function resizeCanvas() {
    const container = document.getElementById('map-container');
    canvas.width = container.clientWidth;
    canvas.height = container.clientHeight;
    centerX = canvas.width / 2;
    centerY = canvas.height / 2;
}
window.addEventListener('resize', resizeCanvas);
resizeCanvas();

let simState = {
    running: true,
    paused: false,
    elapsed: 0,
    beacon: {x: 0, y: 0, z: 0},
    drones: []
};

let trajectories = {};
let dataLog = [];

function clearCanvas() {
    ctx.fillStyle = '#010409';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    
    ctx.strokeStyle = '#161b22';
    ctx.lineWidth = 1;
    for (let x = 0; x < canvas.width; x += SCALE) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, canvas.height);
        ctx.stroke();
    }
    for (let y = 0; y < canvas.height; y += SCALE) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(canvas.width, y);
        ctx.stroke();
    }
    
    ctx.strokeStyle = '#30363d';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(centerX, 0);
    ctx.lineTo(centerX, canvas.height);
    ctx.moveTo(0, centerY);
    ctx.lineTo(canvas.width, centerY);
    ctx.stroke();
    
    ctx.fillStyle = '#6e7681';
    ctx.font = '11px monospace';
    ctx.fillText('(0, 0)', centerX + 8, centerY - 8);
}

function worldToScreen(x, y) {
    return {
        x: centerX + x * SCALE,
        y: centerY - y * SCALE
    };
}

function drawBeacon(beacon) {
    const pos = worldToScreen(beacon.x, beacon.y);
    
    ctx.strokeStyle = '#da363340';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(pos.x, pos.y, 25, 0, Math.PI * 2);
    ctx.stroke();
    
    ctx.strokeStyle = '#da363380';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(pos.x, pos.y, 15, 0, Math.PI * 2);
    ctx.stroke();
    
    ctx.fillStyle = '#da3633';
    ctx.beginPath();
    ctx.arc(pos.x, pos.y, 6, 0, Math.PI * 2);
    ctx.fill();
    
    ctx.fillStyle = '#c9d1d9';
    ctx.font = '12px monospace';
    ctx.textAlign = 'center';
    ctx.fillText('TARGET', pos.x, pos.y - 35);
}

function drawDrone(drone) {
    const id = drone.drone_id;
    
    if (!trajectories[id]) {
        trajectories[id] = [];
    }
    
    trajectories[id].push({x: drone.x, y: drone.y});
    if (trajectories[id].length > 150) {
        trajectories[id].shift();
    }
    
    ctx.strokeStyle = '#6e7681';
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    trajectories[id].forEach((point, i) => {
        const pos = worldToScreen(point.x, point.y);
        if (i === 0) {
            ctx.moveTo(pos.x, pos.y);
        } else {
            ctx.lineTo(pos.x, pos.y);
        }
    });
    ctx.stroke();
    
    const truthPos = worldToScreen(drone.x, drone.y);
    ctx.fillStyle = '#58a6ff';
    ctx.beginPath();
    ctx.arc(truthPos.x, truthPos.y, 8, 0, Math.PI * 2);
    ctx.fill();
    
    const headingRad = drone.yaw * Math.PI / 180;
    const arrowLen = 25;
    ctx.strokeStyle = '#58a6ff';
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(truthPos.x, truthPos.y);
    ctx.lineTo(
        truthPos.x + Math.cos(headingRad) * arrowLen,
        truthPos.y - Math.sin(headingRad) * arrowLen
    );
    ctx.stroke();
    
    ctx.fillStyle = '#58a6ff';
    ctx.beginPath();
    const ax = truthPos.x + Math.cos(headingRad) * arrowLen;
    const ay = truthPos.y - Math.sin(headingRad) * arrowLen;
    ctx.moveTo(ax, ay);
    ctx.lineTo(
        ax - Math.cos(headingRad - 2.8) * 8,
        ay + Math.sin(headingRad - 2.8) * 8
    );
    ctx.lineTo(
        ax - Math.cos(headingRad + 2.8) * 8,
        ay + Math.sin(headingRad + 2.8) * 8
    );
    ctx.closePath();
    ctx.fill();
    
    const estPos = worldToScreen(drone.est_x, drone.est_y);
    ctx.strokeStyle = '#3fb950';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(estPos.x, estPos.y, 7, 0, Math.PI * 2);
    ctx.stroke();
    
    ctx.strokeStyle = '#3fb95040';
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 4]);
    ctx.beginPath();
    ctx.moveTo(truthPos.x, truthPos.y);
    ctx.lineTo(estPos.x, estPos.y);
    ctx.stroke();
    ctx.setLineDash([]);
    
    ctx.fillStyle = '#c9d1d9';
    ctx.font = '11px monospace';
    ctx.textAlign = 'center';
    ctx.fillText('VEHICLE', truthPos.x, truthPos.y - 18);
}

function draw() {
    clearCanvas();
    drawBeacon(simState.beacon);
    simState.drones.forEach(drawDrone);
}

function formatTime(seconds) {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

function updateUI() {
    const statusIndicator = document.getElementById('status-indicator');
    const statusText = document.getElementById('status-text');
    const navStatus = document.getElementById('nav-status');
    const navStatusText = document.getElementById('nav-status-text');
    
    let statusClass, statusLabel;
    if (!simState.running) {
        statusClass = 'status-stopped';
        statusLabel = 'Stopped';
    } else if (simState.paused) {
        statusClass = 'status-paused';
        statusLabel = 'Paused';
    } else {
        statusClass = 'status-running';
        statusLabel = 'Active';
    }
    
    statusIndicator.className = 'status-dot ' + statusClass;
    statusText.textContent = statusLabel;
    navStatus.className = 'status-dot ' + statusClass;
    navStatusText.textContent = statusLabel;
    
    document.getElementById('elapsed-time').textContent = formatTime(simState.elapsed);
    
    if (simState.drones.length > 0) {
        const drone = simState.drones[0];
        
        document.getElementById('range').textContent = drone.range.toFixed(2) + ' m';
        document.getElementById('altitude').textContent = drone.z.toFixed(2) + ' m';
        document.getElementById('position').textContent = 
            `${drone.x.toFixed(2)}, ${drone.y.toFixed(2)}, ${drone.z.toFixed(2)}`;
        document.getElementById('estimate').textContent = 
            `${drone.est_x.toFixed(2)}, ${drone.est_y.toFixed(2)}, ${drone.est_z.toFixed(2)}`;
        
        const estError = Math.sqrt(
            Math.pow(drone.x - drone.est_x, 2) + 
            Math.pow(drone.y - drone.est_y, 2)
        );
        document.getElementById('est-error').textContent = estError.toFixed(3) + ' m';
        document.getElementById('heading').textContent = drone.yaw.toFixed(1) + ' deg';
        document.getElementById('velocity').textContent = '0.5 m/s';
        
        const modeBadge = document.getElementById('mode-badge');
        const modeMap = {
            'SEARCH': 'SEARCH',
            'LONG_RANGE': 'CRUISE',
            'NEAR_FIELD': 'APPROACH',
            'ALIGNED_HOLD': 'LOCKED'
        };
        modeBadge.textContent = modeMap[drone.mode] || drone.mode;
        modeBadge.className = 'mode-badge mode-' + drone.mode;
        
        // Log data
        dataLog.push({
            time: simState.elapsed,
            x: drone.x,
            y: drone.y,
            z: drone.z,
            est_x: drone.est_x,
            est_y: drone.est_y,
            est_z: drone.est_z,
            heading: drone.yaw,
            mode: drone.mode,
            range: drone.range
        });
        
        if (dataLog.length > 10000) {
            dataLog.shift();
        }
    }
}

function startSim() {
    fetch('/api/control?action=start')
        .then(r => r.json())
        .catch(err => console.error('Error:', err));
}

function pauseSim() {
    fetch('/api/control?action=pause')
        .then(r => r.json())
        .catch(err => console.error('Error:', err));
}

function stopSim() {
    fetch('/api/control?action=stop')
        .then(r => r.json())
        .catch(err => console.error('Error:', err));
}

function loadScenario() {
    const scenario = document.getElementById('scenario-select').value;
    fetch(`/api/control?action=load&scenario=${scenario}`)
        .then(r => r.json())
        .then(data => {
            trajectories = {};
            dataLog = [];
        })
        .catch(err => console.error('Error:', err));
}

function resetView() {
    trajectories = {};
}

function toggleFullscreen() {
    const container = document.getElementById('map-container');
    if (!document.fullscreenElement) {
        container.requestFullscreen();
    } else {
        document.exitFullscreen();
    }
}

function downloadMapImage() {
    const link = document.createElement('a');
    link.download = `homingsim_map_${Date.now()}.png`;
    link.href = canvas.toDataURL();
    link.click();
}

function downloadSnapshot() {
    if (simState.drones.length === 0) return;
    
    const drone = simState.drones[0];
    const snapshot = {
        timestamp: new Date().toISOString(),
        elapsed: simState.elapsed,
        vehicle: {
            position: {x: drone.x, y: drone.y, z: drone.z},
            estimate: {x: drone.est_x, y: drone.est_y, z: drone.est_z},
            heading: drone.yaw,
            mode: drone.mode,
            range: drone.range
        }
    };
    
    const blob = new Blob([JSON.stringify(snapshot, null, 2)], {type: 'application/json'});
    const link = document.createElement('a');
    link.download = `snapshot_${Date.now()}.json`;
    link.href = URL.createObjectURL(blob);
    link.click();
}

async function update() {
    try {
        const response = await fetch('/api/state');
        simState = await response.json();
    } catch (err) {
        console.error('Failed to fetch state:', err);
    }
    
    draw();
    updateUI();
}

setInterval(update, UPDATE_RATE);

// Export data log function (can be called from other pages)
window.exportDataLog = function() {
    return dataLog;
};

console.log('HomingSim Control Center Initialized');
