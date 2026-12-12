/* charts.js – CAR OS Chart.js helpers */

// ── Global Chart.js defaults ───────────────────────────────────
Chart.defaults.color = '#656562';
Chart.defaults.borderColor = '#deddda';
Chart.defaults.font.family = "'Inter', sans-serif";
Chart.defaults.font.size = 12;

const TEAL    = '#da715c';
const CYAN    = '#7089b6';
const HEALTHY = '#519c67';
const WARN    = '#e5aa46';
const CRIT    = '#da614c';
const INFO    = '#597cbd';

const PALETTE = [TEAL, CYAN, '#818cf8', '#f472b6', WARN, '#a78bfa', '#34d399', '#fb923c'];

// ── Health Status Doughnut ────────────────────────────────────
function renderHealthChart(canvasId, healthy, attention, critical) {
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  const total = healthy + attention + critical;
  if (total === 0) {
    ctx.parentElement.innerHTML = '<div class="empty-state" style="padding:40px"><div class="empty-icon">📊</div><p>No vehicle data yet</p></div>';
    return;
  }

  new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: ['Healthy', 'Attention', 'Critical'],
      datasets: [{
        data: [healthy, attention, critical],
        backgroundColor: [HEALTHY + 'cc', WARN + 'cc', CRIT + 'cc'],
        borderColor:     [HEALTHY, WARN, CRIT],
        borderWidth: 2,
        hoverBorderWidth: 3,
        hoverOffset: 6,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '68%',
      plugins: {
        legend: {
          display: false,
          labels: { padding: 16, usePointStyle: true, pointStyleWidth: 10 },
        },
        tooltip: {
          callbacks: {
            label: function (ctx) {
              const pct = ((ctx.parsed / total) * 100).toFixed(1);
              return ` ${ctx.label}: ${ctx.parsed} (${pct}%)`;
            },
          },
        },
      },
    },
  });
}

// ── Monthly Expense Bar Chart ─────────────────────────────────
function renderExpenseChart(canvasId, monthlyData) {
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  if (!monthlyData || monthlyData.length === 0) {
    ctx.parentElement.innerHTML = '<div class="empty-state" style="padding:40px"><div class="empty-icon">📊</div><p>No expense data yet</p></div>';
    return;
  }

  const labels  = monthlyData.map(d => d.month);
  const totals  = monthlyData.map(d => d.total);

  new Chart(ctx, {
    type: 'line',
    data: {
      labels,
      datasets: [{
        label: 'Expenses (₹)',
        data: totals,
        backgroundColor: TEAL + '16',
        borderColor: TEAL,
        borderWidth: 2.5,
        tension: 0.35,
        pointBackgroundColor: '#fff',
        pointRadius: 4,
        fill: true,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: ctx => ' ₹' + ctx.parsed.y.toLocaleString('en-IN'),
          },
        },
      },
      scales: {
        y: {
          beginAtZero: true,
          grid: { color: '#deddda88' },
          ticks: { callback: v => '₹' + (v >= 1000 ? (v/1000).toFixed(0)+'K' : v) },
        },
        x: { grid: { display: false } },
      },
    },
  });
}

// ── Maintenance Cost by Category (Pie) ────────────────────────
function renderCategoryChart(canvasId, categoryData) {
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  const labels = Object.keys(categoryData);
  const values = Object.values(categoryData);

  if (labels.length === 0) {
    ctx.parentElement.innerHTML = '<div class="empty-state" style="padding:40px"><div class="empty-icon">🔧</div><p>No maintenance data yet</p></div>';
    return;
  }

  new Chart(ctx, {
    type: 'pie',
    data: {
      labels,
      datasets: [{
        data: values,
        backgroundColor: PALETTE.map(c => c + 'bb'),
        borderColor: PALETTE,
        borderWidth: 1.5,
        hoverOffset: 8,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          position: 'bottom',
          labels: { padding: 12, usePointStyle: true, pointStyleWidth: 8, font: { size: 11 } },
        },
        tooltip: {
          callbacks: {
            label: ctx => ' ₹' + ctx.parsed.toLocaleString('en-IN'),
          },
        },
      },
    },
  });
}

