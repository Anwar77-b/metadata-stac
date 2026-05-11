/**
 * ECW STAC Metadata Generator — Frontend Logic
 * Handles form state, providers, file uploads, API calls, and UI interactions.
 */

// ============================================================
// DOM References
// ============================================================

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

const els = {
    // Source
    tabUpload: $('#tab-upload'),
    tabFolder: $('#tab-folder'),
    modeUpload: $('#mode-upload'),
    modeFolder: $('#mode-folder'),
    dropZone: $('#drop-zone'),
    fileInput: $('#file-input'),
    fileList: $('#file-list'),
    inputFolder: $('#input-folder'),

    // Collection
    collectionId: $('#collection-id'),
    description: $('#description'),
    productLevel: $('#product-level'),
    rdType: $('#rd-type'),
    satId: $('#sat-id'),

    // Temporal
    acquisitionDate: $('#acquisition-date'),
    startDate: $('#start-date'),
    endDate: $('#end-date'),

    // Platform
    platform: $('#platform'),
    constellation: $('#constellation'),
    mission: $('#mission'),
    instruments: $('#instruments'),

    // Quality
    cloudCover: $('#cloud-cover'),
    gsd: $('#gsd'),

    // Providers
    providerName: $('#provider-name'),
    providerRole: $('#provider-role'),
    providerUrl: $('#provider-url'),
    btnAddProvider: $('#btn-add-provider'),
    providersList: $('#providers-list'),
    providersEmpty: $('#providers-empty'),

    // Actions
    btnGenerate: $('#btn-generate'),
    btnPreview: $('#btn-preview'),
    downloadArea: $('#download-area'),
    btnDownload: $('#btn-download'),

    // Results
    logPanel: $('#log-panel'),
    jsonPreview: $('#json-preview'),
    itemsSection: $('#items-section'),
    itemsList: $('#items-list'),

    // Header
    btnTheme: $('#btn-theme'),
    btnSaveConfig: $('#btn-save-config'),
    inputLoadConfig: $('#input-load-config'),
};

// ============================================================
// State
// ============================================================

let providers = [];
let uploadedFiles = [];
let currentMode = 'upload'; // 'upload' | 'folder'
let currentJobId = null;

// ============================================================
// Theme Toggle
// ============================================================

function initTheme() {
    const saved = localStorage.getItem('stac-theme');
    if (saved === 'light') {
        document.documentElement.classList.remove('dark');
    } else {
        document.documentElement.classList.add('dark');
    }
}

els.btnTheme.addEventListener('click', () => {
    document.documentElement.classList.toggle('dark');
    const isDark = document.documentElement.classList.contains('dark');
    localStorage.setItem('stac-theme', isDark ? 'dark' : 'light');
});

initTheme();

// ============================================================
// Source Mode Tabs
// ============================================================

els.tabUpload.addEventListener('click', () => switchMode('upload'));
els.tabFolder.addEventListener('click', () => switchMode('folder'));

function switchMode(mode) {
    currentMode = mode;
    if (mode === 'upload') {
        els.tabUpload.className = 'px-4 py-2 text-sm font-medium rounded-lg bg-primary-600 text-white transition';
        els.tabFolder.className = 'px-4 py-2 text-sm font-medium rounded-lg bg-gray-100 dark:bg-surface-700 text-gray-600 dark:text-gray-300 transition';
        els.modeUpload.classList.remove('hidden');
        els.modeFolder.classList.add('hidden');
    } else {
        els.tabFolder.className = 'px-4 py-2 text-sm font-medium rounded-lg bg-primary-600 text-white transition';
        els.tabUpload.className = 'px-4 py-2 text-sm font-medium rounded-lg bg-gray-100 dark:bg-surface-700 text-gray-600 dark:text-gray-300 transition';
        els.modeFolder.classList.remove('hidden');
        els.modeUpload.classList.add('hidden');
    }
}

// ============================================================
// File Upload (Drag & Drop + Click)
// ============================================================

els.dropZone.addEventListener('click', () => els.fileInput.click());

