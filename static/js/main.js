/* Student Achievement Vault - vanilla JS (no frameworks) */
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const icons = () => { if (window.lucide) window.lucide.createIcons(); };

  document.documentElement.classList.add("js");
  requestAnimationFrame(() => document.documentElement.classList.add("theme-ready"));

  /* ---------- theme (light / dark) ---------- */
  const applyTheme = (theme) => {
    const t = theme === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", t);
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", t === "light" ? "#f4f7fc" : "#05080f");
    $$("[data-theme-toggle]").forEach((btn) => {
      const nextLabel = t === "light" ? "Dark mode" : "Light mode";
      btn.setAttribute("aria-pressed", t === "light" ? "true" : "false");
      btn.setAttribute("title", `Switch to ${nextLabel.toLowerCase()}`);
      const lbl = $(".theme-label", btn);
      if (lbl) lbl.textContent = nextLabel;
    });
  };
  applyTheme(document.documentElement.getAttribute("data-theme") || localStorage.getItem("sav-theme") || "dark");
  $$("[data-theme-toggle]").forEach((btn) => btn.addEventListener("click", () => {
    const curr = document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark";
    const next = curr === "light" ? "dark" : "light";
    try { localStorage.setItem("sav-theme", next); } catch (e) {}
    applyTheme(next);
  }));
  window.addEventListener("storage", (e) => {
    if (e.key === "sav-theme" && (e.newValue === "light" || e.newValue === "dark")) applyTheme(e.newValue);
  });

  /* ---------- dynamic category -> subcategory ---------- */
  const achForm = $("[data-subcategory-map]");
  if (achForm) {
    let subMap = {};
    try { subMap = JSON.parse(achForm.dataset.subcategoryMap || "{}"); } catch (e) {}
    const catSelect = $("#category_id", achForm);
    const subWrap = $("#subcategory-wrap", achForm);
    const subSelect = $("#subcategory", achForm);
    if (catSelect && subWrap && subSelect) {
      const initialCat = catSelect.value;
      const initialSub = subSelect.dataset.selected || "";
      const syncSubcategories = (isInit) => {
        const opt = catSelect.options[catSelect.selectedIndex];
        const catName = opt ? (opt.dataset.catName || "").trim() : "";
        const list = catSelect.value && subMap[catName] ? [...subMap[catName]] : [];
        if (isInit && initialSub && catSelect.value === initialCat && catSelect.value && !list.includes(initialSub)) {
          list.push(initialSub);
        }
        subSelect.innerHTML = "";
        const placeholder = document.createElement("option");
        placeholder.value = "";
        placeholder.textContent = "Select subcategory";
        subSelect.appendChild(placeholder);

        if (!catSelect.value || list.length === 0) {
          subWrap.hidden = true;
          subWrap.classList.remove("is-visible");
          subSelect.disabled = true;
          subSelect.required = false;
          subSelect.value = "";
          return;
        }

        list.forEach((name) => {
          const o = document.createElement("option");
          o.value = name;
          o.textContent = name;
          subSelect.appendChild(o);
        });
        subWrap.hidden = false;
        subWrap.classList.add("is-visible");
        subSelect.disabled = false;
        subSelect.required = true;
        if (isInit && initialSub && list.includes(initialSub)) {
          subSelect.value = initialSub;
        } else {
          subSelect.value = "";
        }
      };
      syncSubcategories(true);
      catSelect.addEventListener("change", () => syncSubcategories(false));
    }
  }

  /* ---------- greeting ---------- */
  $$("[data-greeting]").forEach((el) => {
    const h = new Date().getHours();
    el.textContent = h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
  });

  /* ---------- toasts ---------- */
  $$(".toast").forEach((t, i) => {
    const close = () => { t.classList.add("out"); setTimeout(() => t.remove(), 380); };
    $(".x", t)?.addEventListener("click", close);
    setTimeout(close, 5200 + i * 600);
  });

  /* ---------- mobile sidebar ---------- */
  const sidebar = $(".sidebar");
  $("[data-menu]")?.addEventListener("click", () => sidebar?.classList.toggle("open"));
  document.addEventListener("click", (e) => {
    if (sidebar?.classList.contains("open") && !sidebar.contains(e.target) && !e.target.closest("[data-menu]")) {
      sidebar.classList.remove("open");
    }
  });

  /* ---------- scroll reveal ---------- */
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => entries.forEach((en) => {
      if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); }
    }), { threshold: 0.12 });
    $$(".reveal").forEach((el) => io.observe(el));
  } else { $$(".reveal").forEach((el) => el.classList.add("in")); }

  /* ---------- number count-up ---------- */
  $$("[data-count]").forEach((el) => {
    const target = parseInt(el.dataset.count, 10) || 0;
    if (target === 0 || matchMedia("(prefers-reduced-motion: reduce)").matches) { el.textContent = target; return; }
    const start = performance.now(), dur = 900;
    const tick = (now) => {
      const p = Math.min((now - start) / dur, 1);
      el.textContent = Math.round(target * (1 - Math.pow(1 - p, 3)));
      if (p < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });

  /* ---------- animated bars ---------- */
  requestAnimationFrame(() => setTimeout(() => {
    $$("[data-width]").forEach((el) => { el.style.width = el.dataset.width + "%"; });
  }, 80));

  /* ---------- donut chart ---------- */
  $$("[data-donut]").forEach((el) => {
    let items = [];
    try { items = JSON.parse(el.dataset.donut); } catch (e) { return; }
    const total = items.reduce((s, i) => s + i.value, 0);
    const r = 70, c = 2 * Math.PI * r;
    let svg = `<svg viewBox="0 0 180 180"><circle cx="90" cy="90" r="${r}" stroke="rgba(120,145,210,.22)"/>`;
    let offset = 0;
    const gap = total > 0 && items.filter((i) => i.value > 0).length > 1 ? 3 : 0;
    items.forEach((i) => {
      if (!i.value) return;
      const len = (i.value / total) * c;
      svg += `<circle cx="90" cy="90" r="${r}" stroke="${i.color}" stroke-linecap="butt"
        stroke-dasharray="0 ${c}" data-len="${Math.max(len - gap, 0)}" data-c="${c}" stroke-dashoffset="${-offset}"/>`;
      offset += len;
    });
    svg += "</svg>";
    el.insertAdjacentHTML("afterbegin", svg);
    setTimeout(() => $$("circle[data-len]", el).forEach((ci) => {
      ci.setAttribute("stroke-dasharray", `${ci.dataset.len} ${ci.dataset.c}`);
    }), 120);
  });

  /* ---------- password show/hide + strength ---------- */
  $$("[data-pw-toggle]").forEach((btn) => btn.addEventListener("click", () => {
    const input = btn.parentElement.querySelector("input");
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    btn.innerHTML = `<i data-lucide="${show ? "eye-off" : "eye"}"></i>`;
    icons();
  }));
  $$("[data-strength]").forEach((bar) => {
    const input = document.getElementById(bar.dataset.strength);
    input?.addEventListener("input", () => {
      const v = input.value;
      let s = 0;
      if (v.length >= 8) s++;
      if (/[A-Z]/.test(v) && /[a-z]/.test(v)) s++;
      if (/\d/.test(v)) s++;
      if (/[^A-Za-z0-9]/.test(v) || v.length >= 12) s++;
      const colors = ["#ff6b7d", "#ff6b7d", "#f5b94a", "#35d6a0", "#35d6a0"];
      const i = $("i", bar);
      i.style.width = (v ? Math.max(s, 1) * 25 : 0) + "%";
      i.style.background = colors[s];
    });
  });

  /* ---------- upload zone ---------- */
  const zone = $("[data-dropzone]");
  if (zone) {
    const input = $("input[type=file]", zone);
    const preview = $("#file-preview");
    const livePreview = $("#upload-live-preview");
    const errBox = $("#file-error");
    const MAX = parseInt(zone.dataset.max, 10);
    const ok = ["pdf", "jpg", "jpeg", "png"];
    let activeObjectUrl = null;
    const fmt = (b) => (b > 1048576 ? (b / 1048576).toFixed(1) + " MB" : Math.max(b / 1024, 0.1).toFixed(0) + " KB");
    const clearLive = () => {
      if (activeObjectUrl) { URL.revokeObjectURL(activeObjectUrl); activeObjectUrl = null; }
      if (livePreview) { livePreview.innerHTML = ""; livePreview.hidden = true; }
    };
    const fail = (msg) => {
      errBox.innerHTML = `<i data-lucide="alert-circle" style="width:14px;height:14px"></i> ${msg}`;
      errBox.hidden = false; zone.classList.add("has-error");
      input.value = ""; preview.classList.remove("show"); clearLive(); icons();
    };
    const show = (file) => {
      errBox.hidden = true; zone.classList.remove("has-error");
      const ext = file.name.split(".").pop().toLowerCase();
      if (!ok.includes(ext)) return fail("Unsupported file type. Use PDF, JPG, JPEG or PNG.");
      if (file.size > MAX) return fail(`File is too large (${fmt(file.size)}). Maximum is ${fmt(MAX)}.`);
      if (file.size === 0) return fail("The selected file is empty.");
      clearLive();
      activeObjectUrl = URL.createObjectURL(file);
      const thumb = $(".thumb", preview);
      thumb.innerHTML = ext === "pdf"
        ? '<i data-lucide="file-text" style="width:30px;height:30px"></i>'
        : `<img alt="Certificate preview" src="${activeObjectUrl}">`;
      $(".name", preview).textContent = file.name;
      $(".size", preview).textContent = `${ext.toUpperCase()} - ${fmt(file.size)}`;
      preview.classList.add("show");
      if (livePreview) {
        livePreview.innerHTML = ext === "pdf"
          ? `<iframe class="preview-frame" style="height:260px;margin-top:12px;border:1px solid var(--line-2);border-radius:var(--r)" title="Selected PDF preview" src="${activeObjectUrl}"></iframe>`
          : `<div class="preview-img" style="margin-top:12px;border:1px solid var(--line-2);border-radius:var(--r)"><img alt="Selected certificate preview" style="max-height:260px" src="${activeObjectUrl}"></div>`;
        livePreview.hidden = false;
      }
      icons();
    };
    input.addEventListener("change", () => input.files[0] && show(input.files[0]));
    ["dragenter", "dragover"].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.add("drag"); }));
    ["dragleave", "drop"].forEach((ev) => zone.addEventListener(ev, () => zone.classList.remove("drag")));
    zone.addEventListener("drop", (e) => {
      e.preventDefault();
      if (e.dataTransfer.files[0]) { input.files = e.dataTransfer.files; show(e.dataTransfer.files[0]); }
    });
    $("[data-clear-file]", preview)?.addEventListener("click", () => {
      input.value = ""; preview.classList.remove("show"); clearLive();
    });
  }

  /* ---------- certificate preview modal ---------- */
  const certDlg = $("#cert-preview-dialog");
  if (certDlg) {
    const cpTitle = $("#cp-title", certDlg);
    const cpMeta = $("#cp-meta", certDlg);
    const cpBody = $("#cp-body", certDlg);
    const cpOpen = $("#cp-open", certDlg);
    const cpDownload = $("#cp-download", certDlg);
    const cpRotate = $("#cp-rotate", certDlg);
    let rotation = 0;

    const openCertModal = (el) => {
      const url = el.dataset.url || el.getAttribute("href");
      if (!url) return;
      const mime = (el.dataset.mime || "").toLowerCase();
      cpTitle.textContent = el.dataset.title || "Certificate preview";
      cpMeta.textContent = el.dataset.meta || "";
      cpOpen.href = url;
      cpDownload.href = el.dataset.download || url;
      rotation = 0;
      cpBody.innerHTML = "";
      if (mime === "application/pdf") {
        cpRotate.hidden = true;
        const frame = document.createElement("iframe");
        frame.src = url;
        frame.title = cpTitle.textContent;
        cpBody.appendChild(frame);
      } else {
        cpRotate.hidden = false;
        const img = document.createElement("img");
        img.src = url;
        img.alt = cpTitle.textContent;
        cpBody.appendChild(img);
      }
      certDlg.showModal();
    };

    cpRotate?.addEventListener("click", () => {
      const img = $("img", cpBody);
      if (!img) return;
      rotation = (rotation + 90) % 360;
      img.style.transform = `rotate(${rotation}deg)`;
    });

    $$("[data-cert-preview]").forEach((el) => {
      el.addEventListener("click", (e) => { e.preventDefault(); openCertModal(el); });
      if (el.getAttribute("role") === "button") {
        el.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openCertModal(el); }
        });
      }
    });

    certDlg.addEventListener("click", (e) => {
      if (e.target === certDlg) certDlg.close();
    });
    certDlg.addEventListener("close", () => { cpBody.innerHTML = ""; });
  }

  /* ---------- confirm dialog for destructive forms ---------- */
  const confirmDlg = $("#confirm-dialog");
  let pendingForm = null;
  $$("form[data-confirm]").forEach((form) => form.addEventListener("submit", (e) => {
    if (form.dataset.confirmed || !confirmDlg) return;
    e.preventDefault(); pendingForm = form;
    $("#confirm-text", confirmDlg).textContent = form.dataset.confirm;
    confirmDlg.showModal();
  }));
  $("#confirm-yes")?.addEventListener("click", () => {
    if (pendingForm) { pendingForm.dataset.confirmed = "1"; confirmDlg.close(); pendingForm.submit(); }
  });
  $$("[data-close]").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));

  /* ---------- reject dialog (faculty) ---------- */
  const rejectDlg = $("#reject-dialog");
  $$("[data-reject]").forEach((btn) => btn.addEventListener("click", () => {
    $("form", rejectDlg).action = btn.dataset.action;
    $("#reject-title", rejectDlg).textContent = btn.dataset.title;
    $("textarea", rejectDlg).value = "";
    rejectDlg.showModal();
    $("textarea", rejectDlg).focus();
  }));

  /* ---------- tabs (admin) ---------- */
  const tabs = $$("[data-tab]");
  if (tabs.length) {
    const activate = (name) => {
      if (!$(`#pane-${name}`)) name = tabs[0].dataset.tab;
      tabs.forEach((t) => t.classList.toggle("active", t.dataset.tab === name));
      $$(".tab-pane").forEach((p) => p.classList.toggle("active", p.id === `pane-${name}`));
      $$("[data-bar]").forEach((el) => { el.style.width = el.dataset.width + "%"; });
    };
    tabs.forEach((t) => t.addEventListener("click", () => { history.replaceState(null, "", "#" + t.dataset.tab); activate(t.dataset.tab); }));
    activate(location.hash.slice(1) || tabs[0].dataset.tab);
  }

  /* ---------- auto-submit selects in filter bars ---------- */
  $$("form[data-autofilter] select").forEach((s) => s.addEventListener("change", () => s.form.submit()));

  icons();
})();
