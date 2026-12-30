// Progressive enhancements for the pre-rendered GRC briefing and archive index.
// Pages are complete without JavaScript; this controller adds one contents index
// on report pages, local archive filtering on the archive index, and theme
// preference synchronization across pages.
(function () {
  const reportEl = document.getElementById('report');
  const generatedEl = document.getElementById('generated');
  const themeBtn = document.getElementById('themeToggle');
  const mobileToc = document.getElementById('mobileToc');

  let sectionObserver = null;
  let rendererLoadPromise = null;

  function escapeHtml(value) {
    const currentRenderer = window.GRCInsightRenderer;
    if (currentRenderer && typeof currentRenderer.escapeHtml === 'function') {
      return currentRenderer.escapeHtml(value);
    }
    return String(value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function loadRenderer() {
    if (window.GRCInsightRenderer) {
      return Promise.resolve(window.GRCInsightRenderer);
    }
    if (rendererLoadPromise) {
      return rendererLoadPromise;
    }
    rendererLoadPromise = new Promise((resolve, reject) => {
      if (!document || typeof document.createElement !== 'function') {
        reject(new Error('Renderer unavailable'));
        return;
      }
      const script = document.createElement('script');
      script.src = 'static/renderer.js';
      script.onload = () => {
        if (window.GRCInsightRenderer) resolve(window.GRCInsightRenderer);
        else reject(new Error('Renderer did not register'));
      };
      script.onerror = () => reject(new Error('Unable to load static/renderer.js'));
      const host = document.head || document.body;
      if (!host || typeof host.appendChild !== 'function') {
        reject(new Error('Unable to attach renderer script'));
        return;
      }
      host.appendChild(script);
    });
    return rendererLoadPromise;
  }

  function slugify(text) {
    return text.trim().toLowerCase().replace(/[^a-z0-9\s-]/g, '').replace(/\s+/g, '-');
  }

  function setGeneratedLabel(markdown) {
    const match = markdown.match(/\*\*Generated:\*\*\s*(.+)/);
    if (!match || !generatedEl) return;

    const raw = match[1].trim();
    const parsed = new Date(raw);
    const display = isNaN(parsed.getTime())
      ? raw
      : parsed.toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'long',
        day: 'numeric',
        timeZone: 'UTC',
      });

    generatedEl.textContent = `Generated ${display}`;
    generatedEl.setAttribute('datetime', raw);
  }

  function sectionHeadings() {
    return Array.from(reportEl.querySelectorAll('.card h2'));
  }

  function sectionTargetId(heading) {
    if (heading.id) return heading.id;
    const parent = heading.parentElement;
    if (parent && parent.id) return parent.id;
    return slugify(heading.textContent);
  }

  function prepareSections() {
    sectionHeadings().forEach(heading => {
      const parent = heading.parentElement;
      if (!heading.id && !(parent && parent.id)) {
        heading.id = slugify(heading.textContent);
      }
    });
  }

  function buildNavigation() {
    const toc = document.getElementById('toc');
    const headings = sectionHeadings();
    if (!toc || !headings.length) return;

    const prerenderedLinks = Array.from(toc.querySelectorAll('a'));
    const hasPrerenderedToc = (
      typeof toc.getAttribute === 'function' && toc.getAttribute('data-prerendered') === 'true'
    ) || prerenderedLinks.length > 0;

    if (!hasPrerenderedToc) {
      toc.innerHTML = headings
        .map(heading => `<a href="#${sectionTargetId(heading)}">${escapeHtml(heading.textContent.trim())}</a>`)
        .join('');
    }

    const links = Array.from(toc.querySelectorAll('a'));
    const linkByHref = new Map(
      links.map(link => [link.getAttribute('href'), link]),
    );
    const linkByTarget = new Map();
    headings.forEach(heading => {
      const link = linkByHref.get(`#${sectionTargetId(heading)}`);
      if (link) linkByTarget.set(heading, link);
    });
    const findingHeadings = typeof reportEl.querySelectorAll === 'function'
      ? Array.from(reportEl.querySelectorAll('h3[id^="finding-"]'))
      : [];
    findingHeadings.forEach(findingHeading => {
      const link = linkByHref.get(`#${findingHeading.id}`);
      if (link) linkByTarget.set(findingHeading, link);
    });

    if (sectionObserver) sectionObserver.disconnect();
    sectionObserver = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        const link = linkByTarget.get(entry.target);
        if (!link || !entry.isIntersecting) return;
        links.forEach(item => item.classList.remove('active'));
        link.classList.add('active');
      });
    }, { rootMargin: '0px 0px -70% 0px', threshold: 0.1 });
    linkByTarget.forEach((_link, targetEl) => sectionObserver.observe(targetEl));

    if (mobileToc) {
      mobileToc.innerHTML = '<option value="">Jump to section</option>' + headings
        .map(heading => `<option value="${sectionTargetId(heading)}">${escapeHtml(heading.textContent.trim())}</option>`)
        .join('');
      mobileToc.onchange = event => {
        const target = document.getElementById(event.target.value);
        if (target) {
          const prefersReduced = Boolean(
            window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches,
          );
          target.scrollIntoView({ behavior: prefersReduced ? 'auto' : 'smooth', block: 'start' });
        }
        event.target.value = '';
      };
    }
  }

  function setElementHidden(el, hidden) {
    el.hidden = hidden;
    if (el.style) {
      el.style.display = hidden ? 'none' : '';
    }
  }

  function readRowPriority(row, priorityCell) {
    const classList = row.classList;
    if (classList && typeof classList.contains === 'function') {
      if (classList.contains('priority-high')) return 'High';
      if (classList.contains('priority-medium')) return 'Medium';
      if (classList.contains('priority-low')) return 'Low';
    }
    const raw = (priorityCell ? priorityCell.textContent : '').replace(/Review priority:\s*/i, '').trim();
    return raw;
  }

  function buildSelectField(id, labelText, defaultLabel, values) {
    const field = document.createElement('div');
    field.className = 'archive-field';

    const label = document.createElement('label');
    label.setAttribute('for', id);
    label.textContent = labelText;

    const select = document.createElement('select');
    select.id = id;

    const defaultOption = document.createElement('option');
    defaultOption.value = '';
    defaultOption.textContent = defaultLabel;
    select.appendChild(defaultOption);

    values.forEach(value => {
      const option = document.createElement('option');
      option.value = value;
      option.textContent = value;
      select.appendChild(option);
    });

    field.appendChild(label);
    field.appendChild(select);
    return { field, select };
  }

  function bindEvidenceFocus(link) {
    if (!link || typeof link.addEventListener !== 'function') return;
    link.addEventListener('click', () => {
      const href = link.getAttribute('href') || '';
      if (!href.startsWith('#')) return;
      const target = document.getElementById(href.slice(1));
      if (!target || typeof target.focus !== 'function') return;
      if (typeof target.setAttribute === 'function' && !target.getAttribute('tabindex')) {
        target.setAttribute('tabindex', '-1');
      }
      target.focus({ preventScroll: true });
    });
  }

  function createReviewMapControls(reviewMap, controls) {
    const controlsSection = document.createElement('section');
    controlsSection.className = 'archive-controls';
    controlsSection.setAttribute('aria-label', 'Filter review map');
    controlsSection.setAttribute('data-review-map-filter', 'true');

    const grid = document.createElement('div');
    grid.className = 'archive-controls-grid';

    const controlField = buildSelectField(
      'review-map-control',
      'Control area',
      'All control areas',
      controls,
    );
    const priorityField = buildSelectField(
      'review-map-priority',
      'Inferred priority',
      'All priorities',
      ['High', 'Medium', 'Low'],
    );

    const resetBtn = document.createElement('button');
    resetBtn.type = 'button';
    resetBtn.id = 'review-map-reset';
    resetBtn.className = 'archive-reset';
    resetBtn.textContent = 'All';
    resetBtn.setAttribute('aria-label', 'Show all findings');
    resetBtn.setAttribute('data-active', 'false');

    grid.appendChild(controlField.field);
    grid.appendChild(priorityField.field);
    grid.appendChild(resetBtn);

    const statusEl = document.createElement('p');
    statusEl.id = 'review-map-status';
    statusEl.className = 'archive-filter-status';
    statusEl.setAttribute('role', 'status');
    statusEl.setAttribute('aria-live', 'polite');

    const emptyEl = document.createElement('p');
    emptyEl.id = 'review-map-empty';
    emptyEl.className = 'archive-filter-empty';
    emptyEl.textContent = 'No findings in this report match the selected control and priority filter.';
    setElementHidden(emptyEl, true);

    controlsSection.appendChild(grid);
    controlsSection.appendChild(statusEl);
    controlsSection.appendChild(emptyEl);
    reviewMap.insertBefore(controlsSection, reviewMap.firstChild || null);

    return {
      controlsSection,
      controlSelect: controlField.select,
      prioritySelect: priorityField.select,
      resetBtn,
      statusEl,
      emptyEl,
    };
  }

  function resolveReviewMapControls(reviewMap, controls) {
    const existing = reviewMap.querySelector('[data-review-map-filter="true"]');
    if (existing) {
      if (existing.getAttribute('data-review-map-bound') === 'true') return null;
      const controlSelect = document.getElementById('review-map-control');
      const prioritySelect = document.getElementById('review-map-priority');
      const resetBtn = document.getElementById('review-map-reset');
      const statusEl = document.getElementById('review-map-status');
      const emptyEl = document.getElementById('review-map-empty');
      if (controlSelect && prioritySelect && resetBtn && statusEl && emptyEl) {
        return {
          controlsSection: existing,
          controlSelect,
          prioritySelect,
          resetBtn,
          statusEl,
          emptyEl,
        };
      }
      return null;
    }
    if (typeof document.createElement !== 'function') return null;
    return createReviewMapControls(reviewMap, controls);
  }

  function initReviewMapFilter() {
    if (!document || typeof document.querySelector !== 'function') {
      return;
    }
    const reviewMap = (
      reportEl && typeof reportEl.querySelector === 'function'
        ? reportEl.querySelector('nav.review-map')
        : null
    ) || document.querySelector('nav.review-map');
    if (!reviewMap) return;

    const findingsTable = reviewMap.querySelector('.findings-table');
    const findingRows = findingsTable ? Array.from(findingsTable.querySelectorAll('tbody tr')) : [];
    if (!findingRows.length) return;

    const coverageTable = reviewMap.querySelector('.coverage-table');
    const coverageRows = coverageTable ? Array.from(coverageTable.querySelectorAll('tbody tr')) : [];

    const controls = [];
    const seenControls = new Set();
    const findingEntries = findingRows.map(row => {
      const cells = Array.from(row.querySelectorAll('td'));
      const control = (cells[2] ? cells[2].textContent : '').trim();
      const priority = readRowPriority(row, cells[3]);
      const link = row.querySelector('a[href^="#finding-"]');
      if (control && !seenControls.has(control)) {
        seenControls.add(control);
        controls.push(control);
      }
      bindEvidenceFocus(link);
      return { row, control, priority };
    });

    const coverageEntries = coverageRows.map(row => {
      const heading = row.querySelector('th');
      return { row, control: (heading ? heading.textContent : '').trim() };
    });

    const resolved = resolveReviewMapControls(reviewMap, controls);
    if (!resolved) return;
    const { controlsSection, controlSelect, prioritySelect, resetBtn, statusEl, emptyEl } = resolved;
    controlsSection.setAttribute('data-review-map-bound', 'true');

    function applyReviewMapFilter() {
      const selectedControl = controlSelect.value;
      const selectedPriority = prioritySelect.value;
      const hasActiveFilter = Boolean(selectedControl || selectedPriority);
      let visibleCount = 0;
      const visibleControls = new Set();

      findingEntries.forEach(entry => {
        const matchesControl = !selectedControl || entry.control === selectedControl;
        const matchesPriority = !selectedPriority || entry.priority === selectedPriority;
        const visible = matchesControl && matchesPriority;
        setElementHidden(entry.row, !visible);
        if (visible) {
          visibleCount += 1;
          visibleControls.add(entry.control);
        }
      });

      coverageEntries.forEach(entry => {
        let visible = true;
        if (hasActiveFilter) {
          const matchesControl = !selectedControl || entry.control === selectedControl;
          visible = selectedPriority
            ? matchesControl && visibleControls.has(entry.control)
            : matchesControl;
        }
        setElementHidden(entry.row, !visible);
      });

      const noun = findingEntries.length === 1 ? 'finding' : 'findings';
      statusEl.textContent = `Showing ${visibleCount} of ${findingEntries.length} ${noun}`;
      setElementHidden(emptyEl, visibleCount > 0);
      resetBtn.setAttribute('data-active', hasActiveFilter ? 'true' : 'false');
    }

    controlSelect.addEventListener('change', applyReviewMapFilter);
    prioritySelect.addEventListener('change', applyReviewMapFilter);
    resetBtn.addEventListener('click', () => {
      controlSelect.value = '';
      prioritySelect.value = '';
      applyReviewMapFilter();
      if (typeof controlSelect.focus === 'function') {
        controlSelect.focus();
      }
    });

    applyReviewMapFilter();
  }

  function renderReport(markdown, renderer) {
    setGeneratedLabel(markdown);
    reportEl.innerHTML = renderer.renderReportDocument(
      markdown,
      [],
      JSON.parse(reportEl.dataset.publicOrigins || '{}'),
      { includeReviewMapFilter: true },
    );
    prepareSections();
    buildNavigation();
    initReviewMapFilter();
  }

  if (reportEl) {
    const hasPrerenderedReport = reportEl.dataset.prerendered === 'true' && reportEl.querySelector('.card');
    if (hasPrerenderedReport) {
      prepareSections();
      buildNavigation();
      initReviewMapFilter();
    } else {
      reportEl.innerHTML = '<section class="card report-status"><p>Loading report…</p></section>';
    }

    // A pre-rendered report and its evidence navigation are one validated snapshot.
    // Fetch Markdown and lazy-load renderer.js only to recover a page that has no pre-rendered report.
    if (!hasPrerenderedReport) Promise.all([
      loadRenderer(),
      fetch('index.md', { cache: 'no-store' }).then(response => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.text();
      }),
    ])
      .then(([renderer, markdown]) => renderReport(markdown, renderer))
      .catch(() => {
        if (!hasPrerenderedReport) {
          reportEl.innerHTML = '<section class="card report-status"><p>Unable to load the report. Please refresh to try again.</p></section>';
        }
      });
  }

  function parseQueryTokens(rawQuery) {
    return rawQuery.trim().toLowerCase().split(/\s+/).filter(Boolean);
  }

  function hasControlOption(selectEl, value) {
    if (!selectEl || !value) return false;
    return Array.from(selectEl.options || []).some(option => option.value === value);
  }

  function readArchiveUrlFilters(controlSelect) {
    if (!window.location || typeof URLSearchParams !== 'function') {
      return { query: '', control: '' };
    }
    const params = new URLSearchParams(window.location.search || '');
    const rawControl = params.get('control') || '';
    return {
      query: params.get('q') || '',
      control: hasControlOption(controlSelect, rawControl) ? rawControl : '',
    };
  }

  function syncArchiveUrlFilters(rawQuery, selectedControl) {
    const historyApi = window.history;
    if (
      !window.location ||
      !historyApi ||
      typeof historyApi.replaceState !== 'function' ||
      typeof URLSearchParams !== 'function'
    ) {
      return;
    }
    const params = new URLSearchParams(window.location.search || '');
    const trimmedQuery = rawQuery.trim();
    if (trimmedQuery) {
      params.set('q', trimmedQuery);
    } else {
      params.delete('q');
    }
    if (selectedControl) {
      params.set('control', selectedControl);
    } else {
      params.delete('control');
    }
    const queryString = params.toString();
    const hash = window.location.hash || '';
    const pathname = window.location.pathname || '';
    const nextUrl = `${pathname}${queryString ? `?${queryString}` : ''}${hash}`;
    const currentUrl = `${pathname}${window.location.search || ''}${hash}`;
    if (nextUrl !== currentUrl) {
      historyApi.replaceState(null, '', nextUrl);
    }
  }

  function initArchiveFilter() {
    const searchInput = document.getElementById('archive-search');
    const controlSelect = document.getElementById('archive-control');
    const archiveList = typeof document.querySelector === 'function'
      ? document.querySelector('.archive-list')
      : null;
    if (!archiveList || (!searchInput && !controlSelect)) return;

    const statusEl = document.getElementById('archive-filter-status');
    const emptyEl = document.getElementById('archive-filter-empty');
    const resetBtn = document.getElementById('archive-filter-reset');
    const entries = Array.from(archiveList.querySelectorAll('li[data-report-key]')).map(item => ({
      item,
      controls: (item.dataset.controls || '').split(',').filter(Boolean),
      search: (item.dataset.search || item.textContent || '').toLowerCase(),
    }));

    function applyFilter(shouldSyncUrl) {
      const rawQuery = searchInput ? searchInput.value : '';
      const rawControl = controlSelect ? controlSelect.value : '';
      const selectedControl = hasControlOption(controlSelect, rawControl) ? rawControl : '';
      const tokens = parseQueryTokens(rawQuery);
      let visibleCount = 0;

      entries.forEach(entry => {
        const matchesControl = !selectedControl || entry.controls.includes(selectedControl);
        const matchesQuery = tokens.every(token => entry.search.includes(token));
        const visible = matchesControl && matchesQuery;
        entry.item.hidden = !visible;
        if (visible) visibleCount += 1;
      });

      if (statusEl) {
        statusEl.textContent = `Showing ${visibleCount} of ${entries.length} archived reports.`;
      }
      if (emptyEl) {
        emptyEl.hidden = visibleCount > 0 || entries.length === 0;
      }
      if (resetBtn) {
        const hasFilters = Boolean(rawQuery.trim() || selectedControl);
        resetBtn.setAttribute('data-active', hasFilters ? 'true' : 'false');
      }
      if (shouldSyncUrl) {
        syncArchiveUrlFilters(rawQuery, selectedControl);
      }
    }

    function hydrateFromUrl() {
      const filters = readArchiveUrlFilters(controlSelect);
      if (searchInput) searchInput.value = filters.query;
      if (controlSelect) controlSelect.value = filters.control;
      applyFilter(false);
    }

    if (searchInput) {
      searchInput.addEventListener('input', () => applyFilter(true));
    }
    if (controlSelect) {
      controlSelect.addEventListener('change', () => applyFilter(true));
    }
    if (resetBtn) {
      resetBtn.addEventListener('click', () => {
        if (searchInput) searchInput.value = '';
        if (controlSelect) controlSelect.value = '';
        applyFilter(true);
        if (searchInput && typeof searchInput.focus === 'function') {
          searchInput.focus();
        }
      });
    }
    if (typeof window.addEventListener === 'function') {
      window.addEventListener('popstate', hydrateFromUrl);
      window.addEventListener('pageshow', hydrateFromUrl);
    }

    hydrateFromUrl();
  }

  if (!reportEl) {
    initReviewMapFilter();
  }
  initArchiveFilter();

  const themeColorDark = '#171a18';
  const themeColorLight = '#f7f3ea';

  function readStoredTheme() {
    try {
      const stored = localStorage.getItem('theme');
      if (stored === 'dark' || stored === 'light') return stored;
    } catch {
      // Ignore unavailable storage and fall back to the OS color-scheme preference.
    }
    return null;
  }

  function resolveInitialTheme() {
    const stored = readStoredTheme();
    if (stored) return stored;
    const prefersDark = Boolean(
      window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches,
    );
    return prefersDark ? 'dark' : 'light';
  }

  function applyTheme(mode) {
    const dark = mode === 'dark';
    document.body.classList.toggle('dark', dark);
    const themeColorMeta = typeof document.querySelector === 'function'
      ? document.querySelector('meta[name="theme-color"]')
      : null;
    if (themeColorMeta && typeof themeColorMeta.setAttribute === 'function') {
      themeColorMeta.setAttribute('content', dark ? themeColorDark : themeColorLight);
    }
    if (!themeBtn) return;

    const next = dark ? 'light' : 'dark';
    themeBtn.textContent = `${next === 'dark' ? 'Dark' : 'Light'} mode`;
    themeBtn.setAttribute('aria-label', `Switch to ${next} theme`);
    themeBtn.title = `Switch to ${next} theme`;
  }

  applyTheme(resolveInitialTheme());
  if (themeBtn) {
    themeBtn.addEventListener('click', () => {
      const next = document.body.classList.contains('dark') ? 'light' : 'dark';
      try {
        localStorage.setItem('theme', next);
      } catch {
        // Keep the toggled theme active for this page even if storage is unavailable.
      }
      applyTheme(next);
    });
  }
})();
