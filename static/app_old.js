document.addEventListener("DOMContentLoaded", () => {
  const uploadForm = document.getElementById("upload-form");
  if (uploadForm) {
    uploadForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(uploadForm);
      const res = await fetch("/upload", { method: "POST", body: fd });
      const j = await res.json();
      if (j.success) {
        location.reload();
      } else alert("Upload failed");
    });
  }

  // paper actions
  document.querySelectorAll("#papers-list li").forEach((li) => {
    const id = li.dataset.id;
    li.querySelector(".summarize")?.addEventListener("click", async () => {
      document.getElementById("summary-panel").classList.remove("hidden");
      document.getElementById("summary-content").innerText =
        "Generating summary...";
      const res = await fetch(`/summarize/${id}`, { method: "POST" });
      const j = await res.json();
      document.getElementById("summary-content").innerText =
        j.summary || "No summary";
    });
    li.querySelector(".chat")?.addEventListener("click", () => {
      document.getElementById("chat-panel").classList.remove("hidden");
      document.getElementById("chat-title").innerText =
        li.querySelector("strong").innerText;
      document.getElementById("chat-panel").dataset.paperId = id;
      loadChats(id);
    });
  });

  document.getElementById("close-chat")?.addEventListener("click", () => {
    document.getElementById("chat-panel").classList.add("hidden");
  });
  document.getElementById("close-summary")?.addEventListener("click", () => {
    document.getElementById("summary-panel").classList.add("hidden");
  });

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
      const res = await fetch(`/ask/${pid}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: q }),
      });
      const j = await res.json();
      appendMessage("a", j.answer || "(no answer)");
      loadChats(pid);
    });

  async function loadChats(paperId) {
    const res = await fetch(`/chats/${paperId}`);
    const j = await res.json();
    const hist = document.getElementById("chat-history");
    hist.innerHTML = "";
    j.forEach((c) => {
      const q = document.createElement("div");
      q.className = "q";
      q.innerText = c.username + ": " + c.question;
      const a = document.createElement("div");
      a.className = "a";
      a.innerText = "Assistant: " + c.answer;
      hist.appendChild(q);
      hist.appendChild(a);
    });
  }

  function appendMessage(kind, text) {
    const hist = document.getElementById("chat-history");
    const el = document.createElement("div");
    el.className = kind === "q" ? "q" : "a";
    el.innerText = (kind === "q" ? "You: " : "Assistant: ") + text;
    hist.appendChild(el);
    hist.scrollTop = hist.scrollHeight;
  }
});
