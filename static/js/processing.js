let pipeline = [];

document.getElementById('add-transform-btn').addEventListener('click', () => {
    const col = document.getElementById('transform-col').value;
    const action = document.getElementById('transform-action').value;
    const actionText = document.getElementById('transform-action').options[document.getElementById('transform-action').selectedIndex].text;
    
    if(!col || !action) {
        alert("Please select a column and an action.");
        return;
    }
    
    pipeline.push({column: col, action: action, text: actionText});
    renderPipeline();
});

function renderPipeline() {
    const list = document.getElementById('transform-list');
    const emptyMsg = document.getElementById('empty-pipeline');
    const executeBtn = document.getElementById('apply-pipeline-btn');
    
    if(pipeline.length === 0) {
        list.innerHTML = '';
        list.appendChild(emptyMsg);
        emptyMsg.style.display = 'block';
        executeBtn.style.display = 'none';
        return;
    }
    
    list.innerHTML = '';
    pipeline.forEach((item, index) => {
        const li = document.createElement('li');
        li.className = 'list-group-item bg-transparent text-dark border-secondary d-flex justify-content-between align-items-center p-2 mb-2 rounded shadow-sm';
        li.style.border = '1px solid rgba(247, 37, 133, 0.3)';
        li.style.background = 'rgba(255,255,255,0.7)';
        
        li.innerHTML = `
            <div style="font-size: 14px;">
                <span class="badge" style="background: var(--primary); margin-right: 8px;">${index + 1}</span>
                <strong>${item.column}</strong> <i class="fa-solid fa-arrow-right mx-1 text-muted"></i> <span style="color: var(--accent);">${item.text}</span>
            </div>
            <button type="button" class="btn btn-sm btn-link text-danger p-0 m-0" onclick="removeTransform(${index})"><i class="fa-solid fa-trash"></i></button>
        `;
        list.appendChild(li);
    });
    
    executeBtn.style.display = 'block';
}

window.removeTransform = function(index) {
    pipeline.splice(index, 1);
    renderPipeline();
}

document.getElementById('apply-pipeline-btn').addEventListener('click', () => {
    if(pipeline.length === 0) return;
    
    const btn = document.getElementById('apply-pipeline-btn');
    const originalText = btn.innerHTML;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin me-2"></i> Processing...';
    btn.disabled = true;
    
    fetch(`/dataset/${datasetId}/process`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({transformations: pipeline})
    })
    .then(res => res.json())
    .then(data => {
        if(data.success) {
            btn.innerHTML = '<i class="fa-solid fa-check mx-2"></i> Done!';
            setTimeout(() => {
                window.location.href = '/';
            }, 1000);
        } else {
            alert("Error: " + data.error);
            btn.innerHTML = originalText;
            btn.disabled = false;
        }
    })
    .catch(err => {
        alert("Request failed.");
        btn.innerHTML = originalText;
        btn.disabled = false;
    });
});

