// Эффекты интерфейса: 3D-наклон карточек книг за курсором + «блик».
(() => {
  document.addEventListener("pointermove", (e) => {
    const card = e.target.closest && e.target.closest(".book");
    if (!card) return;
    const r = card.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
    card.style.setProperty("--ry", ((x - 0.5) * 22).toFixed(1) + "deg");
    card.style.setProperty("--rx", ((0.5 - y) * 22).toFixed(1) + "deg");
    card.style.setProperty("--gx", (x * 100).toFixed(0) + "%");
    card.style.setProperty("--gy", (y * 100).toFixed(0) + "%");
  });
  document.addEventListener("pointerout", (e) => {
    const card = e.target.closest && e.target.closest(".book");
    if (card && !card.contains(e.relatedTarget)) { card.style.setProperty("--rx", "0deg"); card.style.setProperty("--ry", "0deg"); }
  });
})();
