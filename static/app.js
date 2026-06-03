document.addEventListener("DOMContentLoaded", () => {
  // Show message
  function showMessage(text, type = "info") {
    const msg = document.getElementById("message");
    if (!msg) return;
    
    msg.className =
      type === "error" ? "error" : type === "success" ? "success" : "muted-status";
    
    const icon = type === "error" ? "⚠️" : type === "success" ? "✓" : "ℹ️";
    msg.innerHTML = `<span style="margin-right: 8px;">${icon}</span> <span>${text}</span>`;
    msg.style.display = "flex";
    
    if (type !== "error") {
      setTimeout(() => {
        msg.style.display = "none";
      }, 4000);
    }
  }

  // Upload handler & drag-drop styling
  const uploadForm = document.getElementById("upload-form");
  const fileInput = uploadForm ? uploadForm.querySelector('input[type="file"]') : null;
  const uploadWrapper = uploadForm ? uploadForm.querySelector('.file-upload-wrapper') : null;
  const uploadText = uploadForm ? uploadForm.querySelector('.file-upload-text') : null;

  if (fileInput && uploadWrapper) {
    fileInput.addEventListener("change", () => {
      if (fileInput.files.length > 0) {
        uploadText.textContent = `Selected: ${fileInput.files[0].name}`;
        uploadText.style.color = "var(--secondary)";
      } else {
        uploadText.textContent = "Drag & drop or click to choose file";
        uploadText.style.color = "var(--text-muted)";
      }
    });

    ["dragenter", "dragover"].forEach(eventName => {
      uploadWrapper.addEventListener(eventName, (e) => {
        e.preventDefault();
        uploadWrapper.style.borderColor = "var(--secondary)";
        uploadWrapper.style.background = "rgba(0, 113, 227, 0.08)";
      }, false);
    });

    ["dragleave", "drop"].forEach(eventName => {
      uploadWrapper.addEventListener(eventName, (e) => {
        e.preventDefault();
        uploadWrapper.style.borderColor = "rgba(0, 0, 0, 0.15)";
        uploadWrapper.style.background = "rgba(255, 255, 255, 0.4)";
      }, false);
    });
  }

  if (uploadForm) {
    uploadForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(uploadForm);
      const btn = uploadForm.querySelector("button");
      const status = document.getElementById("upload-status");
      btn.disabled = true;
      btn.textContent = "⟳ Processing...";
      status.style.display = "block";
      status.textContent = "Uploading & extracting features...";
      
      try {
        const res = await fetch("/upload", { method: "POST", body: fd });
        const j = await res.json();
        if (j.success) {
          showMessage("✓ Document uploaded successfully!", "success");
          uploadForm.reset();
          if (uploadText) {
            uploadText.textContent = "Drag & drop or click to choose file";
            uploadText.style.color = "var(--text-muted)";
          }
          status.style.display = "none";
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
        btn.textContent = "Process Document";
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
            <div class="paper-info-block">
              ${p.is_image ? '<div class="paper-badge image">🖼️</div>' : '<div class="paper-badge pdf">📄</div>'}
              <div class="paper-details">
                <div class="paper-name" title="${p.filename}">${p.filename}</div>
                <div class="meta">
                  <span>📅 ${p.created_at?.substring(0, 10) || "N/A"}</span>
                  <span>👤 ${p.uploaded_by || "admin"}</span>
                </div>
              </div>
            </div>
            <div class="actions">
              <button class="btn small summarize">📝 Summarize</button>
              <button class="btn small chat">💬 Chat</button>
              <button class="btn small export">📄 Export Brief</button>
              <button class="btn small danger delete">🗑️ Delete</button>
            </div>
          </li>
        `,
            )
            .join("") ||
          '<li style="padding:20px;text-align:center;color:var(--text-muted);">No results found</li>';
        attachPaperHandlers();
      } catch (e) {
        showMessage("Search error", "error");
      }
    });
  }

  // Switching tab contents helper
  function switchTab(tabName) {
    document.querySelectorAll(".drawer-tab").forEach(t => t.classList.remove("active"));
    const activeTabBtn = document.querySelector(`.drawer-tab[data-tab="${tabName}"]`);
    if (activeTabBtn) activeTabBtn.classList.add("active");

    document.querySelectorAll(".tab-content").forEach(c => c.classList.add("hidden"));
    const activeTabContent = document.getElementById(`tab-${tabName}`);
    if (activeTabContent) activeTabContent.classList.remove("hidden");
  }

  // Binding tab buttons click
  document.querySelectorAll(".drawer-tab").forEach(tab => {
    tab.addEventListener("click", () => {
      const tabName = tab.dataset.tab;
      switchTab(tabName);
      
      const drawer = document.getElementById("detail-drawer");
      const id = drawer.dataset.paperId;
      if (tabName === "chat" && id) {
        loadChats(id);
      }
    });
  });

  // Paper action handlers
  function attachPaperHandlers() {
    document.querySelectorAll("#papers-list li").forEach((li) => {
      const id = li.dataset.id;

      li.querySelector(".summarize")?.addEventListener("click", async (e) => {
        e.stopPropagation();
        const btn = e.target;
        btn.disabled = true;
        btn.textContent = "⟳ Loading...";
        
        // Open drawer & set parameters
        const drawer = document.getElementById("detail-drawer");
        drawer.classList.remove("closed");
        drawer.dataset.paperId = id;
        
        // Set filename
        document.getElementById("drawer-filename").textContent = li.querySelector(".paper-name").textContent;
        switchTab("summary");

        const previewContainer = document.getElementById("drawer-preview");
        previewContainer.style.display = "none";
        previewContainer.innerHTML = "";
        
        const summaryContent = document.getElementById("summary-content");
        summaryContent.innerHTML = '<div style="text-align:center;color:var(--text-muted);padding:40px;">⟳ Generating executive summary and key points...</div>';
        
        try {
          // Fetch paper details to get the filepath/image status
          const paperRes = await fetch(`/paper/${id}`);
          const paperData = await paperRes.json();
          if (paperData.is_image) {
            previewContainer.innerHTML = `<img src="${paperData.filepath}" class="document-preview-image" alt="Uploaded Document"/>`;
            previewContainer.style.display = "flex";
          } else {
            previewContainer.innerHTML = `<div style="padding:15px;color:var(--on-surface-variant);display:flex;align-items:center;gap:10px;font-size:13px;background:rgba(0,0,0,0.04);border:1px solid rgba(0,0,0,0.06);border-radius:10px;">📄 <span>PDF Document: ${paperData.filename}</span></div>`;
            previewContainer.style.display = "flex";
          }
          
          const res = await fetch(`/summarize/${id}`, { method: "POST" });
          const j = await res.json();
          const kp = j.key_points || [];
          
          const rawSummary = j.summary || "No summary available.";
          const rawKeyPoints = kp.map(p => `- ${p}`).join("\n");
          
          summaryContent.innerHTML = `
            <div>
              <strong style="color: var(--secondary); font-size: 15px; display: block; margin-bottom: 8px;">📊 Executive Summary:</strong>
              <div class="markdown-body">${marked.parse(rawSummary)}</div>
            </div>
            <div style="margin-top: 20px;">
              <strong style="color: var(--secondary); font-size: 15px; display: block; margin-bottom: 8px;">🔑 Key Takeaways:</strong>
              <div class="markdown-body">${marked.parse(rawKeyPoints)}</div>
            </div>
          `;
        } catch (err) {
          summaryContent.innerHTML = '<div class="error">⚠️ Error: ' + err.message + '</div>';
        } finally {
          btn.disabled = false;
          btn.textContent = "📝 Summarize";
        }
      });

      li.querySelector(".chat")?.addEventListener("click", async (e) => {
        e.stopPropagation();
        
        // Open drawer & set parameters
        const drawer = document.getElementById("detail-drawer");
        drawer.classList.remove("closed");
        drawer.dataset.paperId = id;
        
        // Set filename
        document.getElementById("drawer-filename").textContent = li.querySelector(".paper-name").textContent;
        switchTab("chat");
        
        const previewContainer = document.getElementById("drawer-preview");
        previewContainer.style.display = "none";
        previewContainer.innerHTML = "";
        
        try {
          const paperRes = await fetch(`/paper/${id}`);
          const paperData = await paperRes.json();
          if (paperData.is_image) {
            previewContainer.innerHTML = `<img src="${paperData.filepath}" class="document-preview-image" alt="Uploaded Document"/>`;
            previewContainer.style.display = "flex";
          } else {
            previewContainer.innerHTML = `<div style="padding:15px;color:var(--on-surface-variant);display:flex;align-items:center;gap:10px;font-size:13px;background:rgba(0,0,0,0.04);border:1px solid rgba(0,0,0,0.06);border-radius:10px;">📄 <span>PDF Document: ${paperData.filename}</span></div>`;
            previewContainer.style.display = "flex";
          }
        } catch(err) {
          console.error("Preview load error:", err);
        }
        
        loadChats(id);
      });

      li.querySelector(".export")?.addEventListener("click", async (e) => {
        e.stopPropagation();
        const btn = e.target;
        btn.disabled = true;
        btn.textContent = "⟳ Exporting...";
        try {
          const res = await fetch(`/export/${id}`);
          const j = await res.json();
          if (!res.ok || !j.content) {
            showMessage(
              "✗ Export failed: " + (j.error || "Unknown error"),
              "error",
            );
            return;
          }

          const blob = new Blob([j.content], {
            type: "text/markdown;charset=utf-8",
          });
          const url = URL.createObjectURL(blob);
          const a = document.createElement("a");
          a.href = url;
          a.download = j.filename || `research_brief_${id}.md`;
          document.body.appendChild(a);
          a.click();
          a.remove();
          URL.revokeObjectURL(url);
          showMessage("✓ Brief exported successfully!", "success");
        } catch (err) {
          showMessage("✗ Export error: " + err.message, "error");
        } finally {
          btn.disabled = false;
          btn.textContent = "📄 Export Brief";
        }
      });

      li.querySelector(".delete")?.addEventListener("click", async (e) => {
        e.stopPropagation();
        if (!confirm("Delete this document? All chat history and reports will be deleted."))
          return;
        const btn = e.target;
        btn.disabled = true;
        btn.textContent = "⟳ Deleting...";
        try {
          const res = await fetch(`/delete/${id}`, { method: "DELETE" });
          const j = await res.json();
          if (j.success) {
            showMessage("✓ Document deleted successfully", "success");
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

  // Close drawer trigger
  document.getElementById("close-drawer")?.addEventListener("click", () => {
    document.getElementById("detail-drawer").classList.add("closed");
  });

  // Chat form submission
  document
    .getElementById("chat-form")
    ?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const input = document.getElementById("chat-input");
      const q = input.value.trim();
      if (!q) return;
      
      const drawer = document.getElementById("detail-drawer");
      const pid = drawer.dataset.paperId;
      if (!pid) return;

      appendMessage("q", q);
      input.value = "";
      input.placeholder = "⟳ Processing response...";
      try {
        const res = await fetch(`/ask/${pid}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question: q }),
        });
        const j = await res.json();
        appendMessage("a", j.answer || "(no answer)");
      } catch (e) {
        appendMessage("a", "✗ Error: " + e.message);
      } finally {
        input.placeholder = "Ask a question about this document...";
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
          '<div style="text-align:center;color:var(--text-muted);padding:40px;font-size:13px;">💬 No messages yet. Ask your first question about this document!</div>';
        return;
      }
      
      // We list from oldest to newest in display
      j.reverse().forEach((c) => {
        const date = new Date(c.ts);
        const timeStr = date.toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        });
        
        // User message
        const qWrapper = document.createElement("div");
        qWrapper.className = "chat-msg-wrapper q";
        const qMsg = document.createElement("div");
        qMsg.className = "chat-msg q";
        qMsg.textContent = c.question;
        const qTs = document.createElement("div");
        qTs.className = "chat-msg ts";
        qTs.textContent = timeStr;
        qWrapper.appendChild(qMsg);
        qWrapper.appendChild(qTs);
        hist.appendChild(qWrapper);

        // Assistant message (parsed via marked.js)
        const aWrapper = document.createElement("div");
        aWrapper.className = "chat-msg-wrapper a";
        const aMsg = document.createElement("div");
        aMsg.className = "chat-msg a markdown-body";
        aMsg.innerHTML = marked.parse(c.answer || "");
        const aTs = document.createElement("div");
        aTs.className = "chat-msg ts";
        aTs.textContent = timeStr;
        aWrapper.appendChild(aMsg);
        aWrapper.appendChild(aTs);
        hist.appendChild(aWrapper);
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
    
    const wrapper = document.createElement("div");
    wrapper.className = "chat-msg-wrapper " + kind;
    
    const el = document.createElement("div");
    el.className = "chat-msg " + kind + (kind === "a" ? " markdown-body" : "");
    el.innerHTML = kind === "a" ? marked.parse(text) : text;
    
    const ts = document.createElement("div");
    ts.className = "chat-msg ts";
    ts.textContent = date;
    
    wrapper.appendChild(el);
    wrapper.appendChild(ts);
    hist.appendChild(wrapper);
    hist.scrollTop = hist.scrollHeight;
  }
});