els.dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    els.dropZone.classList.add('dragover');
});

els.dropZone.addEventListener('dragleave', () => {
    els.dropZone.classList.remove('dragover');
});

els.dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    els.dropZone.classList.remove('dragover');
    const files = Array.from(e.dataTransfer.files).filter(f => f.name.toLowerCase().endsWith('.ecw'));
    addFiles(files);
});

els.fileInput.addEventListener('change', (e) => {
    const files = Array.from(e.target.files);
    addFiles(files);
    e.target.value = '';
});

function addFiles(files) {
    for (const f of files) {
        if (!uploadedFiles.find(u => u.name === f.name)) {
            uploadedFiles.push(f);
        }
    }
    renderFileList();
}

function removeFile(name) {
    uploadedFiles = uploadedFiles.filter(f => f.name !== name);
    renderFileList();
}

function renderFileList() {
    if (uploadedFiles.length === 0) {
        els.fileList.innerHTML = '';
        return;
    }
    els.fileList.innerHTML = uploadedFiles.map(f => `
        <div class="flex items-center justify-between bg-gray-50 dark:bg-surface-900 px-3 py-2 rounded-lg">
            <span class="text-sm text-gray-700 dark:text-gray-300 truncate">${f.name}</span>
            <button onclick="removeFile('${f.name}')" class="btn-danger">Remove</button>
        </div>
    `).join('');
}

// Make removeFile available globally for inline onclick
window.removeFile = removeFile;

// ============================================================
// Providers
// ============================================================

els.btnAddProvider.addEventListener('click', addProvider);

function addProvider() {
    const name = els.providerName.value.trim();
    const role = els.providerRole.value;
    const url = els.providerUrl.value.trim();

    if (!name) {
        alert('Provider name is required.');
        return;
    }

    const provider = { name, roles: [role] };
    if (url) provider.url = url;

    providers.push(provider);
    els.providerName.value = '';
    els.providerUrl.value = '';
    renderProviders();
}

function removeProvider(index) {
    providers.splice(index, 1);
    renderProviders();
}

function renderProviders() {
    if (providers.length === 0) {
        els.providersList.innerHTML = '<p id="providers-empty" class="text-sm text-gray-400 dark:text-gray-500 italic">No providers added yet. Add at least one.</p>';
        return;
    }

    els.providersList.innerHTML = providers.map((p, i) => `
        <span class="chip">
            <span>${p.name} (${p.roles[0]})${p.url ? ' — ' + p.url : ''}</span>
            <button onclick="removeProvider(${i})" class="hover:text-red-500 transition">&times;</button>
        </span>
    `).join('');
}

window.removeProvider = removeProvider;

// ============================================================
// Date Defaults
// ============================================================

function setDefaultDates() {
    const now = new Date();
    const local = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
    els.acquisitionDate.value = local;
    els.startDate.value = local;
    els.endDate.value = local;
}

setDefaultDates();

// ============================================================
// Collect Form Data
// ============================================================

function getFormData() {
    return {
        input_folder: els.inputFolder.value.trim(),
        collection_id: els.collectionId.value.trim(),
        acquisition_date: toISOZ(els.acquisitionDate.value),
        start_date: toISOZ(els.startDate.value),
        end_date: toISOZ(els.endDate.value),
        platform: els.platform.value.trim(),
        constellation: els.constellation.value.trim(),
        mission: els.mission.value.trim(),
        instruments: els.instruments.value.split(',').map(s => s.trim()).filter(Boolean),
        cloud_cover: parseFloat(els.cloudCover.value) || 0,
        gsd: els.gsd.value.trim(),
        description: els.description.value.trim(),
        product_level: els.productLevel.value.trim(),
        sat_id: els.satId.value.trim(),
        rd_type: els.rdType.value.trim(),
        providers: providers,
    };
}

function toISOZ(datetimeLocalValue) {
    if (!datetimeLocalValue) return '';
    return datetimeLocalValue.replace('T', 'T') + ':00Z';
}

// ============================================================
// Logging
// ============================================================

function clearLog() {
    els.logPanel.innerHTML = '';
}

