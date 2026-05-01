(function () {
  'use strict';

  // ===== NAVBAR SCROLL EFFECT =====
  const navbar = document.querySelector("[data-navbar]");

  function updateNavbar() {
    if (!navbar) return;
    navbar.classList.toggle("is-scrolled", window.scrollY > 8);
  }

  updateNavbar();
  window.addEventListener("scroll", updateNavbar, { passive: true });

  // ===== FORM INTERACTIONS =====
  document.querySelectorAll(".form-control, .form-select").forEach((field) => {
    field.addEventListener("focus", () => {
      field.classList.add("is-active");
    });
    field.addEventListener("blur", () => {
      field.classList.remove("is-active");
    });
  });

  // ===== SEARCH VALIDATION =====
  document.querySelectorAll("[data-validate-search]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const checkIn = form.querySelector("[name='check_in'], [name='check_in_date']");
      const checkOut = form.querySelector("[name='check_out'], [name='check_out_date']");
      const guests = form.querySelector("[name='guests']");
      let valid = true;

      form.querySelectorAll(".is-invalid").forEach((field) => field.classList.remove("is-invalid"));

      if (guests && Number(guests.value || 0) < 1) {
        guests.classList.add("is-invalid");
        valid = false;
      }

      if (checkIn && checkOut && checkIn.value && checkOut.value && checkOut.value <= checkIn.value) {
        checkIn.classList.add("is-invalid");
        checkOut.classList.add("is-invalid");
        valid = false;
      }

      if (!valid) {
        event.preventDefault();
        showToast("Please check your dates and guest count.", "danger");
      }
    });
  });

  // ===== LOADING BUTTON STATE =====
  document.querySelectorAll("[data-loading-button]").forEach((button) => {
    button.addEventListener("click", function() {
      const form = this.closest("form");
      if (form && !form.checkValidity()) return;

      this.dataset.originalText = this.innerHTML;
      this.classList.add("is-loading");
      this.innerHTML = '<span class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>Loading';
    });
  });

  // ===== AUTO-DISMISS ALERTS =====
  document.querySelectorAll("[data-auto-dismiss]").forEach((alertEl) => {
    window.setTimeout(() => {
      const alert = bootstrap.Alert.getOrCreateInstance(alertEl);
      alert.close();
    }, 5200);
  });

  // ===== SCROLL ANIMATIONS WITH INTERSECTION OBSERVER =====
  function initScrollAnimations() {
    const animateElements = document.querySelectorAll(".animate-on-scroll");
    
    if ("IntersectionObserver" in window) {
      const observer = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              entry.target.style.animation = 'none';
              setTimeout(() => {
                entry.target.style.animation = '';
                entry.target.classList.add("animate-visible");
              }, 10);
              observer.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.1, rootMargin: "0px 0px -50px 0px" }
      );
      
      animateElements.forEach((element) => {
        observer.observe(element);
      });
    } else {
      animateElements.forEach((element) => {
        element.classList.add("animate-visible");
      });
    }
  }

  initScrollAnimations();

  // ===== IMAGE GALLERY MODAL =====
  function initImageGallery() {
    const galleryItems = document.querySelectorAll(".gallery-item[data-image]");
    
    galleryItems.forEach((item, index) => {
      item.addEventListener("click", function() {
        const imageSrc = this.dataset.image;
        const imageAlt = this.dataset.alt || "Gallery Image";
        
        showImageModal(imageSrc, imageAlt, galleryItems, index);
      });
    });
  }

  function showImageModal(imageSrc, imageAlt, galleryItems, currentIndex) {
    const modal = document.createElement("div");
    modal.className = "modal fade";
    modal.id = "imageModal";
    modal.tabIndex = -1;
    modal.setAttribute("aria-labelledby", "imageModalLabel");
    modal.setAttribute("aria-hidden", "true");
    modal.innerHTML = `
      <div class="modal-dialog modal-fullscreen-sm-down modal-lg">
        <div class="modal-content bg-black border-0">
          <div class="modal-header border-0 bg-black">
            <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal" aria-label="Close"></button>
          </div>
          <div class="modal-body image-modal-content">
            <img src="${imageSrc}" alt="${imageAlt}" class="img-fluid">
          </div>
          <div class="modal-footer border-0 bg-black justify-content-center">
            ${galleryItems.length > 1 ? `
              <button type="button" class="btn btn-outline-light btn-sm" id="prevImage">
                <i class="bi bi-chevron-left"></i> Previous
              </button>
              <span class="text-light mx-2"><span id="imageCounter">${currentIndex + 1}</span> / ${galleryItems.length}</span>
              <button type="button" class="btn btn-outline-light btn-sm" id="nextImage">
                Next <i class="bi bi-chevron-right"></i>
              </button>
            ` : ''}
          </div>
        </div>
      </div>
    `;
    
    document.body.appendChild(modal);
    const bsModal = new bootstrap.Modal(modal);
    bsModal.show();
    
    // Handle gallery navigation
    if (galleryItems.length > 1) {
      let currentIdx = currentIndex;
      
      document.getElementById("prevImage").addEventListener("click", () => {
        currentIdx = (currentIdx - 1 + galleryItems.length) % galleryItems.length;
        updateModalImage(galleryItems[currentIdx], currentIdx, galleryItems.length);
      });
      
      document.getElementById("nextImage").addEventListener("click", () => {
        currentIdx = (currentIdx + 1) % galleryItems.length;
        updateModalImage(galleryItems[currentIdx], currentIdx, galleryItems.length);
      });
    }
    
    modal.addEventListener("hidden.bs.modal", () => modal.remove());
  }

  function updateModalImage(item, index, total) {
    const imageSrc = item.dataset.image;
    const imageAlt = item.dataset.alt || "Gallery Image";
    const modalImg = document.querySelector(".image-modal-content img");
    const counter = document.getElementById("imageCounter");
    
    if (modalImg) {
      modalImg.style.opacity = "0.5";
      setTimeout(() => {
        modalImg.src = imageSrc;
        modalImg.alt = imageAlt;
        modalImg.style.opacity = "1";
      }, 150);
    }
    if (counter) counter.textContent = index + 1;
  }

  initImageGallery();

  // ===== IMAGE HOVER ZOOM =====
  function initImageZoom() {
    const zoomImages = document.querySelectorAll(".img-zoom img");
    
    zoomImages.forEach((img) => {
      img.addEventListener("mouseenter", function() {
        this.style.transform = "scale(1.08)";
      });
      
      img.addEventListener("mouseleave", function() {
        this.style.transform = "scale(1)";
      });
    });
  }

  initImageZoom();

  // ===== CAROUSEL AUTOPLAY =====
  function initCarousels() {
    const carousels = document.querySelectorAll(".carousel");
    
    carousels.forEach((carousel) => {
      const bsCarousel = bootstrap.Carousel.getOrCreateInstance(carousel, {
        interval: 5000,
        wrap: true
      });
      
      // Pause on hover
      carousel.addEventListener("mouseenter", () => bsCarousel.pause());
      carousel.addEventListener("mouseleave", () => bsCarousel.cycle());
    });
  }

  initCarousels();

  // ===== FILTER TOGGLE =====
  document.querySelectorAll("[data-filter-toggle]").forEach((toggle) => {
    toggle.addEventListener("click", () => {
      const target = document.querySelector(toggle.dataset.target);
      if (target) target.classList.toggle("is-open");
    });
  });

  // ===== PAYMENT METHOD SELECTION =====
  document.querySelectorAll("[data-payment-form]").forEach((form) => {
    const methodInputs = Array.from(form.querySelectorAll("input[name='payment_method']"));
    const mobileSection = form.querySelector("[data-payment-section='mobile']");
    const cardSection = form.querySelector("[data-payment-section='card']");
    const cashSection = form.querySelector("[data-payment-section='cash']");
    const mobileMethods = ["airtel_money", "orange_money", "mpesa"];

    function updatePaymentFields() {
      const selected = methodInputs.find((input) => input.checked)?.value;
      if (mobileSection) mobileSection.classList.toggle("d-none", !mobileMethods.includes(selected));
      if (cardSection) cardSection.classList.toggle("d-none", selected !== "card");
      if (cashSection) cashSection.classList.toggle("d-none", selected !== "cash");
    }

    methodInputs.forEach((input) => input.addEventListener("change", updatePaymentFields));
    updatePaymentFields();
  });

  // ===== INSTANT FILTER =====
  const filterForm = document.querySelector("[data-instant-filter]");
  const cards = Array.from(document.querySelectorAll("[data-room-card]"));
  const resultCount = document.querySelector("[data-result-count]");
  const noResults = document.querySelector("[data-no-results]");

  if (filterForm && cards.length) {
    const capacityInput = filterForm.querySelector("[data-filter-capacity]");
    const typeInput = filterForm.querySelector("[data-filter-type]");
    const priceInput = filterForm.querySelector("[data-filter-price]");
    const priceOutput = filterForm.querySelector("[data-price-output]");
    const filterCount = document.querySelector("[data-filter-count]");
    const uiFilters = Array.from(filterForm.querySelectorAll("[data-ui-filter]"));

    function applyFilters() {
      const minCapacity = Number(capacityInput?.value || 0);
      const roomType = typeInput?.value || "";
      const maxPrice = Number(priceInput?.value || Infinity);
      let visible = 0;
      let active = 0;

      if (minCapacity) active += 1;
      if (roomType) active += 1;
      uiFilters.forEach((item) => {
        if (item.checked) active += 1;
      });

      if (priceOutput && priceInput) priceOutput.textContent = priceInput.value;

      cards.forEach((card) => {
        const cardCapacity = Number(card.dataset.capacity || 0);
        const cardType = card.dataset.roomType || "";
        const cardPrice = Number(card.dataset.price || 0);
        const matchesCapacity = !minCapacity || cardCapacity >= minCapacity;
        const matchesType = !roomType || cardType === roomType;
        const matchesPrice = !maxPrice || cardPrice <= maxPrice;
        const show = matchesCapacity && matchesType && matchesPrice;

        card.classList.toggle("d-none", !show);
        if (show) visible += 1;
      });

      if (resultCount) resultCount.textContent = visible;
      if (noResults) noResults.classList.toggle("d-none", visible !== 0);
      if (filterCount) filterCount.textContent = `${active} active`;
    }

    filterForm.addEventListener("input", applyFilters);
    filterForm.addEventListener("change", applyFilters);
    applyFilters();
  }

  // ===== SMOOTH SCROLL TO ANCHOR =====
  document.querySelectorAll('a[href^="#"]').forEach((anchor) => {
    anchor.addEventListener("click", function(e) {
      const href = this.getAttribute("href");
      if (href === "#") return;
      
      const target = document.querySelector(href);
      if (target) {
        e.preventDefault();
        target.scrollIntoView({
          behavior: "smooth",
          block: "start"
        });
      }
    });
  });

  // ===== TOAST NOTIFICATIONS =====
  function showToast(message, type = "primary") {
    let wrap = document.querySelector("[data-toast-wrap]");
    if (!wrap) {
      wrap = document.createElement("div");
      wrap.dataset.toastWrap = "";
      wrap.className = "toast-container position-fixed top-0 end-0 p-3";
      wrap.style.zIndex = "1080";
      document.body.appendChild(wrap);
    }

    const toastEl = document.createElement("div");
    toastEl.className = `toast align-items-center text-bg-${type} border-0`;
    toastEl.setAttribute("role", "alert");
    toastEl.innerHTML = `
      <div class="d-flex">
        <div class="toast-body">${message}</div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
      </div>
    `;
    wrap.appendChild(toastEl);

    const toast = new bootstrap.Toast(toastEl, { delay: 3800 });
    toast.show();
    toastEl.addEventListener("hidden.bs.toast", () => toastEl.remove());
  }

  // ===== REVEAL ITEMS ON SCROLL =====
  const revealItems = document.querySelectorAll(".reveal-item");
  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.15 }
    );
    revealItems.forEach((item) => observer.observe(item));
  } else {
    revealItems.forEach((item) => item.classList.add("is-visible"));
  }

  // ===== KEYBOARD NAVIGATION FOR MODALS =====
  document.addEventListener("keydown", function(e) {
    if (e.key === "Escape") {
      const modal = document.querySelector(".modal.show");
      if (modal) {
        bootstrap.Modal.getInstance(modal)?.hide();
      }
    }
  });

})();

