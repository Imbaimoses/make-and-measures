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
    if (addButton && rows && template) {
        const prefix = rows.dataset.prefix;
        const totalForms = document.getElementById(prefix + "-TOTAL_FORMS");
        addButton.addEventListener("click", function () {
            const nextIndex = Number(totalForms.value);
            const html = template.innerHTML.replace(/__prefix__/g, String(nextIndex));
            rows.insertAdjacentHTML("beforeend", html);
            totalForms.value = String(nextIndex + 1);
        });
        rows.addEventListener("change", function (event) {
            if (event.target.matches('input[type="checkbox"][name$="-DELETE"]')) {
                const row = event.target.closest("[data-variant-row]");
                if (row) row.classList.toggle("is-marked-delete", event.target.checked);
            }
        });
    }
});