function appendLog(msg, type = 'info') {
    const colors = {
        info: 'text-green-400',
        error: 'text-red-400',
        warn: 'text-yellow-400',
        system: 'text-blue-400',
    };
    const line = document.createElement('div');
    line.className = colors[type] || 'text-green-400';
    line.textContent = msg;
    els.logPanel.appendChild(line);
    els.logPanel.scrollTop = els.logPanel.scrollHeight;
}

// ============================================================
// Generate STAC Metadata
// ============================================================

els.btnGenerate.addEventListener('click', handleGenerate);

async function handleGenerate() {
    clearLog();
    els.downloadArea.classList.add('hidden');
    els.itemsSection.classList.add('hidden');

    if (providers.length === 0) {
        appendLog('ERROR: Please add at least one provider.', 'error');
        return;
    }

    els.btnGenerate.disabled = true;
    appendLog('Starting STAC metadata generation...', 'system');

    try {
        let result;

        if (currentMode === 'upload') {
            if (uploadedFiles.length === 0) {
                appendLog('ERROR: No ECW files selected.', 'error');
                els.btnGenerate.disabled = false;
                return;
            }
            result = await generateFromUpload();
        } else {
            const folder = els.inputFolder.value.trim();
            if (!folder) {
                appendLog('ERROR: Please enter a folder path.', 'error');
                els.btnGenerate.disabled = false;
                return;
            }
            result = await generateFromFolder();
        }

        // Show logs
        if (result.logs) {
            result.logs.forEach(msg => {
                const type = msg.startsWith('ERROR') || msg.startsWith('FAILED') ? 'error' : 'info';
                appendLog(msg, type);
            });
        }

        if (result.status === 'completed' && result.items.length > 0) {
            currentJobId = result.job_id;
            appendLog(`\nSuccess! Generated ${result.items.length} item(s). Job ID: ${result.job_id}`, 'system');

            // Show download button
            els.downloadArea.classList.remove('hidden');
            els.btnDownload.href = `/api/jobs/${result.job_id}/download`;

            // Show items list
            renderItems(result.items, result.job_id);
        } else if (result.status === 'failed') {
            appendLog('\nGeneration failed. Check logs above.', 'error');
        } else {
            appendLog('\nNo items generated.', 'warn');
        }

    } catch (err) {
        appendLog(`ERROR: ${err.message}`, 'error');
    }

    els.btnGenerate.disabled = false;
}

async function generateFromUpload() {
    const formData = new FormData();
    const data = getFormData();

    uploadedFiles.forEach(f => formData.append('files', f));

    formData.append('collection_id', data.collection_id);
    formData.append('acquisition_date', data.acquisition_date);
    formData.append('start_date', data.start_date);
    formData.append('end_date', data.end_date);
    formData.append('platform', data.platform);
    formData.append('constellation', data.constellation);
    formData.append('mission', data.mission);
    formData.append('instruments', data.instruments.join(','));
    formData.append('cloud_cover', data.cloud_cover);
    formData.append('gsd', data.gsd);
    formData.append('description', data.description);
    formData.append('product_level', data.product_level);
    formData.append('sat_id', data.sat_id);
    formData.append('rd_type', data.rd_type);
    formData.append('providers_json', JSON.stringify(data.providers));

    const resp = await fetch('/api/generate-upload', { method: 'POST', body: formData });
    if (!resp.ok) throw new Error(`Server returned ${resp.status}`);
    return await resp.json();
}

async function generateFromFolder() {
    const data = getFormData();

    const resp = await fetch('/api/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
    });
    if (!resp.ok) throw new Error(`Server returned ${resp.status}`);
    return await resp.json();
}

// ============================================================
// Items List
// ============================================================

function renderItems(items, jobId) {
    els.itemsSection.classList.remove('hidden');
    els.itemsList.innerHTML = items.map(id => `
        <div class="flex items-center justify-between bg-gray-50 dark:bg-surface-900 px-4 py-3 rounded-lg">
            <span class="text-sm font-mono text-gray-700 dark:text-gray-300">${id}.json</span>
            <button onclick="viewItem('${jobId}', '${id}')" class="btn-secondary text-xs">View JSON</button>
        </div>
    `).join('');
}

