document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-product-image]").forEach(function (image) {
        image.addEventListener("error", function () {
            const fallback = image.parentElement.querySelector("[data-image-fallback]");
            image.remove();
            if (fallback) fallback.hidden = false;
        }, { once: true });
    });

    document.querySelectorAll("form[data-confirm]").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            if (!window.confirm(form.getAttribute("data-confirm"))) event.preventDefault();
        });
    });

    const addButton = document.getElementById("addVariantButton");
    const rows = document.getElementById("variantRows");
    const template = document.getElementById("emptyVariantForm");
    if (!addButton || !rows || !template) return;

    const prefix = rows.dataset.prefix;
    const totalForms = document.getElementById(prefix + "-TOTAL_FORMS");
    if (!totalForms) {
        addButton.disabled = true;
        return;
    }

    addButton.addEventListener("click", function () {
        const nextIndex = Number.parseInt(totalForms.value, 10);
        if (!Number.isInteger(nextIndex) || nextIndex < 0) return;

        // Clone the Django empty form so its fields, labels and hidden IDs stay intact.
        const rowMarkup = template.innerHTML.replace(/__prefix__/g, String(nextIndex));
        rows.insertAdjacentHTML("beforeend", rowMarkup);
        totalForms.value = String(nextIndex + 1);

        const newRow = rows.querySelector('[data-variant-row]:last-child');
        const sizeInput = newRow?.querySelector('input[name$="-size"]');
        if (sizeInput) sizeInput.focus();
    });

    rows.addEventListener("change", function (event) {
        if (event.target.matches('input[type="checkbox"][name$="-DELETE"]')) {
            const row = event.target.closest("[data-variant-row]");
            if (row) row.classList.toggle("is-marked-delete", event.target.checked);
        }
    });
});
