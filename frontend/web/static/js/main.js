async function launchDesktopGame(mode, ghost = null) {
  const statusEl = document.getElementById("launch-status");
  if (statusEl) {
    statusEl.textContent = "Launching PAC-MIND Desktop GUI...";
  }
  try {
    const resp = await fetch("/api/launch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode, ghost }),
    });
    const data = await resp.json();
    if (statusEl) {
      statusEl.textContent = data.ok
        ? data.message
        : `Could not launch: ${data.error || "Unknown error"}`;
    }
  } catch (err) {
    if (statusEl) {
      statusEl.textContent = "Launch request failed — run `python main.py` from terminal.";
    }
  }
}

function initProfileCharts(stats) {
  if (!stats || typeof Chart === "undefined") return;

  const scoreCanvas = document.getElementById("scoreProgressChart");
  if (scoreCanvas) {
    const recent = stats.recent_matches || [];
    const labels = recent.map((m, idx) => `#${idx + 1} (${m.mode})`);
    const scores = recent.map((m) => m.score);
    new Chart(scoreCanvas, {
      type: "line",
      data: {
        labels: labels.length ? labels : ["No Matches Yet"],
        datasets: [
          {
            label: "Match Score",
            data: scores.length ? scores : [0],
            borderColor: "#ffc238",
            backgroundColor: "rgba(255, 194, 56, 0.2)",
            fill: true,
            tension: 0.3,
          },
        ],
      },
      options: {
        plugins: { legend: { labels: { color: "#eef3ff" } } },
        scales: {
          x: { ticks: { color: "#9eb0df" }, grid: { color: "rgba(49,70,148,0.25)" } },
          y: { ticks: { color: "#9eb0df" }, grid: { color: "rgba(49,70,148,0.25)" } },
        },
      },
    });
  }

  const modeCanvas = document.getElementById("modeBreakdownChart");
  if (modeCanvas) {
    const mb = stats.mode_breakdown || {};
    const classicCount = mb.classic ? mb.classic.count : 0;
    const ghostCount = mb.ghost ? mb.ghost.count : 0;
    const quickCount = mb.quick ? mb.quick.count : 0;
    new Chart(modeCanvas, {
      type: "doughnut",
      data: {
        labels: ["Play Classic", "Ghost Mode", "Quick Arcade"],
        datasets: [
          {
            data: [classicCount, ghostCount, quickCount],
            backgroundColor: ["#ffc238", "#f24c62", "#38d9ff"],
            borderColor: "#11193b",
            borderWidth: 3,
          },
        ],
      },
      options: {
        plugins: { legend: { labels: { color: "#eef3ff" } } },
      },
    });
  }
}
