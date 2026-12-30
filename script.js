(function () {
    const parentDoc = window.parent.document;

    // 1. Live Clock Updater inside the Hero Banner
    function updateClock() {
        const clockEl = parentDoc.getElementById("live-system-clock");
        if (clockEl) {
            const now = new Date();
            const options = {
                weekday: "short",
                day: "2-digit",
                month: "short",
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit"
            };
            clockEl.textContent = "🟢 Online • " + now.toLocaleDateString("en-IN", options);
        }
    }

    setInterval(updateClock, 1000);
    updateClock();

    // 2. Smooth ripple/click feedback on Streamlit buttons
    parentDoc.addEventListener("click", function (e) {
        const btn = e.target.closest("button");
        if (btn) {
            btn.style.transform = "scale(0.97)";
            setTimeout(() => {
                btn.style.transform = "";
            }, 130);
        }
    });
})();