// ── Fuel Trend Line Chart ─────────────────────────────────────
function renderFuelTrendChart(canvasId, trendData) {
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  if (!trendData || trendData.length === 0) {
    ctx.parentElement.innerHTML = '<div class="empty-state" style="padding:30px"><div class="empty-icon">⛽</div><p>No fuel data yet</p></div>';
    return;
  }

  const labels = trendData.map(d => d.month);
  const costs  = trendData.map(d => d.cost);
  const dists  = trendData.map(d => d.distance);

  new Chart(ctx, {
    type: 'line',
    data: {
      labels,
      datasets: [
        {
          label: 'Cost (₹)',
          data: costs,
          borderColor: TEAL,
          backgroundColor: TEAL + '22',
          fill: true,
          tension: 0.4,
          borderWidth: 2,
          pointRadius: 4,
          pointBackgroundColor: TEAL,
          yAxisID: 'y',
        },
        {
          label: 'Distance (km)',
          data: dists,
          borderColor: CYAN,
          backgroundColor: CYAN + '22',
          fill: false,
          tension: 0.4,
          borderWidth: 2,
          pointRadius: 4,
          pointBackgroundColor: CYAN,
          yAxisID: 'y1',
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      plugins: { legend: { position: 'top', labels: { usePointStyle: true } } },
      scales: {
        y: {
          type: 'linear', position: 'left',
          grid: { color: '#deddda66' },
          ticks: { callback: v => '₹' + (v >= 1000 ? (v/1000).toFixed(0)+'K' : v) },
        },
        y1: {
          type: 'linear', position: 'right',
          grid: { drawOnChartArea: false },
          ticks: { callback: v => v + 'km' },
        },
        x: { grid: { display: false } },
      },
    },
  });
}

// ── Valuation comparison bar chart ───────────────────────────
function renderValuationChart(canvasId, vehicles, values) {
  const ctx = document.getElementById(canvasId);
  if (!ctx || !vehicles || vehicles.length === 0) return;

  new Chart(ctx, {
    type: 'bar',
    data: {
      labels: vehicles,
      datasets: [{
        label: 'Estimated Value (₹)',
        data: values,
        backgroundColor: PALETTE.slice(0, vehicles.length).map(c => c + '88'),
        borderColor: PALETTE.slice(0, vehicles.length),
        borderWidth: 2,
        borderRadius: 6,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      indexAxis: 'y',
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: ctx => ' ₹' + ctx.parsed.x.toLocaleString('en-IN'),
          },
        },
      },
      scales: {
        x: {
          beginAtZero: true,
          grid: { color: '#deddda66' },
          ticks: { callback: v => '₹' + (v >= 1e5 ? (v/1e5).toFixed(1)+'L' : (v/1000).toFixed(0)+'K') },
        },
        y: { grid: { display: false } },
      },
    },
  });
}

// ── Multi-Value (Showroom vs Market vs Resale) Grouped Chart ─
function renderTriValuationChart(canvasId, vehicles, showroomPrices, marketPrices, resaleValues) {
  const ctx = document.getElementById(canvasId);
  if (!ctx || !vehicles || vehicles.length === 0) return;

  new Chart(ctx, {
    type: 'bar',
    data: {
      labels: vehicles,
      datasets: [
        {
          label: 'Original Showroom (₹)',
          data: showroomPrices,
          backgroundColor: '#597cbdaa',
          borderColor: '#597cbd',
          borderWidth: 1.5,
          borderRadius: 4,
        },
        {
          label: 'Current Market Price (₹)',
          data: marketPrices,
          backgroundColor: '#7089b6aa',
          borderColor: '#7089b6',
          borderWidth: 1.5,
          borderRadius: 4,
        },
        {
          label: 'Estimated Resale Value (₹)',
          data: resaleValues,
          backgroundColor: '#da715cdd',
          borderColor: '#da715c',
          borderWidth: 1.5,
          borderRadius: 4,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { position: 'top', labels: { usePointStyle: true, padding: 16 } },
        tooltip: {
          callbacks: {
            label: ctx => ` ${ctx.dataset.label}: ₹${ctx.parsed.y ? ctx.parsed.y.toLocaleString('en-IN') : 'N/A'}`,
          },
        },
      },
      scales: {
        y: {
          beginAtZero: true,
          grid: { color: '#deddda66' },
          ticks: { callback: v => '₹' + (v >= 1e5 ? (v/1e5).toFixed(1)+'L' : (v/1000).toFixed(0)+'K') },
        },
        x: { grid: { display: false } },
      },
    },
  });
}

// ── Monthly Trip Distance & Count Trend Chart ─────────────────
function renderTripMonthlyChart(canvasId, monthlyStats) {
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  if (!monthlyStats || monthlyStats.length === 0) {
    ctx.parentElement.innerHTML = '<div class="empty-state" style="padding:32px"><div class="empty-icon">🗺️</div><p>No trip data yet</p></div>';
    return;
  }

  const labels = monthlyStats.map(d => d.month);
  const dists  = monthlyStats.map(d => d.distance_km);
  const counts = monthlyStats.map(d => d.trip_count);

  new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [
        {
          label: 'Distance (km)',
          data: dists,
          backgroundColor: TEAL + '66',
          borderColor: TEAL,
          borderWidth: 2,
          borderRadius: 6,
          yAxisID: 'y',
        },
        {
          type: 'line',
          label: 'Trips',
          data: counts,
          borderColor: CYAN,
          backgroundColor: CYAN + '22',
          tension: 0.35,
          borderWidth: 2,
          pointRadius: 4,
          pointBackgroundColor: CYAN,
          yAxisID: 'y1',
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      plugins: { legend: { position: 'top', labels: { usePointStyle: true } } },
      scales: {
        y: {
          beginAtZero: true,
          position: 'left',
          grid: { color: '#deddda66' },
          ticks: { callback: v => v + ' km' },
        },
        y1: {
          beginAtZero: true,
          position: 'right',
          grid: { drawOnChartArea: false },
          ticks: { precision: 0 },
        },
        x: { grid: { display: false } },
      },
    },
  });
}

// ── Vehicle-Wise Trip Distance Bar Chart ──────────────────────
function renderTripVehicleChart(canvasId, vehicleSummary) {
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  const active = (vehicleSummary || []).filter(v => v.trip_count > 0);
  if (active.length === 0) {
    ctx.parentElement.innerHTML = '<div class="empty-state" style="padding:32px"><div class="empty-icon">🚘</div><p>No vehicle trip distance data yet</p></div>';
    return;
  }

  const labels = active.map(v => v.registration_number);
  const dists  = active.map(v => v.distance_km);

  new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [{
        label: 'Distance Travelled (km)',
        data: dists,
        backgroundColor: PALETTE.slice(0, active.length).map(c => c + '88'),
        borderColor: PALETTE.slice(0, active.length),
        borderWidth: 2,
        borderRadius: 6,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      indexAxis: 'y',
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: c => ` ${c.parsed.x.toLocaleString('en-IN')} km` } },
      },
      scales: {
        x: {
          beginAtZero: true,
          grid: { color: '#deddda66' },
          ticks: { callback: v => v + ' km' },
        },
        y: { grid: { display: false } },
      },
    },
  });
}

