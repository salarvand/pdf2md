// ============================================================================
// PDF2MD Frontend Application Logic
// ============================================================================

document.addEventListener('DOMContentLoaded', () => {
  // Elements
  const dropzone = document.getElementById('dropzone');
  const fileInput = document.getElementById('fileInput');
  const dropzonePrompt = document.getElementById('dropzonePrompt');
  const fileInfoPill = document.getElementById('fileInfoPill');
  const fileName = document.getElementById('fileName');
  const fileMeta = document.getElementById('fileMeta');
  const removeFileBtn = document.getElementById('removeFileBtn');

  const engineModeSelect = document.getElementById('engineModeSelect');
  const pageRangeInput = document.getElementById('pageRangeInput');
  const extractImagesCheck = document.getElementById('extractImagesCheck');
  const detectTablesCheck = document.getElementById('detectTablesCheck');
  const formatMathCheck = document.getElementById('formatMathCheck');
  const convertBtn = document.getElementById('convertBtn');
  const convertBtnText = document.getElementById('convertBtnText');

  const progressContainer = document.getElementById('progressContainer');
  const progressBarFill = document.getElementById('progressBarFill');
  const progressMessage = document.getElementById('progressMessage');
  const progressPercent = document.getElementById('progressPercent');

  const statsBanner = document.getElementById('statsBanner');
  const statPages = document.getElementById('statPages');
  const statTime = document.getElementById('statTime');
  const statSpeed = document.getElementById('statSpeed');
  const statImages = document.getElementById('statImages');

  const workspaceGrid = document.getElementById('workspaceGrid');
  const pdfPageImage = document.getElementById('pdfPageImage');
  const pageIndicator = document.getElementById('pageIndicator');
  const prevPageBtn = document.getElementById('prevPageBtn');
  const nextPageBtn = document.getElementById('nextPageBtn');
  const pageLoadingOverlay = document.getElementById('pageLoadingOverlay');

  const tabRenderedBtn = document.getElementById('tabRenderedBtn');
  const tabRawBtn = document.getElementById('tabRawBtn');
  const tabImagesBtn = document.getElementById('tabImagesBtn');
  const tabImagesCount = document.getElementById('tabImagesCount');

  const renderedTabContent = document.getElementById('renderedTabContent');
  const rawTabContent = document.getElementById('rawTabContent');
  const imagesTabContent = document.getElementById('imagesTabContent');

  const markdownRendered = document.getElementById('markdownRendered');
  const rawMarkdownTextarea = document.getElementById('rawMarkdownTextarea');
  const figuresGallery = document.getElementById('figuresGallery');

  const copyMarkdownBtn = document.getElementById('copyMarkdownBtn');
  const downloadMdBtn = document.getElementById('downloadMdBtn');
  const downloadZipBtn = document.getElementById('downloadZipBtn');

  // State
  let currentFileId = null;
  let currentTotalPages = 1;
  let currentPageNum = 1;
  let currentResult = null;
  let selectedFile = null;

  // --------------------------------------------------------------------------
  // Drag and Drop Handling
  // --------------------------------------------------------------------------
  dropzone.addEventListener('click', (e) => {
    if (e.target !== removeFileBtn && !removeFileBtn.contains(e.target)) {
      fileInput.click();
    }
  });

  ['dragenter', 'dragover'].forEach(eventName => {
    dropzone.addEventListener(eventName, (e) => {
      e.preventDefault();
      dropzone.classList.add('dragover');
    });
  });

  ['dragleave', 'drop'].forEach(eventName => {
    dropzone.addEventListener(eventName, (e) => {
      e.preventDefault();
      dropzone.classList.remove('dragover');
    });
  });

  dropzone.addEventListener('drop', (e) => {
    const files = e.dataTransfer.files;
    if (files.length > 0 && files[0].name.toLowerCase().endsWith('.pdf')) {
      handleFileSelected(files[0]);
    }
  });

  fileInput.addEventListener('change', (e) => {
    if (fileInput.files.length > 0) {
      handleFileSelected(fileInput.files[0]);
    }
  });

  removeFileBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    resetState();
  });

  function resetState() {
    selectedFile = null;
    currentFileId = null;
    currentTotalPages = 1;
    currentPageNum = 1;
    currentResult = null;
    fileInput.value = '';

    fileInfoPill.classList.add('hidden');
    dropzonePrompt.classList.remove('hidden');
    convertBtn.disabled = true;
    workspaceGrid.classList.add('hidden');
    statsBanner.classList.add('hidden');
    progressContainer.classList.add('hidden');
  }

  // --------------------------------------------------------------------------
  // Upload and File Inspection
  // --------------------------------------------------------------------------
  async function handleFileSelected(file) {
    selectedFile = file;
    dropzonePrompt.classList.add('hidden');
    fileInfoPill.classList.remove('hidden');
    fileName.textContent = file.name;
    fileMeta.textContent = `${(file.size / (1024 * 1024)).toFixed(2)} MB • Inspecting...`;

    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await fetch('/api/upload', {
        method: 'POST',
        body: formData
      });

      if (!res.ok) {
        throw new Error('Failed to upload file');
      }

      const data = await res.json();
      currentFileId = data.file_id;
      currentTotalPages = data.page_count;
      currentPageNum = 1;

      fileMeta.textContent = `${data.file_size_mb} MB • ${data.page_count} Pages`;
      convertBtn.disabled = false;

      // Show workspace & load page 1 preview
      workspaceGrid.classList.remove('hidden');
      loadPagePreview(1);
    } catch (err) {
      fileMeta.textContent = `Error: ${err.message}`;
    }
  }

  // --------------------------------------------------------------------------
  // Page Preview Navigation
  // --------------------------------------------------------------------------
  async function loadPagePreview(pageNum) {
    if (!currentFileId) return;
    pageLoadingOverlay.classList.remove('hidden');
    pageIndicator.textContent = `Page ${pageNum} / ${currentTotalPages}`;
    prevPageBtn.disabled = pageNum <= 1;
    nextPageBtn.disabled = pageNum >= currentTotalPages;

    try {
      const imgUrl = `/api/preview/${currentFileId}/${pageNum}?dpi=130`;
      pdfPageImage.src = imgUrl;
      pdfPageImage.onload = () => {
        pageLoadingOverlay.classList.add('hidden');
      };
      currentPageNum = pageNum;
    } catch (err) {
      pageLoadingOverlay.classList.add('hidden');
    }
  }

  prevPageBtn.addEventListener('click', () => {
    if (currentPageNum > 1) {
      loadPagePreview(currentPageNum - 1);
    }
  });

  nextPageBtn.addEventListener('click', () => {
    if (currentPageNum < currentTotalPages) {
      loadPagePreview(currentPageNum + 1);
    }
  });

  // --------------------------------------------------------------------------
  // Conversion Execution
  // --------------------------------------------------------------------------
  convertBtn.addEventListener('click', async () => {
    if (!currentFileId) return;

    convertBtn.disabled = true;
    convertBtnText.textContent = 'Converting...';
    progressContainer.classList.remove('hidden');
    progressBarFill.style.width = '2%';
    progressPercent.textContent = '0%';
    progressMessage.textContent = 'Starting conversion...';

    const formData = new FormData();
    formData.append('file_id', currentFileId);
    formData.append('mode', engineModeSelect.value);
    formData.append('extract_images', extractImagesCheck.checked);
    formData.append('detect_tables', detectTablesCheck.checked);
    formData.append('format_math', formatMathCheck.checked);
    if (pageRangeInput.value.trim()) {
      formData.append('pages', pageRangeInput.value.trim());
    }

    try {
      const startRes = await fetch('/api/convert-start', {
        method: 'POST',
        body: formData
      });

      if (!startRes.ok) {
        throw new Error('Failed to start conversion');
      }

      const { job_id } = await startRes.json();

      // Poll real-time progress
      const result = await new Promise((resolve, reject) => {
        const interval = setInterval(async () => {
          try {
            const pRes = await fetch(`/api/progress/${job_id}`);
            if (!pRes.ok) return;
            const pData = await pRes.json();

            progressBarFill.style.width = Math.max(3, pData.percent) + '%';
            progressPercent.textContent = pData.percent + '%';
            progressMessage.textContent = pData.message || 'Processing...';

            if (pData.status === 'completed') {
              clearInterval(interval);
              const rRes = await fetch(`/api/result/${job_id}`);
              const finalResult = await rRes.json();
              resolve(finalResult);
            } else if (pData.status === 'error') {
              clearInterval(interval);
              reject(new Error(pData.error || 'Conversion encountered an error'));
            }
          } catch (e) {
            clearInterval(interval);
            reject(e);
          }
        }, 200);
      });

      currentResult = result;

      progressBarFill.style.width = '100%';
      progressPercent.textContent = '100%';
      progressMessage.textContent = 'Conversion complete!';

      setTimeout(() => {
        progressContainer.classList.add('hidden');
      }, 800);

      // Update Stats Banner
      statsBanner.classList.remove('hidden');
      statPages.textContent = result.converted_pages;
      statTime.textContent = `${result.elapsed_seconds}s`;
      const speed = result.elapsed_seconds > 0 ? (result.converted_pages / result.elapsed_seconds).toFixed(1) : result.converted_pages;
      statSpeed.textContent = speed;
      statImages.textContent = result.images ? result.images.length : 0;

      // Populate Markdown Views
      rawMarkdownTextarea.value = result.markdown;
      renderMarkdownOutput(result.markdown);

      // Populate Figures Gallery
      renderFiguresGallery(result.images || []);

    } catch (err) {
      progressMessage.textContent = `Error: ${err.message}`;
      progressBarFill.style.background = '#ef4444';
    } finally {
      convertBtn.disabled = false;
      convertBtnText.textContent = 'Convert to Markdown';
    }
  });

  // --------------------------------------------------------------------------
  // Markdown & KaTeX Rendering
  // --------------------------------------------------------------------------
  function renderMarkdownOutput(markdownText) {
    if (!window.marked) {
      markdownRendered.textContent = markdownText;
      return;
    }

    // Process KaTeX math equations before marked parsing
    let processedText = markdownText;
    
    // Display math: $$ ... $$
    processedText = processedText.replace(/\$\$(.+?)\$\$/gs, (match, expr) => {
      try {
        if (window.katex) {
          return `<div class="katex-display">${katex.renderToString(expr.trim(), { displayMode: true })}</div>`;
        }
      } catch (e) {}
      return match;
    });

    // Inline math: $ ... $
    processedText = processedText.replace(/\$([^\$\n]+?)\$/g, (match, expr) => {
      try {
        if (window.katex) {
          return `<span class="katex-inline">${katex.renderToString(expr.trim(), { displayMode: false })}</span>`;
        }
      } catch (e) {}
      return match;
    });

    // Configure marked options
    marked.setOptions({
      gfm: true,
      breaks: true,
      highlight: function(code, lang) {
        if (window.hljs && hljs.getLanguage(lang)) {
          return hljs.highlight(code, { language: lang }).value;
        }
        return code;
      }
    });

    markdownRendered.innerHTML = marked.parse(processedText);
  }

  function renderFiguresGallery(images) {
    tabImagesCount.textContent = images.length;
    figuresGallery.innerHTML = '';

    if (!images || images.length === 0) {
      figuresGallery.innerHTML = '<p style="color:var(--text-muted); grid-column: 1/-1;">No figures extracted.</p>';
      return;
    }

    images.forEach(img => {
      const card = document.createElement('div');
      card.className = 'figure-card';
      card.innerHTML = `
        <img src="${img.preview || ''}" alt="${img.filename}">
        <div class="figure-card-meta">
          <span>${img.filename}</span>
          <span>${img.width}x${img.height}</span>
        </div>
      `;
      figuresGallery.appendChild(card);
    });
  }

  // --------------------------------------------------------------------------
  // Tabs Switching
  // --------------------------------------------------------------------------
  tabRenderedBtn.addEventListener('click', () => {
    setActiveTab(tabRenderedBtn, renderedTabContent);
  });

  tabRawBtn.addEventListener('click', () => {
    setActiveTab(tabRawBtn, rawTabContent);
  });

  tabImagesBtn.addEventListener('click', () => {
    setActiveTab(tabImagesBtn, imagesTabContent);
  });

  function setActiveTab(btn, content) {
    [tabRenderedBtn, tabRawBtn, tabImagesBtn].forEach(b => b.classList.remove('active'));
    [renderedTabContent, rawTabContent, imagesTabContent].forEach(c => c.classList.add('hidden'));

    btn.classList.add('active');
    content.classList.remove('hidden');
  }

  // --------------------------------------------------------------------------
  // Actions (Copy, Download MD, Download ZIP)
  // --------------------------------------------------------------------------
  copyMarkdownBtn.addEventListener('click', async () => {
    const text = rawMarkdownTextarea.value;
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      copyMarkdownBtn.querySelector('span').textContent = 'Copied!';
      setTimeout(() => {
        copyMarkdownBtn.querySelector('span').textContent = 'Copy';
      }, 2000);
    } catch (e) {
      rawMarkdownTextarea.select();
      document.execCommand('copy');
    }
  });

  downloadMdBtn.addEventListener('click', () => {
    const text = rawMarkdownTextarea.value;
    if (!text) return;

    const blob = new Blob([text], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    const baseName = selectedFile ? selectedFile.name.replace(/\.pdf$/i, '') : 'document';
    a.download = `${baseName}.md`;
    a.click();
    URL.revokeObjectURL(url);
  });

  downloadZipBtn.addEventListener('click', () => {
    if (!currentFileId) return;
    window.location.href = `/api/download/${currentFileId}/zip`;
  });
});
