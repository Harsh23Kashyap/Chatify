"use strict";
window.downloadWorkspace = async function (button, note, id) {
  if (button.disabled) return;
  button.disabled = true;
  note.textContent = "Preparing a ZIP without keys or chat history…";
  try {
    const headers = { "Content-Type": "application/json" };
    const token = localStorage.getItem("cc_token");
    if (token) headers.Authorization = "Bearer " + token;
    const response = await fetch("/api/settings/build/take-home", {
      method: "POST", headers, body: JSON.stringify({ id })
    });
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw Error(data.error || "Could not download this workspace.");
    }
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await response.blob());
    a.download = "chatify-app.zip";
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
    note.textContent = "Unzip the download. With Chatify installed, run python -m chatify run app.yaml in that folder. Add your own keys in Configuration.";
  } catch (e) { note.textContent = e.message; }
  finally { button.disabled = false; }
};
