/* RentaSpace UI Interactions — shadcn/ui Dialog, Alerts, Mobile Sheet & Live Price Estimator */
(function () {
  "use strict";

  // 1. Subtle navbar elevation on scroll
  var nav = document.querySelector(".ui-nav");
  if (nav) {
    var onScroll = function () {
      nav.classList.toggle("is-scrolled", window.scrollY > 8);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  // 2. Mobile navigation drawer toggle
  var menuBtn = document.getElementById("ui-menu-toggle");
  var mobileDrawer = document.getElementById("ui-mobile-drawer");
  if (menuBtn && mobileDrawer) {
    menuBtn.addEventListener("click", function () {
      var open = mobileDrawer.classList.toggle("is-open");
      menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  // 3. Dismissible Alert messages
  document.querySelectorAll("[data-dismiss-alert]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var alertEl = btn.closest(".ui-alert");
      if (!alertEl) return;
      alertEl.style.transition = "opacity 180ms ease, transform 180ms ease";
      alertEl.style.opacity = "0";
      alertEl.style.transform = "translateY(-4px)";
      setTimeout(function () {
        alertEl.remove();
      }, 190);
    });
  });

  // 4. Password visibility toggles
  document.querySelectorAll("[data-toggle-password]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var wrap = btn.closest(".ui-input-wrap");
      var input = wrap && wrap.querySelector("input");
      if (!input) return;
      var showing = input.type === "text";
      input.type = showing ? "password" : "text";
      btn.setAttribute("aria-label", showing ? "Show password" : "Hide password");
      btn.setAttribute("aria-pressed", showing ? "false" : "true");
    });
  });

  // 5. Accessible shadcn AlertDialog for destructive/confirm POST actions
  var backdrop = document.getElementById("ui-confirm-backdrop");
  var titleEl = document.getElementById("ui-confirm-title");
  var descEl = document.getElementById("ui-confirm-desc");
  var okBtn = document.getElementById("ui-confirm-ok");
  var cancelBtn = document.getElementById("ui-confirm-cancel");
  var pendingForm = null;

  function closeDialog() {
    if (!backdrop) return;
    backdrop.classList.remove("is-open");
    backdrop.setAttribute("aria-hidden", "true");
    pendingForm = null;
  }

  if (backdrop && titleEl && descEl && okBtn && cancelBtn) {
    document.querySelectorAll("form[data-confirm-title]").forEach(function (form) {
      form.addEventListener("submit", function (e) {
        if (form.dataset.confirmed === "1") return;
        e.preventDefault();
        pendingForm = form;
        titleEl.textContent = form.dataset.confirmTitle || "Confirm action";
        descEl.textContent = form.dataset.confirmBody || "Are you sure you want to continue?";
        okBtn.textContent = form.dataset.confirmLabel || "Confirm";
        okBtn.className = "ui-btn " + (form.dataset.confirmVariant || "ui-btn-destructive");
        backdrop.classList.add("is-open");
        backdrop.setAttribute("aria-hidden", "false");
        cancelBtn.focus();
      });
    });

    okBtn.addEventListener("click", function () {
      if (!pendingForm) return;
      pendingForm.dataset.confirmed = "1";
      var f = pendingForm;
      closeDialog();
      f.submit();
    });

    cancelBtn.addEventListener("click", closeDialog);
    backdrop.addEventListener("click", function (e) {
      if (e.target === backdrop) closeDialog();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && backdrop.classList.contains("is-open")) {
        closeDialog();
      }
    });
  }

  // 6. Live client-side reservation price estimator (UX preview only; server computes authoritative total)
  var estimateBox = document.querySelector("[data-price-estimator]");
  if (estimateBox) {
    var rate = parseFloat(estimateBox.dataset.dailyRate || "0");
    var startInput = document.getElementById("id_start_date");
    var endInput = document.getElementById("id_end_date");
    var qtyInput = document.getElementById("id_quantity");
    var breakdownEl = estimateBox.querySelector("[data-estimate-breakdown]");
    var totalEl = estimateBox.querySelector("[data-estimate-total]");

    var fmt = function (num) {
      return "\u20B1" + num.toLocaleString("en-PH", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    };

    var recalc = function () {
      if (!startInput || !endInput || !qtyInput || !rate) return;
      var s = startInput.value ? new Date(startInput.value + "T00:00:00") : null;
      var e = endInput.value ? new Date(endInput.value + "T00:00:00") : null;
      var q = parseInt(qtyInput.value || "1", 10);
      if (s && e && !isNaN(s) && !isNaN(e) && e >= s && q >= 1) {
        var days = Math.round((e - s) / 86400000) + 1;
        var total = days * rate * q;
        breakdownEl.textContent =
          fmt(rate) + " \u00D7 " + days + " day" + (days === 1 ? "" : "s") + " \u00D7 " + q + " unit" + (q === 1 ? "" : "s");
        totalEl.textContent = fmt(total);
        estimateBox.style.display = "";
      } else {
        estimateBox.style.display = "none";
      }
    };

    [startInput, endInput, qtyInput].forEach(function (el) {
      if (el) {
        el.addEventListener("input", recalc);
        el.addEventListener("change", recalc);
      }
    });
    recalc();
  }
})();
