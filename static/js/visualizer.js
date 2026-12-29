/* FindIt – Interactive Algorithm Visualizer
   Communicates directly with the real Python HashTable & SinglyLinkedList classes. */

document.addEventListener("DOMContentLoaded", () => {
  const root = document.getElementById("visualizerRoot");
  if (!root) return;

  const csrfToken = root.dataset.csrf;
  let currentMode = "demo"; // 'demo' or 'live'
  let animating = false;

  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

  async function apiRequest(url, options = {}) {
    const config = {
      method: options.method || "GET",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": csrfToken,
      },
    };
    if (options.body !== undefined) {
      config.body = JSON.stringify(options.body);
    }
    const res = await fetch(url, config);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.error || data.message || `Request failed (${res.status})`);
    }
    return data;
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  // ---- Hash Table Rendering ----
  function renderHashTable(snapshot) {
    const grid = document.getElementById("hashSlotsGrid");
    const m = snapshot.metrics;
    document.getElementById("htCapacity").textContent = m.capacity;
    document.getElementById("htOccupied").textContent = m.occupied;
    document.getElementById("htTombstones").textContent = m.deleted_tombstones;
    document.getElementById("htLoadFactor").textContent = m.load_factor.toFixed(2);
    document.getElementById("htCollisions").textContent = m.collisions;
    document.getElementById("htAvgProbes").textContent = m.average_probes.toFixed(2);

    grid.innerHTML = snapshot.slots
      .map((slot) => {
        if (slot.state === "EMPTY") {
          return `
            <div class="hash-slot empty" data-slot-index="${slot.index}">
              <div class="hash-slot-idx"><span>Index ${slot.index}</span><span>EMPTY</span></div>
              <div class="hash-slot-key">—</div>
              <div class="hash-slot-name">Available slot</div>
            </div>`;
        }
        if (slot.state === "DELETED") {
          return `
            <div class="hash-slot deleted" data-slot-index="${slot.index}">
              <div class="hash-slot-idx"><span>Index ${slot.index}</span><span>TOMBSTONE</span></div>
              <div class="hash-slot-key">DELETED</div>
              <div class="hash-slot-name">Probe chain preserved</div>
            </div>`;
        }
        const displacedClass = slot.displacement > 0 ? "displaced" : "";
        const subText =
          slot.displacement > 0
            ? `h(${slot.key})=${slot.home_index} · +${slot.displacement} probe`
            : `h(${slot.key})=${slot.home_index} · home slot`;
        return `
          <div class="hash-slot occupied ${displacedClass}" data-slot-index="${slot.index}">
            <div class="hash-slot-idx"><span>Index ${slot.index}</span><span>${escapeHtml(slot.report_id)}</span></div>
            <div class="hash-slot-key">${escapeHtml(slot.key)}</div>
            <div class="hash-slot-name" title="${escapeHtml(slot.item_name)}">${escapeHtml(slot.item_name)}</div>
            <div class="hash-slot-sub">${subText}</div>
          </div>`;
      })
      .join("");
  }

  function renderHashTrace(result, isError = false) {
    const msgEl = document.getElementById("htMessage");
    const stepsEl = document.getElementById("htSteps");
    msgEl.style.color = isError ? "#fca5a5" : "#e2e8f0";
    msgEl.textContent = result?.message || "Ready for operation.";

    const steps = result?.steps || [];
    if (steps.length === 0) {
      stepsEl.innerHTML = `<div class="trace-step">Enter a numeric key (e.g., 1234 or FI1234) and run Insert, Search, or Delete.</div>`;
      return;
    }
    stepsEl.innerHTML = steps
      .map(
        (step) => `
        <div class="trace-step ${escapeHtml(step.status)}">
          <strong>i=${step.attempt}</strong> · ${escapeHtml(step.formula)} ·
          <span style="color:#93c5fd">${escapeHtml(step.status)}</span> — ${escapeHtml(step.action)}
        </div>`
      )
      .join("");
  }

  async function animateHashSteps(steps, finalIndex, resultType) {
    if (!steps || steps.length === 0 || animating) return;
    animating = true;
    try {
      for (let idx = 0; idx < steps.length; idx++) {
        const step = steps[idx];
        const card = document.querySelector(`[data-slot-index="${step.index}"]`);
        if (card) {
          card.classList.remove("probe-collision", "probe-active", "probe-found");
          if (step.status === "COLLISION" || step.status === "MISMATCH") {
            card.classList.add("probe-collision");
          } else if (step.status === "FOUND" || step.status === "EMPTY") {
            card.classList.add("probe-found");
          } else {
            card.classList.add("probe-active");
          }
          await sleep(420);
          card.classList.remove("probe-collision", "probe-active");
        }
      }
      if (finalIndex !== null && finalIndex !== undefined) {
        const finalCard = document.querySelector(`[data-slot-index="${finalIndex}"]`);
        if (finalCard) {
          finalCard.classList.add(resultType === "delete" ? "probe-collision" : "probe-found");
          setTimeout(() => finalCard.classList.remove("probe-found", "probe-collision"), 1800);
        }
      }
    } finally {
      animating = false;
    }
  }

  // ---- Linked List Rendering ----
  function renderLinkedList(snapshot) {
    const stage = document.getElementById("llStage");
    const m = snapshot.metrics;
    document.getElementById("llCount").textContent = m.count;
    document.getElementById("llHead").textContent = m.head || "NULL";
    document.getElementById("llOps").textContent = m.operations_performed;
    document.getElementById("llChainText").textContent = snapshot.formatted || "NULL";

    if (!snapshot.nodes || snapshot.nodes.length === 0) {
      stage.innerHTML = `
        <span class="ll-head-badge">HEAD</span>
        <span class="ll-arrow">→</span>
        <span class="ll-null">NULL</span>`;
      return;
    }

    const parts = [`<span class="ll-head-badge">HEAD</span><span class="ll-arrow">→</span>`];
    snapshot.nodes.forEach((node) => {
      const nextLabel = node.has_next ? "next" : "NULL";
      parts.push(`
        <div class="ll-node" data-ll-pos="${node.position}">
          <div class="ll-node-data">
            <div class="ll-node-pos">pos ${node.position} · ${escapeHtml(node.report_type || "ITEM")}</div>
            <div class="ll-node-id">${escapeHtml(node.report_id)}</div>
            <div class="ll-node-name" title="${escapeHtml(node.item_name)}">${escapeHtml(node.item_name)}</div>
          </div>
          <div class="ll-node-ptr">
            <span>●</span>
            <span>${nextLabel}</span>
          </div>
        </div>
        <span class="ll-arrow">→</span>
      `);
    });
    parts.push(`<span class="ll-null">NULL</span>`);
    stage.innerHTML = parts.join("");
  }

  function renderListTrace(result, isError = false) {
    const msgEl = document.getElementById("llMessage");
    const detailEl = document.getElementById("llDetail");
    msgEl.style.color = isError ? "#fca5a5" : "#e2e8f0";
    msgEl.textContent = result?.message || "Ready for operation.";
    if (result?.formatted) {
      detailEl.textContent = `Current chain: ${result.formatted}`;
    } else if (result?.steps !== undefined) {
      detailEl.textContent = `Traversal steps executed: ${result.steps}`;
    } else {
      detailEl.textContent = "";
    }
  }

  async function animateListVisited(visited, foundPos) {
    if (!visited || visited.length === 0) return;
    for (const v of visited) {
      const el = document.querySelector(`[data-ll-pos="${v.position}"]`);
      if (!el) continue;
      el.classList.add(v.position === foundPos ? "highlight-found" : "highlight-active");
      await sleep(360);
      if (v.position !== foundPos) {
        el.classList.remove("highlight-active");
      }
    }
    if (foundPos !== null && foundPos !== undefined) {
      setTimeout(() => {
        document.querySelector(`[data-ll-pos="${foundPos}"]`)?.classList.remove("highlight-found");
      }, 1800);
    }
  }

  // ---- Load State ----
  async function loadState(mode) {
    currentMode = mode;
    document.querySelectorAll(".mode-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.mode === mode);
    });
    const isLive = mode === "live";
    document.querySelectorAll(".demo-only-control").forEach((el) => {
      el.style.opacity = isLive ? "0.55" : "1";
      el.querySelectorAll("input, select, button").forEach((ctrl) => {
        ctrl.disabled = isLive;
      });
    });
    const modeBanner = document.getElementById("vizModeBanner");
    if (modeBanner) {
      modeBanner.textContent = isLive
        ? "Viewing LIVE production Hash Table & Singly Linked List synchronized with SQLite (read-only)."
        : "Interactive Sandbox Mode: uses the exact same Python HashTable and SinglyLinkedList classes without altering campus data.";
    }
    try {
      const data = await apiRequest(`/api/visualizer/state?mode=${encodeURIComponent(mode)}`);
      renderHashTable(data.hash_table);
      renderLinkedList(data.linked_list);
      document.getElementById("htSizeInput").value = data.hash_table.metrics.capacity;
    } catch (err) {
      renderHashTrace({ message: err.message }, true);
    }
  }

  document.querySelectorAll(".mode-btn").forEach((btn) => {
    btn.addEventListener("click", () => loadState(btn.dataset.mode));
  });

  // ---- Hash Table Button Handlers ----
  document.getElementById("htInsertBtn")?.addEventListener("click", async () => {
    const key = document.getElementById("htKeyInput").value.trim();
    const label = document.getElementById("htLabelInput").value.trim();
    if (!key) return renderHashTrace({ message: "Please enter a numeric key or Report ID." }, true);
    try {
      const data = await apiRequest("/api/visualizer/hash/insert", {
        method: "POST",
        body: { key, label },
      });
      renderHashTable(data.snapshot);
      renderHashTrace(data.result, !data.result.success);
      await animateHashSteps(data.result.steps, data.result.final_index, "insert");
    } catch (err) {
      renderHashTrace({ message: err.message }, true);
    }
  });

  document.getElementById("htSearchBtn")?.addEventListener("click", async () => {
    const key = document.getElementById("htKeyInput").value.trim();
    if (!key) return renderHashTrace({ message: "Please enter a key to search." }, true);
    try {
      const data = await apiRequest("/api/visualizer/hash/search", {
        method: "POST",
        body: { key },
      });
      renderHashTable(data.snapshot);
      renderHashTrace(data.result, !data.result.found);
      await animateHashSteps(data.result.steps, data.result.final_index, "search");
    } catch (err) {
      renderHashTrace({ message: err.message }, true);
    }
  });

  document.getElementById("htDeleteBtn")?.addEventListener("click", async () => {
    const key = document.getElementById("htKeyInput").value.trim();
    if (!key) return renderHashTrace({ message: "Please enter a key to delete." }, true);
    try {
      const data = await apiRequest("/api/visualizer/hash/delete", {
        method: "POST",
        body: { key },
      });
      renderHashTrace(data.result, !data.result.success);
      await animateHashSteps(data.result.steps, data.result.final_index, "delete");
      renderHashTable(data.snapshot);
    } catch (err) {
      renderHashTrace({ message: err.message }, true);
    }
  });

  document.getElementById("htResizeBtn")?.addEventListener("click", async () => {
    const size = parseInt(document.getElementById("htSizeInput").value, 10) || 10;
    try {
      const data = await apiRequest("/api/visualizer/hash/reset", {
        method: "POST",
        body: { size, auto_resize: false, seed: false },
      });
      renderHashTable(data.snapshot);
      renderHashTrace(data.result);
    } catch (err) {
      renderHashTrace({ message: err.message }, true);
    }
  });

  document.getElementById("htSeedBtn")?.addEventListener("click", async () => {
    const size = parseInt(document.getElementById("htSizeInput").value, 10) || 10;
    try {
      const data = await apiRequest("/api/visualizer/hash/reset", {
        method: "POST",
        body: { size, auto_resize: false, seed: true },
      });
      renderHashTable(data.snapshot);
      renderHashTrace(data.result);
    } catch (err) {
      renderHashTrace({ message: err.message }, true);
    }
  });

  // ---- Linked List Button Handlers ----
  async function llInsert(mode) {
    const report_id = document.getElementById("llIdInput").value.trim();
    const item_name = document.getElementById("llNameInput").value.trim();
    const report_type = document.getElementById("llTypeInput").value;
    const position = document.getElementById("llPosInput").value;
    if (!report_id) return renderListTrace({ message: "Please enter a Report ID (e.g., FI1004)." }, true);
    try {
      const data = await apiRequest("/api/visualizer/list/insert", {
        method: "POST",
        body: { mode, report_id, item_name, report_type, position },
      });
      renderLinkedList(data.snapshot);
      renderListTrace(data.result, !data.result.success);
      if (data.result.success && data.result.position !== undefined) {
        const el = document.querySelector(`[data-ll-pos="${data.result.position}"]`);
        el?.classList.add("highlight-found");
        setTimeout(() => el?.classList.remove("highlight-found"), 1500);
      }
    } catch (err) {
      renderListTrace({ message: err.message }, true);
    }
  }

  async function llDelete(mode) {
    const position = document.getElementById("llPosInput").value;
    const report_id = document.getElementById("llIdInput").value.trim();
    try {
      const data = await apiRequest("/api/visualizer/list/delete", {
        method: "POST",
        body: { mode, position, report_id },
      });
      renderLinkedList(data.snapshot);
      renderListTrace(data.result, !data.result.success);
    } catch (err) {
      renderListTrace({ message: err.message }, true);
    }
  }

  document.getElementById("llCreateEmptyBtn")?.addEventListener("click", async () => {
    const data = await apiRequest("/api/visualizer/list/create", { method: "POST", body: { seed: false } });
    renderLinkedList(data.snapshot);
    renderListTrace(data.result);
  });
  document.getElementById("llCreateSeedBtn")?.addEventListener("click", async () => {
    const data = await apiRequest("/api/visualizer/list/create", { method: "POST", body: { seed: true } });
    renderLinkedList(data.snapshot);
    renderListTrace(data.result);
  });
  document.getElementById("llInsertBegBtn")?.addEventListener("click", () => llInsert("beginning"));
  document.getElementById("llInsertEndBtn")?.addEventListener("click", () => llInsert("end"));
  document.getElementById("llInsertPosBtn")?.addEventListener("click", () => llInsert("position"));
  document.getElementById("llDelFirstBtn")?.addEventListener("click", () => llDelete("first"));
  document.getElementById("llDelLastBtn")?.addEventListener("click", () => llDelete("last"));
  document.getElementById("llDelPosBtn")?.addEventListener("click", () => llDelete("position"));
  document.getElementById("llDelIdBtn")?.addEventListener("click", () => llDelete("by_id"));

  document.getElementById("llSearchBtn")?.addEventListener("click", async () => {
    const query = document.getElementById("llSearchInput").value.trim();
    if (!query) return renderListTrace({ message: "Enter a Report ID or name to search." }, true);
    try {
      const data = await apiRequest("/api/visualizer/list/search", { method: "POST", body: { query } });
      renderLinkedList(data.snapshot);
      renderListTrace(data.result, !data.result.found);
      await animateListVisited(data.result.visited, data.result.position);
    } catch (err) {
      renderListTrace({ message: err.message }, true);
    }
  });

  document.getElementById("llCountBtn")?.addEventListener("click", async () => {
    const data = await apiRequest("/api/visualizer/list/count", { method: "POST" });
    renderLinkedList(data.snapshot);
    renderListTrace(data.result);
  });

  document.getElementById("llDisplayBtn")?.addEventListener("click", async () => {
    const data = await apiRequest("/api/visualizer/list/display", { method: "POST" });
    renderLinkedList(data.snapshot);
    renderListTrace(data.result);
  });

  // Initial load
  loadState("demo");
});
