(() => {
  "use strict";

  const API = ((window.APP_CONFIG && window.APP_CONFIG.API_URL) || "").replace(/\/$/, "");
  const state = { token: localStorage.getItem("lib_token"), user: null, tab: "catalog" };

  const $ = (sel) => document.querySelector(sel);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const isAdmin = () => state.user && state.user.role === "admin";

  // ---------- уведомления ----------
  let toastTimer;
  function toast(message, type = "success") {
    const el = $("#toast");
    el.textContent = message;
    el.className = "show " + type;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (el.className = ""), 3500);
  }

  // ---------- работа с API ----------
  function formatError(data, status) {
    if (!data) return "Ошибка сервера (" + status + ")";
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail)) {
      return data.detail.map((e) => (e.loc ? e.loc.slice(1).join(".") + ": " : "") + e.msg).join("; ");
    }
    return "Ошибка (" + status + ")";
  }

  async function api(path, opts = {}) {
    const headers = {};
    if (state.token) headers["Authorization"] = "Bearer " + state.token;  // JWT в каждом запросе
    let body;
    if (opts.form) body = new URLSearchParams(opts.form);
    else if (opts.json !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(opts.json); }

    let res;
    try {
      res = await fetch(API + path, { method: opts.method || "GET", headers, body });
    } catch (e) {
      throw new Error("Нет соединения с сервером");
    }
    if (res.status === 401 && state.token) {          // токен истёк или недействителен
      logout(false);
      throw new Error("Сессия истекла, войдите заново");
    }
    if (res.status === 204) return null;
    const data = await res.json().catch(() => null);
    if (!res.ok) throw new Error(formatError(data, res.status));
    return data;
  }

  // Обёртка: выполняет действие и показывает ошибку тостом
  async function run(fn) {
    try { await fn(); } catch (e) { toast(e.message, "error"); }
  }

  // ---------- аутентификация ----------
  function showAuth() {
    $("#auth-view").hidden = false;
    $("#app-view").hidden = true;
    $("#topbar").hidden = true;
  }

  function logout(notify = true) {
    state.token = null;
    state.user = null;
    localStorage.removeItem("lib_token");
    showAuth();
    if (notify) toast("Вы вышли из аккаунта");
  }

  async function loadUser() {
    state.user = await api("/auth/me");
    $("#auth-view").hidden = true;
    $("#app-view").hidden = false;
    $("#topbar").hidden = false;
    $("#who-email").textContent = state.user.email;
    const role = $("#who-role");
    role.textContent = isAdmin() ? "администратор" : "читатель";
    role.className = "badge" + (isAdmin() ? " admin" : "");
    state.tab = isAdmin() ? "dashboard" : "catalog";
    renderTabs();
    await show();
  }

  async function login(email, password) {
    const data = await api("/auth/login", { method: "POST", form: { username: email, password } });
    state.token = data.access_token;
    localStorage.setItem("lib_token", state.token);
    await loadUser();
  }

  // ---------- вкладки ----------
  function tabsFor() {
    const base = [["catalog", "Каталог"], ["loans", isAdmin() ? "Все выдачи" : "Мои выдачи"],
                  ["reservations", isAdmin() ? "Все брони" : "Мои брони"]];
    return isAdmin() ? [["dashboard", "Дашборд"], ...base, ["members", "Читатели"], ["users", "Пользователи"]]
                     : [...base, ["profile", "Профиль"]];
  }

  function renderTabs() {
    $("#tabs").innerHTML = tabsFor().map(([id, label]) =>
      `<button class="tab ${id === state.tab ? "active" : ""}" data-action="tab" data-tab="${id}">${label}</button>`).join("");
  }

  const views = { dashboard: viewDashboard, catalog: viewCatalog, loans: viewLoans, reservations: viewReservations,
                  profile: viewProfile, members: viewMembers, users: viewUsers };

  async function show() {
    renderTabs();
    $("#content").innerHTML = '<p class="muted">Загрузка…</p>';
    await run(() => views[state.tab]());
  }

  const table = (head, rows, rowClass = () => "") =>
    rows.length
      ? `<div class="table-wrap"><table><thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>` +
        rows.map((r) => `<tr class="${rowClass(r)}">${r.cells.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("") +
        "</tbody></table></div>"
      : '<p class="muted">Пока ничего нет.</p>';

  // ---------- дашборд администратора ----------
  async function viewDashboard() {
    const s = await api("/stats");
    const max = Math.max(1, ...s.loans_by_day.map((d) => d.count));
    const tiles = [["Книг в каталоге", s.books], ["Свободно экз.", `${s.copies_available}/${s.copies_total}`], ["Читателей", s.members],
                   ["На руках", s.active_loans], ["Просрочено", s.overdue], ["Штрафы, тг", s.unpaid_fines]];
    $("#content").innerHTML = '<div class="tiles">' + tiles.map(([l, v]) => `<div class="tile"><b>${v}</b><span>${l}</span></div>`).join("") + "</div>" +
      '<div class="card"><h2>Выдачи за 14 дней</h2><div class="chart-wrap"><div class="chart">' +
      s.loans_by_day.map((d, i) => `<div class="bar" style="--h:${(d.count / max) * 100}%;animation-delay:${i * 40}ms"><em>${d.count || ""}</em><small class="muted">${d.date.slice(5)}</small></div>`).join("") +
      '</div></div></div><div class="card"><h2>Топ книг</h2>' +
      (s.top_books.length ? s.top_books.map((t, i) => `<div class="top"><span>${i + 1}. ${esc(t.title)}</span><b>${t.loans}</b></div>`).join("") : '<p class="muted">Выдач пока нет.</p>') + "</div>";
  }

  // ---------- каталог ----------
  async function viewCatalog() {
    const search = ($("#f-search") || {}).value || "";
    const onlyAvail = ($("#f-avail") || {}).checked || false;
    const qs = new URLSearchParams({ limit: "100" });
    if (search) qs.set("search", search);
    if (onlyAvail) qs.set("available_only", "true");

    const reqs = [api("/books?" + qs)];
    if (!isAdmin()) reqs.push(api("/reservations"), api("/loans?status=active"));
    const [books, reservations = [], activeLoans = []] = await Promise.all(reqs);

    const ready = new Set(reservations.filter((r) => r.status === "ready").map((r) => r.book_id));
    const waiting = new Set(reservations.filter((r) => r.status === "waiting").map((r) => r.book_id));
    const held = new Set(activeLoans.map((l) => l.book_id));

    const rows = books.map((b) => {
      let actions = "";
      if (!isAdmin()) {
        if (held.has(b.id)) actions = '<span class="badge ok">У вас на руках</span>';
        else if (ready.has(b.id)) actions = `<button class="btn small" data-action="borrow" data-id="${b.id}">Взять (бронь готова)</button>`;
        else if (b.available_copies > 0) actions = `<button class="btn small" data-action="borrow" data-id="${b.id}">Взять</button>`;
        else if (waiting.has(b.id)) actions = '<span class="badge warn">Вы в очереди</span>';
        else actions = `<button class="btn small ghost" data-action="reserve" data-id="${b.id}">Забронировать</button>`;
      } else {
        actions = `<button class="btn small ghost" data-action="copies" data-id="${b.id}" data-total="${b.total_copies}">Копии</button>
                   <button class="btn small danger" data-action="del-book" data-id="${b.id}">Удалить</button>`;
      }
      const COVERS = [["#24443c","#0d1b18"], ["#6a2a3a","#26101a"], ["#243558","#0c1326"], ["#7a5230","#2b1c0e"], ["#41396a","#17142c"], ["#2f5360","#0e1e24"], ["#5f5a3a","#211f12"], ["#573650","#1d111b"]];
      const hue = [...b.title].reduce((h, c) => (h * 31 + c.charCodeAt(0)) % 360, 7);   // цвет обложки из названия
      const [c1, c2] = COVERS[hue % COVERS.length];
      return `<article class="book" style="--c1:${c1};--c2:${c2}"><div class="cover"><b>${esc(b.title)}</b><i>${esc(b.author)}</i></div>
        <div class="info"><span class="copies ${b.available_copies ? "" : "none"}">${b.available_copies}/${b.total_copies} <small>свободно</small></span>
        <div class="row-actions">${actions}</div></div></article>`;
    });

    const adminForm = isAdmin() ? `
      <div class="card"><h3>Добавить книгу</h3>
        <form id="book-form" class="toolbar">
          <label>Название <input name="title" required maxlength="200"></label>
          <label>Автор <input name="author" required maxlength="100"></label>
          <label>ISBN <input name="isbn" required pattern="\\d{10}(\\d{3})?" title="10 или 13 цифр"></label>
          <label>Копий <input name="total_copies" type="number" min="1" max="1000" value="1" required></label>
          <button class="btn" type="submit">Добавить</button>
        </form></div>` : "";

    $("#content").innerHTML = adminForm + `<div class="card"><h2>Каталог</h2>
      <div class="toolbar">
        <label>Поиск по названию <input id="f-search" value="${esc(search)}"></label>
        <label style="flex:0;flex-direction:row;align-items:center;gap:6px"><input id="f-avail" type="checkbox" ${onlyAvail ? "checked" : ""}> только доступные</label>
        <button class="btn ghost" data-action="search">Найти</button>
      </div>` + (rows.length ? '<div class="grid">' + rows.join("") + "</div>" : '<p class="muted">Ничего не найдено.</p>') + "</div>";
  }

  // ---------- справочники для таблиц ----------
  async function allBooks() {
    const out = [];
    for (let skip = 0; ; skip += 100) {
      const page = await api(`/books?limit=100&skip=${skip}`);
      out.push(...page);
      if (page.length < 100) return out;
    }
  }
  const memberNames = async () =>
    isAdmin() ? Object.fromEntries((await api("/members")).map((m) => [m.id, m.name])) : {};

  // ---------- выдачи ----------
  async function viewLoans() {
    const [loans, books, names] = await Promise.all([api("/loans"), allBooks(), memberNames()]);
    const title = Object.fromEntries(books.map((b) => [b.id, b.title]));
    const today = new Date().toISOString().slice(0, 10);
    const isOver = (l) => l.status === "active" && l.due_date < today;

    const rows = loans.slice().reverse().map((l) => {
      let action = "";
      if (l.status === "active") {
        action = isAdmin()
          ? `<input type="date" id="rd-${l.id}" title="Дата возврата (для демонстрации штрафа)">
             <button class="btn small" data-action="return" data-id="${l.id}">Вернуть</button>`
          : `<button class="btn small" data-action="return" data-id="${l.id}">Вернуть</button>`;
      }
      const status = l.status === "returned" ? '<span class="badge">возвращена</span>'
        : isOver(l) ? '<span class="badge bad">просрочена</span>' : '<span class="badge ok">на руках</span>';
      const cells = [l.id, esc(title[l.book_id] || "Книга #" + l.book_id)];
      if (isAdmin()) cells.push(esc(names[l.member_id] || "читатель #" + l.member_id));
      cells.push(l.borrowed_at, l.due_date, status, l.fine ? l.fine + " тг" : "—", `<div class="row-actions">${action}</div>`);
      return { cells, over: isOver(l) };
    });
    const head = ["№", "Книга", ...(isAdmin() ? ["Читатель"] : []), "Выдана", "Вернуть до", "Статус", "Штраф", ""];
    $("#content").innerHTML = '<div class="card"><h2>' + (isAdmin() ? "Все выдачи" : "Мои выдачи") + "</h2>" +
      table(head, rows, (r) => (r.over ? "overdue" : "")) + "</div>";
  }

  // ---------- брони ----------
  const RES_STATUS = { waiting: ["в очереди", "warn"], ready: ["готова — можно взять", "ok"],
                       fulfilled: ["выполнена", ""], cancelled: ["отменена", ""] };

  async function viewReservations() {
    const [items, books, names] = await Promise.all([api("/reservations"), allBooks(), memberNames()]);
    const title = Object.fromEntries(books.map((b) => [b.id, b.title]));
    const rows = items.slice().reverse().map((r) => {
      const [label, cls] = RES_STATUS[r.status];
      const cancel = ["waiting", "ready"].includes(r.status)
        ? `<button class="btn small ghost" data-action="cancel-res" data-id="${r.id}">Отменить</button>` : "";
      const cells = [r.id, esc(title[r.book_id] || "Книга #" + r.book_id)];
      if (isAdmin()) cells.push(esc(names[r.member_id] || "читатель #" + r.member_id));
      cells.push(`<span class="badge ${cls}">${label}</span>`, esc(r.created_at.replace("T", " ").slice(0, 16)), cancel);
      return { cells };
    });
    const head = ["№", "Книга", ...(isAdmin() ? ["Читатель"] : []), "Статус", "Создана", ""];
    $("#content").innerHTML = '<div class="card"><h2>' + (isAdmin() ? "Все брони" : "Мои брони") + "</h2>" +
      table(head, rows) + "</div>";
  }

  // ---------- профиль ----------
  async function viewProfile() {
    const m = await api("/members/" + state.user.member_id);
    $("#content").innerHTML = `<div class="card narrow" style="margin:0"><h2>Профиль</h2>
      <p>Email: <b>${esc(m.email)}</b></p>
      <p>Неоплаченный штраф: <b>${m.unpaid_fines} тг</b> ${m.unpaid_fines > 0 ? '<span class="badge bad">выдача книг заблокирована</span>' : ""}</p>
      <p class="muted">Штраф оплачивается у библиотекаря.</p>
      <form id="profile-form" class="stack"><label>Имя <input name="name" value="${esc(m.name)}" required minlength="2" maxlength="100"></label>
      <button class="btn" type="submit">Сохранить</button></form></div>`;
  }

  // ---------- админ: читатели и пользователи ----------
  async function viewMembers() {
    const members = await api("/members");
    const rows = members.map((m) => ({ cells: [m.id, esc(m.name), esc(m.email),
      m.unpaid_fines ? `<span class="badge bad">${m.unpaid_fines} тг</span>` : "—",
      `<div class="row-actions">
         ${m.unpaid_fines ? `<button class="btn small" data-action="pay" data-id="${m.id}" data-debt="${m.unpaid_fines}">Принять оплату</button>` : ""}
         <button class="btn small danger" data-action="del-member" data-id="${m.id}">Удалить</button></div>`] }));
    $("#content").innerHTML = '<div class="card"><h2>Читатели</h2>' + table(["№", "Имя", "Email", "Штраф", ""], rows) + "</div>";
  }

  async function viewUsers() {
    const users = await api("/users");
    const rows = users.map((u) => ({ cells: [u.id, esc(u.email),
      u.role === "admin" ? '<span class="badge admin">admin</span>' : '<span class="badge">user</span>',
      u.is_active ? '<span class="badge ok">активен</span>' : '<span class="badge bad">отключён</span>',
      u.member_id ?? "—",
      `<div class="row-actions">
         <button class="btn small ghost" data-action="role" data-id="${u.id}" data-role="${u.role === "admin" ? "user" : "admin"}">
           ${u.role === "admin" ? "Сделать user" : "Сделать admin"}</button>
         <button class="btn small ghost" data-action="active" data-id="${u.id}" data-active="${u.is_active ? "false" : "true"}">
           ${u.is_active ? "Отключить" : "Включить"}</button></div>`] }));
    $("#content").innerHTML = '<div class="card"><h2>Пользователи</h2>' +
      table(["№", "Email", "Роль", "Статус", "Читатель №", ""], rows) + "</div>";
  }

  // ---------- действия (по кнопкам) ----------
  const refresh = () => show();
  const done = (msg) => { toast(msg); return refresh(); };

  const actions = {
    logout: () => logout(),
    tab: (d) => { state.tab = d.tab; return show(); },
    "auth-tab": (d) => {
      $("#login-form").hidden = d.tab !== "login";
      $("#register-form").hidden = d.tab !== "register";
      document.querySelectorAll("#auth-tabs .tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === d.tab));
    },
    search: () => viewCatalog(),
    borrow: async (d) => { await api("/loans", { method: "POST", json: { member_id: state.user.member_id, book_id: +d.id } }); await done("Книга выдана на 14 дней"); },
    reserve: async (d) => { await api("/reservations", { method: "POST", json: { member_id: state.user.member_id, book_id: +d.id } }); await done("Бронь оформлена"); },
    "cancel-res": async (d) => { await api("/reservations/" + d.id, { method: "DELETE" }); await done("Бронь отменена"); },
    return: async (d) => {
      const dateEl = $("#rd-" + d.id);
      const qs = dateEl && dateEl.value ? "?returned_on=" + encodeURIComponent(dateEl.value) : "";
      const loan = await api(`/loans/${d.id}/return${qs}`, { method: "POST" });
      await done(loan.fine ? `Книга возвращена. Штраф: ${loan.fine} тг` : "Книга возвращена");
    },
    "del-book": async (d) => { if (!confirm("Удалить книгу?")) return; await api("/books/" + d.id, { method: "DELETE" }); await done("Книга удалена"); },
    copies: async (d) => {
      const v = prompt("Новое общее число копий:", d.total);
      if (v === null) return;
      await api("/books/" + d.id, { method: "PATCH", json: { total_copies: parseInt(v, 10) } });
      await done("Количество копий обновлено");
    },
    pay: async (d) => {
      const v = prompt(`Сумма оплаты (долг ${d.debt} тг):`, d.debt);
      if (v === null) return;
      await api(`/members/${d.id}/fines/payments`, { method: "POST", json: { amount: parseInt(v, 10) } });
      await done("Оплата принята");
    },
    "del-member": async (d) => { if (!confirm("Удалить читателя?")) return; await api("/members/" + d.id, { method: "DELETE" }); await done("Читатель удалён"); },
    role: async (d) => { await api("/users/" + d.id, { method: "PATCH", json: { role: d.role } }); await done("Роль изменена"); },
    active: async (d) => { await api("/users/" + d.id, { method: "PATCH", json: { is_active: d.active === "true" } }); await done("Статус изменён"); },
  };

  document.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-action]");
    if (!btn || btn.disabled) return;
    const fn = actions[btn.dataset.action];
    if (fn) run(() => fn(btn.dataset));
  });

  // ---------- формы ----------
  const formData = (form) => Object.fromEntries(new FormData(form).entries());

  document.addEventListener("submit", (e) => {
    e.preventDefault();
    const f = e.target;
    const d = formData(f);
    if (f.id === "login-form") run(() => login(d.email, d.password));
    else if (f.id === "register-form") run(async () => {
      await api("/auth/register", { method: "POST", json: { email: d.email, full_name: d.full_name, password: d.password } });
      await login(d.email, d.password);
      toast("Аккаунт создан");
    });
    else if (f.id === "book-form") run(async () => {
      await api("/books", { method: "POST", json: { ...d, total_copies: parseInt(d.total_copies, 10) } });
      f.reset();
      await done("Книга добавлена");
    });
    else if (f.id === "profile-form") run(async () => {
      await api("/members/" + state.user.member_id, { method: "PATCH", json: { name: d.name } });
      await done("Профиль обновлён");
    });
  });

  // ---------- старт ----------
  (async function init() {
    if (!state.token) return showAuth();
    try { await loadUser(); } catch (e) { logout(false); }
  })();
})();
