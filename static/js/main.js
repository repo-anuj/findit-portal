/* FindIt – Shared UI interactions */

document.addEventListener("DOMContentLoaded", () => {
  // Mobile public navbar toggle
  const pubToggle = document.getElementById("mobileNavToggle");
  const pubInner = document.getElementById("publicNavInner");
  if (pubToggle && pubInner) {
    pubToggle.addEventListener("click", () => {
      pubInner.classList.toggle("mobile-open");
    });
  }

  // Mobile sidebar toggle (authenticated shell)
  const sidebarToggle = document.getElementById("sidebarToggle");
  const sidebar = document.getElementById("appSidebar");
  const backdrop = document.getElementById("sidebarBackdrop");
  const closeSidebar = () => {
    sidebar?.classList.remove("open");
    backdrop?.classList.remove("open");
  };
  sidebarToggle?.addEventListener("click", () => {
    sidebar?.classList.toggle("open");
    backdrop?.classList.toggle("open");
  });
  backdrop?.addEventListener("click", closeSidebar);

  // Notifications dropdown
  const notifBtn = document.getElementById("notifToggleBtn");
  const notifPanel = document.getElementById("notifPanel");
  if (notifBtn && notifPanel) {
    notifBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      notifPanel.classList.toggle("open");
    });
    document.addEventListener("click", (e) => {
      if (!notifPanel.contains(e.target) && !notifBtn.contains(e.target)) {
        notifPanel.classList.remove("open");
      }
    });
  }

  // Auto-dismiss toasts
  document.querySelectorAll(".toast").forEach((toast) => {
    const closeBtn = toast.querySelector(".toast-close");
    const dismiss = () => {
      toast.style.opacity = "0";
      toast.style.transform = "translateX(20px)";
      setTimeout(() => toast.remove(), 220);
    };
    closeBtn?.addEventListener("click", dismiss);
    setTimeout(dismiss, 6500);
  });

  // Live image upload preview
  const imageInput = document.getElementById("imageInput");
  const imagePreview = document.getElementById("imagePreview");
  if (imageInput && imagePreview) {
    imageInput.addEventListener("change", () => {
      const file = imageInput.files?.[0];
      if (!file) {
        imagePreview.style.display = "none";
        return;
      }
      const reader = new FileReader();
      reader.onload = (ev) => {
        imagePreview.src = ev.target.result;
        imagePreview.style.display = "block";
      };
      reader.readAsDataURL(file);
    });
  }

  // Admin / generic tabs with hash persistence
  const tabButtons = document.querySelectorAll("[data-tab-target]");
  if (tabButtons.length > 0) {
    const activateTab = (targetId) => {
      const cleanId = targetId.replace(/^#/, "");
      const panel = document.getElementById(cleanId);
      if (!panel) return;
      tabButtons.forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.tabTarget === cleanId);
      });
      document.querySelectorAll(".tab-panel").forEach((p) => {
        p.classList.toggle("active", p.id === cleanId);
      });
    };

    tabButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.tabTarget;
        activateTab(target);
        history.replaceState(null, "", `#${target}`);
      });
    });

    if (window.location.hash) {
      activateTab(window.location.hash);
    }
  }

  // Reusable confirmation modal for destructive forms
  const modal = document.getElementById("confirmModal");
  const modalTitle = document.getElementById("confirmModalTitle");
  const modalMessage = document.getElementById("confirmModalMessage");
  const modalConfirmBtn = document.getElementById("confirmModalAction");
  const modalCancelBtn = document.getElementById("confirmModalCancel");
  let pendingForm = null;

  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (form.dataset.confirmed === "true") return;
      e.preventDefault();
      pendingForm = form;
      if (modal && modalTitle && modalMessage) {
        modalTitle.textContent = form.dataset.confirmTitle || "Confirm Action";
        modalMessage.textContent = form.dataset.confirm;
        modal.classList.add("open");
      } else if (window.confirm(form.dataset.confirm)) {
        form.dataset.confirmed = "true";
        form.submit();
      }
    });
  });

  const closeModal = () => {
    modal?.classList.remove("open");
    pendingForm = null;
  };
  modalCancelBtn?.addEventListener("click", closeModal);
  modal?.addEventListener("click", (e) => {
    if (e.target === modal) closeModal();
  });
  modalConfirmBtn?.addEventListener("click", () => {
    if (pendingForm) {
      pendingForm.dataset.confirmed = "true";
      pendingForm.submit();
    }
    closeModal();
  });

  // Button loading indicator on standard form submits
  document.querySelectorAll("form[data-loading]").forEach((form) => {
    form.addEventListener("submit", () => {
      const btn = form.querySelector("button[type='submit']");
      if (btn && !btn.disabled) {
        btn.disabled = true;
        btn.dataset.origText = btn.textContent;
        btn.textContent = form.dataset.loading || "Processing...";
      }
    });
  });
});
