() => {
  if (window.clothesColorCopyBound) return;
  window.clothesColorCopyBound = true;
  document.addEventListener("click", async (event) => {
    const button = event.composedPath().find(node => node instanceof Element && node.matches("[data-copy-color]"));
    if (!button) return;
    const feedback = button.closest(".palette-section")?.querySelector(".copy-feedback");
    try {
      await navigator.clipboard.writeText(button.dataset.copyColor);
      if (feedback) feedback.textContent = `${button.dataset.copyColor} kopyalandı`;
    } catch (_) {
      if (feedback) feedback.textContent = "HEX kodunu seçip kopyalayabilirsiniz.";
    }
  });
}