// Chart.js Configuration for EDA
document.addEventListener('DOMContentLoaded', () => {
    // Missing Values Chart
    const missingCtx = document.getElementById('missingChart');
    if(missingCtx && missingData && Object.keys(missingData).length > 0) {
        const labels = Object.keys(missingData);
        const data = Object.values(missingData);
        
        new Chart(missingCtx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Missing Values Count',
                    data: data,
                    backgroundColor: 'rgba(255, 182, 193, 0.7)',
                    borderColor: 'rgba(255, 182, 193, 1)',
                    borderWidth: 1,
                    borderRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: { beginAtZero: true, ticks: { color: '#495057' }, grid: { color: 'rgba(0,0,0,0.05)' } },
                    x: { ticks: { color: '#495057' }, grid: { display: false } }
                },
                plugins: {
                    legend: { labels: { color: '#212529' } }
                }
            }
        });
    }

    // Correlation Heatmap Chart (using Plotly)
    const corrDiv = document.getElementById('corrChart');
    if(corrDiv && corrMap && Object.keys(corrMap).length > 0) {
        const cols = Object.keys(corrMap);
        const zValues = [];
        
        // Build the 2D array of correlation values
        for(let i=0; i<cols.length; i++) {
            let row = [];
            for(let j=0; j<cols.length; j++) {
                row.push(corrMap[cols[i]][cols[j]]);
            }
            zValues.push(row);
        }

        const data = [{
            z: zValues,
            x: cols,
            y: cols,
            type: 'heatmap',
            hoverongaps: false,
            colorscale: 'RdBu',
            zmin: -1,
            zmax: 1,
            reversescale: true
        }];

        const layout = {
            margin: { t: 20, r: 20, b: 80, l: 80 },
            paper_bgcolor: 'rgba(0,0,0,0)',
            plot_bgcolor: 'rgba(0,0,0,0)',
            font: { color: '#495057' },
            xaxis: { tickangle: -45 }
        };

        Plotly.newPlot('corrChart', data, layout, {responsive: true});
    }

    // Feature Target Relations Logic
    const targetSelect = document.getElementById('target-analysis-select');
    if (targetSelect) {
        targetSelect.addEventListener('change', (e) => {
            const tgt = e.target.value;
            if (!tgt) return;
            
            document.getElementById('target-charts-container').innerHTML = '';
            document.getElementById('target-loading').style.display = 'block';
            
            fetch(`/dataset/${datasetId}/target_relations?target=${encodeURIComponent(tgt)}`)
            .then(res => res.json())
            .then(data => {
                document.getElementById('target-loading').style.display = 'none';
                if (!data.success) {
                    document.getElementById('target-charts-container').innerHTML = `<p class="text-danger text-center w-100">${data.error}</p>`;
                    return;
                }
                
                const graphs = data.graphs;
                const container = document.getElementById('target-charts-container');
                container.innerHTML = '';
                
                if (graphs.length === 0) {
                    container.innerHTML = '<p class="text-muted text-center w-100">No numeric features available to plot against the target.</p>';
                    return;
                }
                
                graphs.forEach((g, idx) => {
                    const colDiv = document.createElement('div');
                    colDiv.className = 'col-md-6 mb-4';
                    
                    const card = document.createElement('div');
                    card.className = 'card bg-transparent border-secondary h-100 p-2';
                    
                    const title = document.createElement('h6');
                    title.className = 'text-center text-primary mb-2';
                    title.style.fontSize = '13px';
                    title.textContent = `${g.feature} vs. ${g.target}`;
                    
                    const canvasBox = document.createElement('div');
                    canvasBox.style.height = '200px';
                    
                    const canvas = document.createElement('canvas');
                    canvas.id = `chart-tgt-${idx}`;
                    
                    canvasBox.appendChild(canvas);
                    card.appendChild(title);
                    card.appendChild(canvasBox);
                    colDiv.appendChild(card);
                    container.appendChild(colDiv);
                    
                    // We know g.data has pairs {feature: val, target: val} or rather { [g.feature]: val1, [g.target]: val2 }
                    // So we must extract them by name
                    const chartData = g.data.map(p => ({x: p[g.feature], y: p[g.target]}));
                    
                    new Chart(canvas, {
                        type: 'scatter',
                        data: {
                            datasets: [{
                                label: `${g.feature}`,
                                data: chartData,
                                backgroundColor: 'rgba(255, 99, 132, 0.5)',
                                pointRadius: 3
                            }]
                        },
                        options: {
                            responsive: true,
                            maintainAspectRatio: false,
                            plugins: {
                                legend: { display: false }
                            },
                            scales: {
                                x: { title: { display: true, text: g.feature }, ticks: { color: '#495057' } },
                                y: { title: { display: true, text: g.target }, ticks: { color: '#495057' } }
                            }
                        }
                    });
                });
            })
            .catch(err => {
                document.getElementById('target-loading').style.display = 'none';
                document.getElementById('target-charts-container').innerHTML = `<p class="text-danger text-center w-100">Failed to load graphs.</p>`;
            });
        });
    }
});
