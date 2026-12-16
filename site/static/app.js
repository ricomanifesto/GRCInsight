// Progressive enhancements for the pre-rendered GRC briefing and archive index.
// Pages are complete without JavaScript; this controller adds one contents index
// on report pages, local archive filtering on the archive index, and an explicit
// dark-theme preference across pages.
(function () {
  const reportEl = document.getElementById('report');
  const generatedEl = document.getElementById('generated');
  const themeBtn = document.getElementById('themeToggle');
  const mobileToc = document.getElementById('mobileToc');
  const renderer = window.GRCInsightRenderer;

  let sectionObserver = null;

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

  function prepareSections() {
    sectionHeadings().forEach(heading => {
      heading.id = heading.id || slugify(heading.textContent);
    });
  }

  function buildNavigation() {
    const toc = document.getElementById('toc');
    const headings = sectionHeadings();
    if (!toc || !headings.length || !renderer) return;

    toc.innerHTML = headings
      .map(heading => `<a href="#${heading.id}">${renderer.escapeHtml(heading.textContent.trim())}</a>`)
      .join('');

    const links = Array.from(toc.querySelectorAll('a'));
    const linkForHeading = new Map(
      headings.map(heading => [
        heading.id,
        links.find(link => link.getAttribute('href') === `#${heading.id}`),
      ]),
    );

    if (sectionObserver) sectionObserver.disconnect();
    sectionObserver = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        const link = linkForHeading.get(entry.target.id);
        if (!link || !entry.isIntersecting) return;
        links.forEach(item => item.classList.remove('active'));
        link.classList.add('active');
      });
    }, { rootMargin: '0px 0px -70% 0px', threshold: 0.1 });
    headings.forEach(heading => sectionObserver.observe(heading));

    if (mobileToc) {
      mobileToc.innerHTML = '<option value="">Jump to section</option>' + headings
        .map(heading => `<option value="${heading.id}">${renderer.escapeHtml(heading.textContent.trim())}</option>`)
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

  function renderReport(markdown) {
    setGeneratedLabel(markdown);
    reportEl.innerHTML = renderer.renderReportDocument(markdown, [], JSON.parse(reportEl.dataset.publicOrigins || "{}"));
    prepareSections();
    buildNavigation();
  }

  if (reportEl) {
    const hasPrerenderedReport = reportEl.dataset.prerendered === 'true' && reportEl.querySelector('.card');
    if (hasPrerenderedReport) {
      prepareSections();
      buildNavigation();
    } else {
      reportEl.innerHTML = '<section class="card report-status"><p>Loading report…</p></section>';
    }

    // A pre-rendered report and its evidence navigation are one validated snapshot.
    // Fetch Markdown only to recover a page that has no pre-rendered report.
    if (!hasPrerenderedReport) fetch('index.md', { cache: 'no-store' })
      .then(response => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.text();
      })
      .then(renderReport)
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

  initArchiveFilter();

  function applyTheme(mode) {
    const dark = mode === 'dark';
    document.body.classList.toggle('dark', dark);
    if (!themeBtn) return;

    const next = dark ? 'light' : 'dark';
    themeBtn.textContent = `${next === 'dark' ? 'Dark' : 'Light'} mode`;
    themeBtn.setAttribute('aria-label', `Switch to ${next} theme`);
    themeBtn.title = `Switch to ${next} theme`;
  }

  applyTheme(localStorage.getItem('theme') === 'dark' ? 'dark' : 'light');
  themeBtn && themeBtn.addEventListener('click', () => {
    const next = document.body.classList.contains('dark') ? 'light' : 'dark';
    localStorage.setItem('theme', next);
    applyTheme(next);
  });
})();
