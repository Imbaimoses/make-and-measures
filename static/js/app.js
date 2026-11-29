document.addEventListener("DOMContentLoaded", function () {
    const shell = document.querySelector(".app-shell");
    const toggle = document.getElementById("menuToggle");
    const backdrop = document.getElementById("sidebarBackdrop");

    if (!shell || !toggle) {
        return;
    }

    function closeSidebar() {
        shell.classList.remove("sidebar-open");
        toggle.setAttribute("aria-expanded", "false");
        toggle.setAttribute("aria-label", "Open navigation");
    }

    function openSidebar() {
        shell.classList.add("sidebar-open");
        toggle.setAttribute("aria-expanded", "true");
        toggle.setAttribute("aria-label", "Close navigation");
    }

    toggle.addEventListener("click", function () {
        if (shell.classList.contains("sidebar-open")) {
            closeSidebar();
        } else {
            openSidebar();
        }
    });

    if (backdrop) {
        backdrop.addEventListener("click", closeSidebar);
    }

    document.querySelectorAll(".side-navigation a").forEach(function (link) {
        link.addEventListener("click", function () {
            if (window.innerWidth <= 760) {
                closeSidebar();
            }
        });
    });

    window.addEventListener("resize", function () {
        if (window.innerWidth > 760) {
            closeSidebar();
        }
    });
});
