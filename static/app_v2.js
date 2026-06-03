document.addEventListener("DOMContentLoaded", () => {
  // Show message
  function showMessage(text, type = "info") {
    const msg = document.getElementById("message");
    msg.className =
      type === "error" ? "error" : type === "success" ? "success" : "muted";
    msg.textContent = text;
    if (type !== "error") setTimeout(() => (msg.textContent = ""), 4000);
  }

  // Upload handler
  const uploadForm = document.getElementById("upload-form");
  if (uploadForm) {
    uploadForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(uploadForm);
      const btn = uploadForm.querySelector("button");
      const status = document.getElementById("upload-status");
      btn.disabled = true;
      btn.textContent = "⟳ Uploading...";
      status.textContent = "Processing...";
      try {
        const res = await fetch("/upload", { method: "POST", body: fd });
        const j = await res.json();
        if (j.success) {
          showMessage("✓ PDF uploaded successfully!", "success");
          uploadForm.reset();
          status.textContent = "";
          setTimeout(() => location.reload(), 1000);
        } else {
          showMessage(
            "✗ Upload failed: " + (j.error || "Unknown error"),
            "error",
          );
          status.textContent = j.error;
        }
      } catch (e) {
        showMessage("✗ Error: " + e.message, "error");
      } finally {
        btn.disabled = false;
        btn.textContent = "Upload PDF";
      }
    });
  }

  // Search handler
  const searchInput = document.getElementById("search-input");
  if (searchInput) {
    searchInput.addEventListener("keyup", async (e) => {
      const q = e.target.value.trim();
      const list = document.getElementById("papers-list");
      if (!q) {
        location.reload();
        return;
      }
      try {
        const res = await fetch(`/search?q=${encodeURIComponent(q)}`);
        const papers = await res.json();
        list.innerHTML =
          papers
            .map(
              (p) => `
          <li data-id="${p.id}">
            <div class="paper-name">${p.filename}</div>
            <div class="meta">📅 ${p.created_at?.substring(0, 10) || "N/A"}</div>
            <div class="actions">
              <button class="btn small summarize">📝 Summarize</button>
              <button class="btn small chat">💬 Chat</button>
              <button class="btn small danger delete">🗑️ Delete</button>
            </div>
          </li>
        `,
            )
            .join("") ||
          '<li style="padding:20px;text-align:center;color:#9aa3b2;">No results</li>';
        attachPaperHandlers();
      } catch (e) {
        showMessage("Search error", "error");
      }
    });
  }

  // Paper action handlers
  function attachPaperHandlers() {
    document.querySelectorAll("#papers-list li").forEach((li) => {
      const id = li.dataset.id;

      li.querySelector(".summarize")?.addEventListener("click", async (e) => {
        e.stopPropagation();
        const btn = e.target;
        btn.disabled = true;
        btn.textContent = "⟳ Loading...";
        document.getElementById("summary-panel").classList.remove("hidden");
        document.getElementById("summary-content").innerHTML =
          '<div style="text-align:center;color:#9aa3b2;">⟳ Generating summary...</div>';
        try {
          const res = await fetch(`/summarize/${id}`, { method: "POST" });
          const j = await res.json();
          const kp = j.key_points || [];
          document.getElementById("summary-content").innerHTML = `
            <strong>Summary:</strong>
            <p>${j.summary || "N/A"}</p>
            <strong>Key Points:</strong>
            <ul style="margin:8px 0;padding-left:20px;">
              ${kp.map((p) => `<li>${p}</li>`).join("")}
            </ul>
          `;
        } catch (e) {
          document.getElementById("summary-content").innerHTML =
            '<div class="error">Error: ' + e.message + "</div>";
        } finally {
          btn.disabled = false;
          btn.textContent = "📝 Summarize";
        }
      });

      li.querySelector(".chat")?.addEventListener("click", (e) => {
        e.stopPropagation();
        document.getElementById("chat-panel").classList.remove("hidden");
        document.getElementById("chat-title").textContent =
          "💬 " + li.querySelector(".paper-name").textContent;
        document.getElementById("chat-panel").dataset.paperId = id;
        loadChats(id);
      });

      li.querySelector(".delete")?.addEventListener("click", async (e) => {
        e.stopPropagation();
        if (!confirm("Delete this paper? All chat history will be lost."))
          return;
        const btn = e.target;
        btn.disabled = true;
        btn.textContent = "⟳ Deleting...";
        try {
          const res = await fetch(`/delete/${id}`, { method: "DELETE" });
          const j = await res.json();
          if (j.success) {
            showMessage("✓ Paper deleted", "success");
            setTimeout(() => location.reload(), 500);
          } else {
            showMessage("✗ Delete failed", "error");
          }
        } catch (e) {
          showMessage("✗ Error: " + e.message, "error");
        } finally {
          btn.disabled = false;
          btn.textContent = "🗑️ Delete";
        }
      });
    });
  }

  attachPaperHandlers();

  // Close panels
  document.getElementById("close-chat")?.addEventListener("click", () => {
    document.getElementById("chat-panel").classList.add("hidden");
  });
  document.getElementById("close-summary")?.addEventListener("click", () => {
    document.getElementById("summary-panel").classList.add("hidden");
  });

  // Chat form
  document
    .getElementById("chat-form")
    ?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const input = document.getElementById("chat-input");
      const q = input.value.trim();
      if (!q) return;
      const panel = document.getElementById("chat-panel");
      const pid = panel.dataset.paperId;
      appendMessage("q", q);
      input.value = "";
      input.placeholder = "⟳ Waiting for response...";
      try {
        const res = await fetch(`/ask/${pid}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question: q }),
        });
        const j = await res.json();
        appendMessage("a", j.answer || "(no answer)");
        loadChats(pid);
      } catch (e) {
        appendMessage("a", "✗ Error: " + e.message);
      } finally {
        input.placeholder = "Ask a question...";
      }
    });

  async function loadChats(paperId) {
    try {
      const res = await fetch(`/chats/${paperId}`);
      const j = await res.json();
      const hist = document.getElementById("chat-history");
      hist.innerHTML = "";
      if (j.length === 0) {
        hist.innerHTML =
          '<div style="text-align:center;color:#9aa3b2;padding:20px;">No messages yet. Ask your first question!</div>';
        return;
      }
      j.reverse().forEach((c) => {
        const date = new Date(c.ts);
        const timeStr = date.toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        });
        const q = document.createElement("div");
        q.className = "chat-msg q";
        q.innerHTML = `<strong>You:</strong> ${c.question}`;
        const ts1 = document.createElement("div");
        ts1.className = "chat-msg ts";
        ts1.textContent = timeStr;
        const a = document.createElement("div");
        a.className = "chat-msg a";
        a.innerHTML = `<strong>Assistant:</strong> ${c.answer}`;
        const ts2 = document.createElement("div");
        ts2.className = "chat-msg ts";
        ts2.textContent = timeStr;
        hist.appendChild(q);
        hist.appendChild(ts1);
        hist.appendChild(a);
        hist.appendChild(ts2);
      });
      hist.scrollTop = hist.scrollHeight;
    } catch (e) {
      console.error("Load chats error:", e);
    }
  }

  function appendMessage(kind, text) {
    const hist = document.getElementById("chat-history");
    const date = new Date().toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });
    const el = document.createElement("div");
    el.className = "chat-msg " + (kind === "q" ? "q" : "a");
    el.innerHTML =
      (kind === "q"
        ? "<strong>You:</strong> "
        : "<strong>Assistant:</strong> ") + text;
    const ts = document.createElement("div");
    ts.className = "chat-msg ts";
    ts.textContent = date;
    hist.appendChild(el);
    hist.appendChild(ts);
    hist.scrollTop = hist.scrollHeight;
  }
});
