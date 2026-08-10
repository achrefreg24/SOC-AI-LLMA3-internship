/* chart_config.js — Chart.js initialization for SOC AI Dashboard */

function initTimelineChart(ctx, data) {
    if (!ctx || !data || !data.labels) return null;
    return new Chart(ctx, {
        type: 'bar',
        data: {
            labels: data.labels,
            datasets: data.datasets || []
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { labels: { color: '#e2e8f0' } }
            },
            scales: {
                x: { ticks: { color: '#94a3b8' }, grid: { color: '#232a3b' }, stacked: true },
                y: { ticks: { color: '#94a3b8' }, grid: { color: '#232a3b' }, stacked: true }
            }
        }
    });
}

function initSeverityDoughnut(ctx, data) {
    if (!ctx || !data || !data.labels) return null;
    const colorMap = {
        'Critical': '#ff4b4b', 'Critique': '#ff4b4b',
        'Suspicious': '#ffa726', 'Suspect': '#ffa726',
        'False Positive': '#00d26a', 'Faux positif': '#00d26a', 'Informatif': '#4f8ef7'
    };
    const backgroundColors = data.labels.map(lbl => colorMap[lbl] || '#4f8ef7');

    return new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: data.labels,
            datasets: [{
                data: data.data,
                backgroundColor: backgroundColors,
                borderWidth: 2,
                borderColor: '#151922'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { position: 'bottom', labels: { color: '#e2e8f0' } }
            },
            cutout: '65%'
        }
    });
}

function initAttackTypesBar(ctx, data) {
    if (!ctx || !data || !data.labels) return null;
    return new Chart(ctx, {
        type: 'bar',
        data: {
            labels: data.labels,
            datasets: [{
                label: 'Occurrences',
                data: data.data,
                backgroundColor: 'rgba(255, 75, 75, 0.7)',
                borderColor: '#ff4b4b',
                borderWidth: 1
            }]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                x: { ticks: { color: '#94a3b8' }, grid: { color: '#232a3b' } },
                y: { ticks: { color: '#e2e8f0' }, grid: { color: '#232a3b' } }
            }
        }
    });
}
