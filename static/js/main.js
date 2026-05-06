// Mouse Glow Effect setup
document.addEventListener('mousemove', (e) => {
    const glow = document.querySelector('.mouse-glow');
    if (glow) {
        glow.style.left = e.clientX + 'px';
        glow.style.top = e.clientY + 'px';
    }
});

// Upload Logic
const dropArea = document.getElementById('drop-area');
const fileElem = document.getElementById('fileElem');
const uploadForm = document.getElementById('upload-form');
const uploadBtn = document.getElementById('upload-btn');
const fileInfo = document.getElementById('file-info');
const fileNameDisplay = document.getElementById('file-name');
const removeFileBtn = document.getElementById('remove-file');
let selectedFile = null;

if (dropArea) {
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        dropArea.addEventListener(eventName, preventDefaults, false);
    });

    function preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }

    ['dragenter', 'dragover'].forEach(eventName => {
        dropArea.addEventListener(eventName, () => dropArea.classList.add('dragover'), false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropArea.addEventListener(eventName, () => dropArea.classList.remove('dragover'), false);
    });

    dropArea.addEventListener('drop', handleDrop, false);
    dropArea.addEventListener('click', () => fileElem.click());
    fileElem.addEventListener('change', function() { handleFiles(this.files); });
    if(removeFileBtn) removeFileBtn.addEventListener('click', clearFile);

    function handleDrop(e) {
        let dt = e.dataTransfer;
        let files = dt.files;
        handleFiles(files);
    }

    function handleFiles(files) {
        if (files.length) {
            selectedFile = files[0];
            fileNameDisplay.textContent = selectedFile.name;
            fileInfo.style.display = 'block';
            uploadBtn.disabled = false;
        }
    }

    function clearFile(e) {
        if(e) e.stopPropagation();
        selectedFile = null;
        fileElem.value = '';
        fileInfo.style.display = 'none';
        uploadBtn.disabled = true;
    }

    uploadForm.addEventListener('submit', function(e) {
        e.preventDefault();
        if (!selectedFile) return;

        const formData = new FormData();
        formData.append('file', selectedFile);
        
        const nameInput = document.getElementById('dataset_name').value;
        if (nameInput) formData.append('name', nameInput);

        const progressContainer = document.getElementById('upload-progress-container');
        const progressBar = document.getElementById('upload-progress');
        progressContainer.style.display = 'flex';
        uploadBtn.disabled = true;

        const xhr = new XMLHttpRequest();
        xhr.open('POST', '/upload', true);

        xhr.upload.onprogress = function(e) {
            if (e.lengthComputable) {
                const percentComplete = (e.loaded / e.total) * 100;
                progressBar.style.width = percentComplete + '%';
            }
        };

        xhr.onload = function() {
            if (xhr.status === 200) {
                progressBar.classList.remove('bg-primary');
                progressBar.classList.add('bg-success');
                setTimeout(() => {
                    window.location.href = '/';
                }, 1000);
            } else {
                let err = "Upload failed.";
                try {
                    err = JSON.parse(xhr.responseText).error;
                } catch(e) {}
                alert('Upload failed: ' + err);
                progressContainer.style.display = 'none';
                uploadBtn.disabled = false;
                progressBar.style.width = '0%';
            }
        };

        xhr.onerror = function() {
            alert('Upload failed due to network error.');
            progressContainer.style.display = 'none';
            uploadBtn.disabled = false;
        };

        xhr.send(formData);
    });
}

// Dataset Preview Logic (Dashboard)
function previewDataset(id) {
    fetch(`/dataset/${id}/preview`)
        .then(response => response.json())
        .then(data => {
            if(data.error) {
                alert(data.error);
                return;
            }
            
            document.getElementById('preview-shape').textContent = `Dimensions: ${data.total_rows} Rows × ${data.total_cols} Columns`;
            
            // Build header
            const thead = document.getElementById('preview-head');
            thead.innerHTML = '';
            let trTop = document.createElement('tr');
            let trType = document.createElement('tr');
            
            data.columns.forEach(col => {
                let thTop = document.createElement('th');
                thTop.textContent = col;
                thTop.style.whiteSpace = 'nowrap';
                trTop.appendChild(thTop);
                
                let thType = document.createElement('th');
                thType.innerHTML = `<small class="text-primary">${data.dtypes[col]}</small>`;
                trType.appendChild(thType);
            });
            thead.appendChild(trTop);
            thead.appendChild(trType);
            
            // Build body
            const tbody = document.getElementById('preview-body');
            tbody.innerHTML = '';
            data.data.forEach(row => {
                let tr = document.createElement('tr');
                data.columns.forEach(col => {
                    let td = document.createElement('td');
                    td.textContent = row[col];
                    td.style.whiteSpace = 'nowrap';
                    tr.appendChild(td);
                });
                tbody.appendChild(tr);
            });
            
            // Show modal
            new bootstrap.Modal(document.getElementById('previewModal')).show();
        })
        .catch(err => alert("Error loading preview"));
}