// ── Personal vs Business vs Rental Comparison Chart ───────────
function renderTripCategoryChart(canvasId, categoryComparison) {
  const ctx = document.getElementById(canvasId);
  if (!ctx || !categoryComparison) return;

  const cats = Object.keys(categoryComparison);
  const dists = cats.map(c => categoryComparison[c].distance_km || 0);
  const total = dists.reduce((a, b) => a + b, 0);

  if (total === 0) {
    ctx.parentElement.innerHTML = '<div class="empty-state" style="padding:32px"><div class="empty-icon">🏷️</div><p>No categorized trips yet</p></div>';
    return;
  }

  new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: cats,
      datasets: [{
        data: dists,
        backgroundColor: [TEAL + 'cc', CYAN + 'cc', WARN + 'cc'],
        borderColor: [TEAL, CYAN, WARN],
        borderWidth: 2,
        hoverOffset: 6,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '64%',
      plugins: {
        legend: { position: 'bottom', labels: { padding: 14, usePointStyle: true } },
        tooltip: {
          callbacks: {
            label: c => {
              const pct = ((c.parsed / total) * 100).toFixed(1);
              return ` ${c.label}: ${c.parsed.toLocaleString('en-IN')} km (${pct}%)`;
            },
          },
        },
      },
    },
  });
}

// ── Monthly Trip Expenses Chart (Fuel vs Other Expenses) ──────
function renderTripMonthlyExpenseChart(canvasId, monthlyStats) {
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  if (!monthlyStats || monthlyStats.length === 0) {
    ctx.parentElement.innerHTML = '<div class="empty-state" style="padding:32px"><div class="empty-icon">💸</div><p>No trip expense data yet</p></div>';
    return;
  }

  const labels = monthlyStats.map(d => d.month);
  const fuelCosts = monthlyStats.map(d => d.fuel_cost || 0);
  const otherCosts = monthlyStats.map(d => d.other_expenses || 0);

  new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [
        {
          label: 'Fuel / Energy Cost (₹)',
          data: fuelCosts,
          backgroundColor: TEAL + '77',
          borderColor: TEAL,
          borderWidth: 1.5,
          borderRadius: 4,
        },
        {
          label: 'Other Expenses (Toll, Parking, Food) (₹)',
          data: otherCosts,
          backgroundColor: WARN + '77',
          borderColor: WARN,
          borderWidth: 1.5,
          borderRadius: 4,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { position: 'top', labels: { usePointStyle: true } },
        tooltip: {
          callbacks: {
            label: c => ` ${c.dataset.label}: ₹${c.parsed.y.toLocaleString('en-IN')}`,
          },
        },
      },
      scales: {
        x: { stacked: true, grid: { display: false } },
        y: {
          stacked: true,
          beginAtZero: true,
          grid: { color: '#deddda66' },
          ticks: { callback: v => '₹' + (v >= 1000 ? (v / 1000).toFixed(0) + 'K' : v) },
        },
      },
    },
  });
}