async function viewItem(jobId, itemId) {
    try {
        const resp = await fetch(`/api/jobs/${jobId}/items/${itemId}`);
        if (!resp.ok) throw new Error('Not found');
        const data = await resp.json();
        els.jsonPreview.textContent = JSON.stringify(data, null, 2);
    } catch (err) {
        els.jsonPreview.textContent = `Error loading item: ${err.message}`;
    }
}

window.viewItem = viewItem;

// ============================================================
// Preview JSON (no files needed — shows structure)
// ============================================================

els.btnPreview.addEventListener('click', handlePreview);

async function handlePreview() {
    const data = getFormData();

    try {
        const resp = await fetch('/api/preview', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data),
        });

        if (!resp.ok) throw new Error(`Server returned ${resp.status}`);
        const json = await resp.json();
        els.jsonPreview.textContent = JSON.stringify(json, null, 2);
    } catch (err) {
        els.jsonPreview.textContent = `Error: ${err.message}`;
    }
}

// ============================================================
// Save / Load Configuration
// ============================================================

els.btnSaveConfig.addEventListener('click', () => {
    const config = getFormData();
    const blob = new Blob([JSON.stringify(config, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'stac-config.json';
    a.click();
    URL.revokeObjectURL(url);
});

els.inputLoadConfig.addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = (ev) => {
        try {
            const config = JSON.parse(ev.target.result);
            applyConfig(config);
            appendLog('Configuration loaded successfully.', 'system');
        } catch (err) {
            alert('Invalid configuration file.');
        }
    };
    reader.readAsText(file);
    e.target.value = '';
});

function applyConfig(config) {
    if (config.input_folder) els.inputFolder.value = config.input_folder;
    if (config.collection_id) els.collectionId.value = config.collection_id;
    if (config.description) els.description.value = config.description;
    if (config.product_level) els.productLevel.value = config.product_level;
    if (config.rd_type) els.rdType.value = config.rd_type;
    if (config.sat_id) els.satId.value = config.sat_id;

    if (config.acquisition_date) els.acquisitionDate.value = fromISOZ(config.acquisition_date);
    if (config.start_date) els.startDate.value = fromISOZ(config.start_date);
    if (config.end_date) els.endDate.value = fromISOZ(config.end_date);

    if (config.platform) els.platform.value = config.platform;
    if (config.constellation) els.constellation.value = config.constellation;
    if (config.mission) els.mission.value = config.mission;
    if (config.instruments) els.instruments.value = Array.isArray(config.instruments) ? config.instruments.join(', ') : config.instruments;

    if (config.cloud_cover !== undefined) els.cloudCover.value = config.cloud_cover;
    if (config.gsd) els.gsd.value = config.gsd;

    if (config.providers && Array.isArray(config.providers)) {
        providers = config.providers;
        renderProviders();
    }
}

function fromISOZ(isoStr) {
    // Convert "2024-01-15T10:30:00Z" to "2024-01-15T10:30" for datetime-local input
    if (!isoStr) return '';
    return isoStr.replace(':00Z', '').replace('Z', '');
}

// ============================================================
// Persist form to localStorage on change
// ============================================================

function saveToLocalStorage() {
    const data = getFormData();
    localStorage.setItem('stac-form', JSON.stringify(data));
}

function loadFromLocalStorage() {
    const saved = localStorage.getItem('stac-form');
    if (!saved) return;
    try {
        const config = JSON.parse(saved);
        applyConfig(config);
    } catch (e) {
        // ignore
    }
}

// Auto-save on input changes
document.addEventListener('input', debounce(saveToLocalStorage, 500));

// Load saved state on startup
loadFromLocalStorage();

// ============================================================
// Utilities
// ============================================================

function debounce(fn, ms) {
    let timer;
    return (...args) => {
        clearTimeout(timer);
        timer = setTimeout(() => fn(...args), ms);
    };
}
