document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".flash").forEach((element) => {
    window.setTimeout(() => {
      element.style.transition = "opacity 0.4s ease, transform 0.4s ease";
      element.style.opacity = "0";
      element.style.transform = "translateY(-4px)";
      window.setTimeout(() => element.remove(), 420);
    }, 6000);
  });

  const dropdown = document.querySelector(".nav-dropdown");
  if (dropdown) {
    const button = dropdown.querySelector(".nav-dropbtn");
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      dropdown.classList.toggle("open");
    });
    document.addEventListener("click", () => dropdown.classList.remove("open"));
  }

  const mascot = document.getElementById("mascotWidget");
  if (mascot) {
    const toggle = mascot.querySelector(".mascot-toggle");
    toggle.addEventListener("click", (event) => {
      event.stopPropagation();
      mascot.classList.toggle("open");
    });
    document.addEventListener("click", () => mascot.classList.remove("open"));
  }
});
