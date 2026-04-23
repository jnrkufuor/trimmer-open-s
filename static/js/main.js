let currentJobId = null;
let statusCheckInterval = null;

function toggleAdvanced() {
    const options = document.getElementById('advancedOptions');
    const icon = document.getElementById('toggleIcon');
    
    if (options.style.display === 'none') {
        options.style.display = 'block';
        icon.textContent = '▲';
    } else {
        options.style.display = 'none';
        icon.textContent = '▼';
    }
}

function setPrompt(text) {
    document.getElementById('prompt').value = text;
}

document.getElementById('uploadForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const formData = new FormData(e.target);
    const submitBtn = e.target.querySelector('button[type="submit"]');
    
    // Disable submit button
    submitBtn.disabled = true;
    submitBtn.textContent = 'Uploading...';
    
    try {
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });
        
        const data = await response.json();
        
        if (response.ok) {
            currentJobId = data.job_id;
            showStatus();
            startStatusCheck();
        } else {
            alert('Error: ' + (data.error || 'Upload failed'));
            submitBtn.disabled = false;
            submitBtn.textContent = 'Process Video';
        }
    } catch (error) {
        alert('Error uploading video: ' + error.message);
        submitBtn.disabled = false;
        submitBtn.textContent = 'Process Video';
    }
});

function showStatus() {
    document.getElementById('statusSection').style.display = 'block';
    document.getElementById('statusSection').scrollIntoView({ behavior: 'smooth' });
}

function startStatusCheck() {
    // Check immediately
    checkStatus();
    
    // Then check every 2 seconds
    statusCheckInterval = setInterval(checkStatus, 2000);
}

async function checkStatus() {
    if (!currentJobId) return;
    
    try {
        const response = await fetch(`/api/status/${currentJobId}`);
        const data = await response.json();
        
        updateStatusDisplay(data);
        
        if (data.status === 'completed' || data.status === 'failed') {
            clearInterval(statusCheckInterval);
            
            // Re-enable submit button
            const submitBtn = document.querySelector('button[type="submit"]');
            submitBtn.disabled = false;
            submitBtn.textContent = 'Process Video';
        }
    } catch (error) {
        console.error('Error checking status:', error);
    }
}

function updateStatusDisplay(data) {
    document.getElementById('status').textContent = data.status.toUpperCase();
    document.getElementById('statusPrompt').textContent = data.prompt;
    document.getElementById('statusFile').textContent = data.filename;
    
    const downloadSection = document.getElementById('downloadSection');
    const errorSection = document.getElementById('errorSection');
    const segmentsInfo = document.getElementById('segmentsInfo');
    const progressBar = document.getElementById('progressBar');
    
    // Hide all conditional sections
    downloadSection.style.display = 'none';
    errorSection.style.display = 'none';
    segmentsInfo.style.display = 'none';
    progressBar.style.display = 'block';
    
    if (data.status === 'completed') {
        progressBar.style.display = 'none';
        downloadSection.style.display = 'block';
        
        // Show segments
        if (data.segments && data.segments.length > 0) {
            segmentsInfo.style.display = 'block';
            const segmentsList = document.getElementById('segmentsList');
            segmentsList.innerHTML = '';
            
            data.segments.forEach((segment, index) => {
                const li = document.createElement('li');
                const duration = segment[1] - segment[0];
                li.textContent = `Segment ${index + 1}: ${segment[0].toFixed(2)}s - ${segment[1].toFixed(2)}s (${duration.toFixed(2)}s)`;
                segmentsList.appendChild(li);
            });
        }
        
        // Set download button
        document.getElementById('downloadBtn').onclick = () => {
            window.location.href = data.download_url;
        };
    } else if (data.status === 'failed') {
        progressBar.style.display = 'none';
        errorSection.style.display = 'block';
        document.getElementById('errorMsg').textContent = data.error || 'Unknown error';
    }
}