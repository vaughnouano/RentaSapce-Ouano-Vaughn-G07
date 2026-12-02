/* RentaSpace UI Interactions
   shadcn/ui AlertDialog, Apple Spring Micro-Interactions, Hero Parallax,
   Card Spotlight & Tilt, Scroll Reveal, Animated KPIs, and Live Price Estimator */
(function () {
  "use strict";

  var prefersReduced =
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // 1. Navbar frosted vibrancy elevation on scroll
  var nav = document.querySelector(".ui-nav");
  if (nav) {
    var onScroll = function () {
      nav.classList.toggle("is-scrolled", window.scrollY > 8);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  // 2. Mobile navigation drawer
  var menuBtn = document.getElementById("ui-menu-toggle");
  var mobileDrawer = document.getElementById("ui-mobile-drawer");
  if (menuBtn && mobileDrawer) {
    menuBtn.addEventListener("click", function () {
      var open = mobileDrawer.classList.toggle("is-open");
      menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  // 3. Dismissible Alert banners
  document.querySelectorAll("[data-dismiss-alert]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var alertEl = btn.closest(".ui-alert");
      if (!alertEl) return;
      alertEl.style.transition = "opacity 200ms ease, transform 200ms ease";
      alertEl.style.opacity = "0";
      alertEl.style.transform = "translateY(-6px)";
      setTimeout(function () {
        alertEl.remove();
      }, 210);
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
        okBtn.className = "ui-btn ui-btn-pill " + (form.dataset.confirmVariant || "ui-btn-destructive");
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

  // 6. Live client-side reservation price estimator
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

  if (prefersReduced) return;

  // 7. Interactive Spotlight Sheen & Subtle Apple-Card 3D Micro-Tilt on Interactive Cards
  document.querySelectorAll(".ui-card-interactive").forEach(function (card) {
    card.addEventListener("mousemove", function (e) {
      var rect = card.getBoundingClientRect();
      var x = e.clientX - rect.left;
      var y = e.clientY - rect.top;
      card.style.setProperty("--mx", x + "px");
      card.style.setProperty("--my", y + "px");
      var rx = ((y / rect.height) - 0.5) * -3.5;
      var ry = ((x / rect.width) - 0.5) * 3.5;
      card.style.transform = "perspective(900px) translateY(-4px) rotateX(" + rx.toFixed(2) + "deg) rotateY(" + ry.toFixed(2) + "deg)";
    });
    card.addEventListener("mouseleave", function () {
      card.style.transform = "";
    });
  });

  // 8. Gentle Cursor Parallax on Hero Mascot Floating Props
  var hero = document.querySelector(".rs-hero");
  if (hero) {
    var layers = hero.querySelectorAll("[data-parallax]");
    if (layers.length) {
      hero.addEventListener("mousemove", function (e) {
        var rect = hero.getBoundingClientRect();
        var nx = (e.clientX - rect.left) / rect.width - 0.5;
        var ny = (e.clientY - rect.top) / rect.height - 0.5;
        layers.forEach(function (el) {
          var depth = parseFloat(el.dataset.parallax || "8");
          el.style.transform = "translate(" + (nx * depth).toFixed(1) + "px, " + (ny * depth).toFixed(1) + "px)";
        });
      });
      hero.addEventListener("mouseleave", function () {
        layers.forEach(function (el) {
          el.style.transform = "";
        });
      });
    }
  }

  // 9. Smooth Spring Count-Up for Dashboard KPI Numbers
  document.querySelectorAll(".ui-stat-value[data-count-to]").forEach(function (el) {
    var target = parseInt(el.dataset.countTo, 10);
    if (isNaN(target) || target <= 0) return;
    var duration = 680;
    var startTime = null;
    var step = function (ts) {
      if (!startTime) startTime = ts;
      var progress = Math.min((ts - startTime) / duration, 1);
      var eased = 1 - Math.pow(1 - progress, 3);
      el.textContent = String(Math.round(target * eased));
      if (progress < 1) requestAnimationFrame(step);
      else el.textContent = String(target);
    };
    requestAnimationFrame(step);
  });

  // 10. Progressive Scroll-Reveal for Below-the-Fold Sections
  if ("IntersectionObserver" in window) {
    var revealEls = document.querySelectorAll("[data-reveal]");
    var io = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.remove("js-reveal-pending");
            entry.target.classList.add("js-reveal-visible");
            io.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08, rootMargin: "0px 0px -24px 0px" }
    );
    revealEls.forEach(function (el) {
      var rect = el.getBoundingClientRect();
      if (rect.top > window.innerHeight * 0.96) {
        el.classList.add("js-reveal-pending");
        io.observe(el);
      }
    });
  }
})();
