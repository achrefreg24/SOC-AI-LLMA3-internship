/* real_time_updater.js — Real-Time System Status & KPI AJAX polling */

function updateSystemStatusPills() {
    fetch('/api/v1/status')
        .then(response => response.json())
        .then(data => {
            if (!data || !data.components) return;
            const comps = data.components;
            
            updatePill('status-fastapi', comps.fastapi);
            updatePill('status-postgres', comps.postgres);
            updatePill('status-ollama', comps.ollama);
            updatePill('status-chroma', comps.chromadb);
            updatePill('status-ml', comps.ml_engine);
        })
        .catch(err => console.warn('Status poll error:', err));
}

function updatePill(elementId, statusObj) {
    const el = document.getElementById(elementId);
    if (!el || !statusObj) return;

    const dot = el.querySelector('.status-dot');
    const label = el.querySelector('.status-label');

    if (dot) {
        dot.className = `status-dot status-dot-${statusObj.status}`;
    }
    if (label) {
        label.textContent = statusObj.label;
    }
}

// Auto-poll system status every 15 seconds
document.addEventListener('DOMContentLoaded', () => {
    updateSystemStatusPills();
    setInterval(updateSystemStatusPills, 15000);
});
