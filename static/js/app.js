document.addEventListener("DOMContentLoaded", function () {
  const heroCards = document.querySelectorAll(".listing-card");
  heroCards.forEach((card) => {
    card.addEventListener("mouseenter", () => {
      card.classList.add("is-hovered");
    });
    card.addEventListener("mouseleave", () => {
      card.classList.remove("is-hovered");
    });
  });
});
