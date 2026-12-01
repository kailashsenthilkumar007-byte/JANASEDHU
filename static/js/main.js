/* =========================================
   JANASETU - MAIN JAVASCRIPT
   ========================================= */

document.addEventListener("DOMContentLoaded", function () {

    // Mobile Navigation
    const menuToggle = document.querySelector(".menu-toggle");
    const navMenu = document.querySelector(".nav-menu");

    if (menuToggle && navMenu) {
        menuToggle.addEventListener("click", function () {
            const isOpen = navMenu.classList.toggle("active");

            menuToggle.setAttribute(
                "aria-expanded",
                String(isOpen)
            );
        });
    }

    // Close mobile menu after clicking a link
    document.querySelectorAll(".nav-menu a").forEach(function (link) {
        link.addEventListener("click", function () {
            if (navMenu) {
                navMenu.classList.remove("active");
            }

            if (menuToggle) {
                menuToggle.setAttribute("aria-expanded", "false");
            }
        });
    });

    // Auto dismiss flash messages
    const flashMessages = document.querySelectorAll(
        ".flash-message"
    );

    flashMessages.forEach(function (message) {
        const closeButton = message.querySelector(".flash-close");

        if (closeButton) {
            closeButton.addEventListener("click", function () {
                message.remove();
            });
        }
    });

    // Character counter for textareas
    document.querySelectorAll("textarea[maxlength]").forEach(function (textarea) {
        const maxLength = Number(textarea.getAttribute("maxlength"));

        const counter = document.createElement("small");
        counter.className = "character-counter";

        textarea.insertAdjacentElement("afterend", counter);

        function updateCounter() {
            counter.textContent =
                `${textarea.value.length} / ${maxLength} characters`;
        }

        textarea.addEventListener("input", updateCounter);
        updateCounter();
    });

    // Confirm logout
    document.querySelectorAll(".logout-link").forEach(function (link) {
        link.addEventListener("click", function (event) {
            const confirmed = window.confirm(
                "Are you sure you want to logout?"
            );

            if (!confirmed) {
                event.preventDefault();
            }
        });
    });

    // Confirm report submission
    document.querySelectorAll(".report-form").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            if (!form.checkValidity()) {
                event.preventDefault();
                form.reportValidity();
                return;
            }

            const submitButton = form.querySelector(
                'button[type="submit"]'
            );

            if (submitButton) {
                submitButton.disabled = true;
                submitButton.textContent = "Submitting...";
            }
        });
    });

});