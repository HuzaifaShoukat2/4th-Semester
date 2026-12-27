(() => {
  const state = {
    allBooks: [],
    filteredBooks: [],
    stats: { total: 0, available: 0, issued: 0, overdue: 0, categories: {} },
    history: [],
    activeView: "dashboard",
    statusFilter: "all",
    categoryFilter: "all",
    sortBy: "id-asc",
    searchQuery: "",
    viewMode: "table",
    issueSearch: "",
    selectedIssueBookId: "",
    returnSearch: "",
    logFilter: "all",
    editingBookId: null,
    confirmCallback: null,
  };

  const $ = (id) => document.getElementById(id);

  // Mobile sidebar drawer
  function openSidebar() {
    $("sidebar").classList.add("open");
    $("sidebarBackdrop").hidden = false;
  }

  function closeSidebar() {
    $("sidebar").classList.remove("open");
    $("sidebarBackdrop").hidden = true;
  }

  $("menuToggle").addEventListener("click", openSidebar);
  $("sidebarClose").addEventListener("click", closeSidebar);
  $("sidebarBackdrop").addEventListener("click", closeSidebar);

  // Toast notifications
  function showToast(message, isError = false) {
    const toast = document.createElement("div");
    toast.className = `toast${isError ? " error" : ""}`;
    toast.textContent = message;
    $("toastContainer").appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = "0";
      setTimeout(() => toast.remove(), 220);
    }, 3200);
  }

  // Modal helpers
  function openModal(id) { $(id).hidden = false; }
  function closeModal(id) { $(id).hidden = true; }

  document.querySelectorAll("[data-close]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.close));
  });

  document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) backdrop.hidden = true;
    });
  });

  // Section Navigation
  const viewTitles = {
    dashboard: "Dashboard",
    catalog: "Book Catalog",
    circulation: "Issue & Return",
    logs: "Activity Logs",
  };

  function switchView(target) {
    state.activeView = target;
    document.querySelectorAll(".nav-item").forEach((b) => {
      b.classList.toggle("active", b.dataset.view === target);
    });
    document.querySelectorAll(".view-section").forEach((sec) => {
      sec.hidden = sec.id !== `view-${target}`;
    });
    $("pageTitle").textContent = viewTitles[target] || "Dashboard";
    closeSidebar();
  }

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  document.querySelectorAll("[data-jump]").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.jump));
  });

  $("btnQuickIssue").addEventListener("click", () => switchView("circulation"));

  // API helper
  async function api(url, options = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const text = await res.text();
    let data = {};
    try {
      data = text ? JSON.parse(text) : {};
    } catch {
      throw new Error(`Unexpected server response (${res.status})`);
    }
    if (!res.ok || data.ok === false) {
      throw new Error(data.error || `Request failed (${res.status})`);
    }
    return data;
  }

  // Load both full inventory (for Dashboard & Circulation) and filtered catalog
  async function loadData() {
    const params = new URLSearchParams({
      q: state.searchQuery,
      status: state.statusFilter,
      category: state.categoryFilter,
    });
    try {
      const [allRes, filteredRes] = await Promise.all([
        api("/api/books"),
        api(`/api/books?${params.toString()}`),
      ]);
      state.allBooks = allRes.books || [];
      state.stats = allRes.stats || state.stats;
      state.history = allRes.history || [];
      state.filteredBooks = filteredRes.books || [];
      renderAll();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function statusBadgeHtml(book) {
    if (book.overdue) return `<span class="status-badge status-overdue">Overdue</span>`;
    if (book.issued) return `<span class="status-badge status-issued">Issued</span>`;
    return `<span class="status-badge status-available">Available</span>`;
  }

  // 1. Dashboard Rendering
  function renderDashboard() {
    $("statTotal").textContent = state.stats.total;
    $("statAvailable").textContent = state.stats.available;
    $("statIssued").textContent = state.stats.issued;
    $("statOverdue").textContent = state.stats.overdue;

    $("catalogCountBadge").textContent = state.stats.total;
    $("issuedCountBadge").textContent = state.stats.issued;
    $("historyCountBadge").textContent = state.history.length;

    // Category bars
    const cats = Object.entries(state.stats.categories || {}).sort((a, b) => b[1] - a[1]);
    const total = Math.max(1, state.stats.total);
    $("categoryBreakdown").innerHTML = cats.length
      ? cats
          .map(([name, count]) => {
            const pct = Math.round((count / total) * 100);
            return `
              <div>
                <div class="cat-row-head">
                  <span>${escapeHtml(name)}</span>
                  <span class="muted">${count} (${pct}%)</span>
                </div>
                <div class="cat-bar-track">
                  <div class="cat-bar-fill" style="width:${pct}%"></div>
                </div>
              </div>
            `;
          })
          .join("")
      : `<p class="muted">No categories available.</p>`;

    // Recent activity (top 5)
    const recent = state.history.slice(0, 5);
    $("recentActivityList").innerHTML = recent.length
      ? recent
          .map(
            (h) => `
            <div class="compact-log-item">
              <div>
                <div class="compact-log-title">#${escapeHtml(h.book_id)} &mdash; ${escapeHtml(h.title)}</div>
                <div class="compact-log-sub">${escapeHtml(h.details)}</div>
              </div>
              <span class="history-action ${escapeHtml(h.action)}">${escapeHtml(h.action)}</span>
            </div>
          `
          )
          .join("")
      : `<p class="muted">No recent activity.</p>`;
  }

  // 2. Catalog Rendering
  function populateCategoryDropdown() {
    const select = $("categoryFilter");
    const prev = state.categoryFilter;
    const cats = Object.keys(state.stats.categories || {}).sort();
    select.innerHTML = `<option value="all">All Categories (${state.stats.total})</option>`;
    cats.forEach((c) => {
      const opt = document.createElement("option");
      opt.value = c;
      opt.textContent = `${c} (${state.stats.categories[c]})`;
      select.appendChild(opt);
    });
    select.value = cats.includes(prev) ? prev : "all";
  }

  function getSortedCatalog() {
    const list = [...state.filteredBooks];
    list.sort((a, b) => {
      if (state.sortBy === "id-asc") return a.id.localeCompare(b.id, undefined, { numeric: true });
      if (state.sortBy === "id-desc") return b.id.localeCompare(a.id, undefined, { numeric: true });
      if (state.sortBy === "title-asc") return a.title.localeCompare(b.title);
      if (state.sortBy === "status") return Number(a.issued) - Number(b.issued);
      return 0;
    });
    return list;
  }

  const editIconSvg = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>`;
  const deleteIconSvg = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>`;

  function renderCatalog() {
    populateCategoryDropdown();
    const books = getSortedCatalog();
    const tbody = $("bookTableBody");
    const empty = $("emptyState");

    if (books.length === 0) {
      $("tableContainer").hidden = true;
      empty.hidden = false;
      return;
    }

    empty.hidden = true;
    $("tableContainer").hidden = false;

    tbody.innerHTML = books
      .map(
        (b) => `
      <tr>
        <td><span class="book-id-pill">#${escapeHtml(b.id)}</span></td>
        <td>
          <div class="book-title">${escapeHtml(b.title)}</div>
          <div class="book-author">by ${escapeHtml(b.author)}</div>
        </td>
        <td>
          <span class="category-tag">${escapeHtml(b.category)}</span>
          <div class="shelf-sub">Shelf: ${escapeHtml(b.shelf)}</div>
        </td>
        <td>${statusBadgeHtml(b)}</td>
        <td>
          <div class="actions-cell">
            <button class="btn-icon" title="Edit Book" data-action="edit" data-id="${escapeHtml(b.id)}">${editIconSvg}</button>
            <button class="btn-icon danger" title="Delete Book" data-action="delete" data-id="${escapeHtml(b.id)}">${deleteIconSvg}</button>
          </div>
        </td>
      </tr>
    `
      )
      .join("");
  }

  // 3. Circulation Desk (Issue & Return) Rendering
  function updateDuePreview() {
    const days = Number($("circLoanDays").value || 14);
    const dt = new Date();
    dt.setDate(dt.getDate() + days);
    $("circDuePreview").value = dt.toISOString().slice(0, 10);
  }

  function updateSelectedBookPreview() {
    const id = state.selectedIssueBookId;
    $("circSelectedBookId").value = id;
    const book = state.allBooks.find((b) => b.id === id && !b.issued);
    const preview = $("circBookPreview");
    if (!book) {
      preview.hidden = true;
      $("circIssueBtn").disabled = true;
      return;
    }
    preview.hidden = false;
    $("circIssueBtn").disabled = false;
    preview.innerHTML = `
      <div class="book-title">#${escapeHtml(book.id)} &mdash; ${escapeHtml(book.title)}</div>
      <div class="book-author">by ${escapeHtml(book.author)} &bull; ${escapeHtml(book.category)} (Shelf ${escapeHtml(book.shelf)})</div>
    `;
  }

  function renderCirculation() {
    const available = state.allBooks.filter((b) => !b.issued);
    const issued = state.allBooks.filter((b) => b.issued);

    // Filter available books by search input
    const iq = state.issueSearch.trim().toLowerCase();
    const filteredAvailable = iq
      ? available.filter(
          (b) =>
            b.id.toLowerCase().includes(iq) ||
            b.title.toLowerCase().includes(iq) ||
            b.author.toLowerCase().includes(iq) ||
            b.category.toLowerCase().includes(iq)
        )
      : available;

    // Auto-select first matching book if current selection is no longer valid
    if (!filteredAvailable.some((b) => b.id === state.selectedIssueBookId)) {
      state.selectedIssueBookId = filteredAvailable.length ? filteredAvailable[0].id : "";
    }

    const resultsEl = $("circBookResults");
    if (available.length === 0) {
      resultsEl.innerHTML = `<div class="muted">No available books to issue.</div>`;
    } else if (filteredAvailable.length === 0) {
      resultsEl.innerHTML = `<div class="muted">No available books match "${escapeHtml(state.issueSearch)}".</div>`;
    } else {
      resultsEl.innerHTML = filteredAvailable
        .map(
          (b) => `
        <button type="button" class="book-picker-item${b.id === state.selectedIssueBookId ? " selected" : ""}" data-pick-id="${escapeHtml(b.id)}">
          <span class="book-id-pill">#${escapeHtml(b.id)}</span>
          <div class="book-picker-main">
            <div class="book-picker-title">${escapeHtml(b.title)}</div>
            <div class="book-picker-sub">by ${escapeHtml(b.author)} &bull; Shelf ${escapeHtml(b.shelf)}</div>
          </div>
        </button>
      `
        )
        .join("");
    }

    updateSelectedBookPreview();
    updateDuePreview();

    // Populate Return Book list
    $("activeCheckoutsBadge").textContent = `${issued.length} Active`;
    const q = state.returnSearch.trim().toLowerCase();
    const filteredIssued = q
      ? issued.filter(
          (b) =>
            b.id.toLowerCase().includes(q) ||
            b.title.toLowerCase().includes(q) ||
            (b.issued_to || "").toLowerCase().includes(q) ||
            (b.student_id || "").toLowerCase().includes(q)
        )
      : issued;

    const listEl = $("issuedBooksList");
    if (filteredIssued.length === 0) {
      listEl.innerHTML = `<div class="empty-state"><p>${
        issued.length === 0 ? "All books are currently available on shelves." : "No active checkouts match your filter."
      }</p></div>`;
      return;
    }

    listEl.innerHTML = filteredIssued
      .map(
        (b) => `
      <div class="issued-item">
        <div class="issued-item-info">
          <div>
            <span class="book-id-pill">#${escapeHtml(b.id)}</span>
            <strong>${escapeHtml(b.title)}</strong>
          </div>
          <div class="issued-item-meta">
            Borrower: <strong>${escapeHtml(b.issued_to || "Member")}</strong>${
          b.student_id ? ` (${escapeHtml(b.student_id)})` : ""
        } &bull; Due: ${escapeHtml(b.due_date || "N/A")}
          </div>
        </div>
        <div class="actions-cell">
          ${statusBadgeHtml(b)}
          <button class="btn btn-emerald btn-sm" data-return-id="${escapeHtml(b.id)}">Return Book</button>
        </div>
      </div>
    `
      )
      .join("");
  }

  // 4. Activity Logs Rendering
  function renderLogs() {
    const items =
      state.logFilter === "all"
        ? state.history
        : state.history.filter((h) => h.action === state.logFilter);

    $("historyList").innerHTML = items.length
      ? items
          .map(
            (h) => `
          <div class="history-item">
            <span class="history-action ${escapeHtml(h.action)}">${escapeHtml(h.action)}</span>
            <div class="history-body">
              <div class="history-title">#${escapeHtml(h.book_id)} &mdash; ${escapeHtml(h.title)}</div>
              <div class="history-details">${escapeHtml(h.details)}</div>
            </div>
            <div class="history-time">${escapeHtml(h.timestamp)}</div>
          </div>
        `
          )
          .join("")
      : `<p class="muted">No log entries match this filter.</p>`;
  }

  function renderAll() {
    renderDashboard();
    renderCatalog();
    renderCirculation();
    renderLogs();
  }

  // Add / Edit Book Modal
  function openAddBookModal() {
    state.editingBookId = null;
    $("bookModalTitle").textContent = "Add New Book Record";
    $("bookSubmitBtn").textContent = "Add Book";
    $("bookIdInput").value = "";
    $("bookIdInput").disabled = false;
    $("bookTitleInput").value = "";
    $("bookAuthorInput").value = "";
    $("bookCategoryInput").value = "Cyber Security";
    $("bookShelfInput").value = "Main";
    openModal("bookModal");
    $("bookIdInput").focus();
  }

  function openEditBookModal(bookId) {
    const book = state.allBooks.find((b) => b.id === bookId);
    if (!book) return;
    state.editingBookId = bookId;
    $("bookModalTitle").textContent = `Edit Book #${bookId}`;
    $("bookSubmitBtn").textContent = "Update Book";
    $("bookIdInput").value = book.id;
    $("bookIdInput").disabled = true;
    $("bookTitleInput").value = book.title;
    $("bookAuthorInput").value = book.author;
    $("bookCategoryInput").value = book.category;
    $("bookShelfInput").value = book.shelf;
    openModal("bookModal");
    $("bookTitleInput").focus();
  }

  $("btnAddBookTop").addEventListener("click", openAddBookModal);

  $("bookForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      id: $("bookIdInput").value.trim(),
      title: $("bookTitleInput").value.trim(),
      author: $("bookAuthorInput").value.trim(),
      category: $("bookCategoryInput").value.trim(),
      shelf: $("bookShelfInput").value.trim(),
    };
    if (!state.editingBookId && !payload.id) {
      showToast("Book ID cannot be empty.", true);
      return;
    }
    if (!payload.title || !payload.author) {
      showToast("Title and Author cannot be blank.", true);
      return;
    }
    const btn = $("bookSubmitBtn");
    btn.disabled = true;
    try {
      const res = state.editingBookId
        ? await api(`/api/books/${encodeURIComponent(state.editingBookId)}`, {
            method: "PUT",
            body: JSON.stringify(payload),
          })
        : await api("/api/books", {
            method: "POST",
            body: JSON.stringify(payload),
          });
      showToast(res.message);
      closeModal("bookModal");
      await loadData();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
    }
  });

  // Confirm Dialog
  function openConfirm(title, message, callback) {
    $("confirmTitle").textContent = title;
    $("confirmMessage").textContent = message;
    state.confirmCallback = callback;
    openModal("confirmModal");
  }

  $("confirmProceedBtn").addEventListener("click", async () => {
    const cb = state.confirmCallback;
    closeModal("confirmModal");
    if (cb) await cb();
  });

  // Catalog Edit / Delete
  function handleCatalogAction(e) {
    const btn = e.target.closest("[data-action]");
    if (!btn) return;
    const { action, id } = btn.dataset;
    if (action === "edit") openEditBookModal(id);
    else if (action === "delete") {
      const book = state.allBooks.find((b) => b.id === id);
      openConfirm(
        "Delete Book Record",
        `Remove "${book ? book.title : id}" (#${id}) from the inventory?`,
        async () => {
          try {
            const res = await api(`/api/books/${encodeURIComponent(id)}`, { method: "DELETE" });
            showToast(res.message);
            await loadData();
          } catch (err) {
            showToast(err.message, true);
          }
        }
      );
    }
  }

  $("bookTableBody").addEventListener("click", handleCatalogAction);

  // Circulation Desk Events
  $("circBookSearch").addEventListener("input", (e) => {
    state.issueSearch = e.target.value;
    $("clearCircSearch").hidden = !state.issueSearch;
    renderCirculation();
  });

  $("clearCircSearch").addEventListener("click", () => {
    state.issueSearch = "";
    $("circBookSearch").value = "";
    $("clearCircSearch").hidden = true;
    renderCirculation();
  });

  $("circBookResults").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-pick-id]");
    if (!btn) return;
    state.selectedIssueBookId = btn.dataset.pickId;
    renderCirculation();
  });

  $("circLoanDays").addEventListener("change", updateDuePreview);

  $("circulationIssueForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const bookId = $("circSelectedBookId").value;
    const borrower = $("circBorrowerInput").value.trim();
    if (!bookId) {
      showToast("Please select an available book first.", true);
      return;
    }
    if (!borrower) {
      showToast("Borrower Name cannot be blank.", true);
      $("circBorrowerInput").focus();
      return;
    }
    const btn = $("circIssueBtn");
    btn.disabled = true;
    try {
      const res = await api(`/api/books/${encodeURIComponent(bookId)}/issue`, {
        method: "POST",
        body: JSON.stringify({
          borrower,
          student_id: $("circStudentIdInput").value.trim(),
          days: Number($("circLoanDays").value),
        }),
      });
      $("circBorrowerInput").value = "";
      $("circStudentIdInput").value = "";
      state.issueSearch = "";
      $("circBookSearch").value = "";
      $("clearCircSearch").hidden = true;
      showToast(res.message);
      await loadData();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
    }
  });

  $("issuedBooksList").addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-return-id]");
    if (!btn) return;
    const bookId = btn.dataset.returnId;
    try {
      const res = await api(`/api/books/${encodeURIComponent(bookId)}/return`, { method: "POST" });
      showToast(res.message);
      await loadData();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  $("returnSearchInput").addEventListener("input", (e) => {
    state.returnSearch = e.target.value;
    renderCirculation();
  });

  // Reset Defaults
  $("btnResetDefaults").addEventListener("click", () => {
    openConfirm(
      "Reset Catalog to Defaults",
      "Restore the original 4 SMIU Library books (IDs 101-104) and clear custom edits?",
      async () => {
        try {
          const res = await api("/api/reset", { method: "POST" });
          showToast(res.message);
          await loadData();
        } catch (err) {
          showToast(err.message, true);
        }
      }
    );
  });

  // Catalog Filters & Search
  let searchTimer = null;
  $("searchInput").addEventListener("input", (e) => {
    state.searchQuery = e.target.value;
    $("clearSearch").hidden = !state.searchQuery;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(loadData, 140);
  });

  $("clearSearch").addEventListener("click", () => {
    state.searchQuery = "";
    $("searchInput").value = "";
    $("clearSearch").hidden = true;
    loadData();
  });

  $("statusFilter").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-status]");
    if (!btn) return;
    state.statusFilter = btn.dataset.status;
    $("statusFilter").querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    loadData();
  });

  $("categoryFilter").addEventListener("change", (e) => {
    state.categoryFilter = e.target.value;
    loadData();
  });

  $("sortSelect").addEventListener("change", (e) => {
    state.sortBy = e.target.value;
    renderCatalog();
  });

  // Log Filter
  $("logFilter").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-log]");
    if (!btn) return;
    state.logFilter = btn.dataset.log;
    $("logFilter").querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    renderLogs();
  });

  // Keyboard shortcuts
  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && document.activeElement.tagName !== "INPUT" && document.activeElement.tagName !== "TEXTAREA") {
      e.preventDefault();
      switchView("catalog");
      $("searchInput").focus();
    } else if (e.key === "Escape") {
      document.querySelectorAll(".modal-backdrop").forEach((m) => (m.hidden = true));
      closeSidebar();
    }
  });

  loadData();
})();
