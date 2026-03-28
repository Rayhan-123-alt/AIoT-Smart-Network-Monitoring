const firebaseConfig = {
    apiKey: "AIzaSyBkqFKp4cw5veeYni5zzpD0AKIMHoQV-oQ",
    authDomain: "aiot-40b4d.firebaseapp.com",
    databaseURL: "https://aiot-40b4d-default-rtdb.asia-southeast1.firebasedatabase.app/",
    projectId: "aiot-40b4d",
    storageBucket: "aiot-40b4d.firebasestorage.app",
    messagingSenderId: "248989133486",
    appId: "1:248989133486:web:99c54f427aa86bbd8cdb3f"
};

let chart = null;
let networkData = [];
let anomalyData = [];
let forecastChart = null;

const MAX_CHART_POINTS = 20;
const MAX_TABLE_ROWS = 10;

function initializeFirebase() {
  try {
    const { initializeApp, getDatabase, ref, onValue } = window.firebaseModules;

    const app = initializeApp(firebaseConfig);
    const database = getDatabase(app);
    const networkRef = ref(database, 'network_monitoring');
    const predictionRef = ref(database, 'prediction');

    onValue(predictionRef, (snapshot) => {
      const pred = snapshot.val();
      if (!pred) return;

      updatePredictionUI(pred);
    });

    onValue(networkRef, (snapshot) => {
      const data = snapshot.val();

      if (data) {
        hideConfigNotice();
        processNetworkData(data);
      }
    }, (error) => {
      console.error('Firebase error:', error);
      showError('Error connecting to Firebase. Please check your configuration.');
    });

    hideLoadingOverlay();
  } catch (error) {
    console.error('Firebase initialization error:', error);
    showError('Failed to initialize Firebase. Please update your configuration in script.js');
    hideLoadingOverlay();
  }
}

function updatePredictionUI(pred) {
  // =========================
  // METRICS
  // =========================
  if (pred.metrics) {
    document.getElementById('acc').textContent = (pred.metrics.accuracy * 100).toFixed(1);
    document.getElementById('prec').textContent = (pred.metrics.precision * 100).toFixed(1);
    document.getElementById('rec').textContent = (pred.metrics.recall * 100).toFixed(1);
    document.getElementById('f1').textContent = (pred.metrics.f1 * 100).toFixed(1);
  }

  // =========================
  // FORECAST CHART
  // =========================
  updateForecastChartFromPrediction(pred);
}

function processNetworkData(data) {
  const dataArray = Array.isArray(data) ? data : Object.values(data);

  dataArray.sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp));

  networkData = dataArray.slice(0, MAX_CHART_POINTS).reverse();

  anomalyData = dataArray
  .filter(item => item.anomaly === -1)
  .sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp))
  .slice(0, MAX_TABLE_ROWS);

  updateUI(dataArray[0]);
  updateChart();
  //updateForecastChart();
  updateTables(dataArray);
}

function updateUI(latestData) {
  if (!latestData) return;

  updateStatusCards(latestData);
  updateMetricCards(latestData);
  updateAnomalyIndicator(latestData);
}

function updateForecastChartFromPrediction(pred) {
  const ctx = document.getElementById('forecastChart').getContext('2d');

  const days = pred.forecast_days || [];
  const hours = pred.forecast_hours || [];

  const maxLength = Math.max(days.length, hours.length);

  const labels = Array.from({ length: maxLength }, (_, i) => {
    if (i < hours.length) return `H+${i+1}`;
    return `D+${i+1}`;
  });

  if (forecastChart) {
    forecastChart.data.labels = labels;
    forecastChart.data.datasets[0].data = days;
    forecastChart.data.datasets[1].data = hours;
    forecastChart.update();
  } else {
    forecastChart = new Chart(ctx, {
      type: 'line',
      data: {
        labels: labels,
        datasets: [
          {
            label: 'Daily Forecast',
            data: days,
            borderColor: '#22c55e',
            backgroundColor: 'rgba(34,197,94,0.1)',
            tension: 0.4,
            fill: true,
            pointRadius: 3
          },
          {
            label: 'Hourly Forecast',
            data: hours,
            borderColor: '#f59e0b',
            backgroundColor: 'rgba(245,158,11,0.1)',
            tension: 0.4,
            fill: true,
            pointRadius: 3
          }
        ]
      },
      options: {
        responsive: true,
        plugins: {
          legend: { display: true }
        },
        scales: {
          x: { display: false },
          y: { display: false }
        }
      }
    });
  }
}

function updateStatusCards(data) {
  const ruleBasedCard = document.getElementById('ruleBasedStatus');
  const ruleBasedValue = document.getElementById('ruleBasedValue');
  const aiStatus = document.getElementById('aiStatus');
  const aiPredict = document.getElementById('aiStatusValue');

  // =======================
  // AI PREDICTION (LABEL)
  // =======================
  aiStatus.className = "status-card";

  if (data.prediction_ai === "CRITICAL") {
    aiPredict.textContent = "CRITICAL";
    aiPredict.className = "badge badge-critical";
    aiStatus.classList.add("card-critical");

  } else if (data.prediction_ai === "WARNING") {
    aiPredict.textContent = "WARNING";
    aiPredict.className = "badge badge-warning";
    aiStatus.classList.add("card-warning");

  } else if (data.prediction_ai === "NORMAL") {
    aiPredict.textContent = "NORMAL";
    aiPredict.className = "badge badge-normal";
    aiStatus.classList.add("card-normal");

  } else {
    aiPredict.textContent = "AI LEARNING...";
    aiPredict.className = "badge badge-processing";
    aiStatus.classList.add("card-processing");
  }

  ruleBasedValue.classList.remove('status-normal', 'status-warning', 'status-critical');

  if (data.status === 'NORMAL') {
    ruleBasedValue.textContent = 'NORMAL';
    ruleBasedValue.classList.add('status-normal');
  } else if (data.status === 'WARNING') {
    ruleBasedValue.textContent = 'WARNING';
    ruleBasedValue.classList.add('status-warning');
  } else if (data.status === 'CRITICAL') {
    ruleBasedValue.textContent = 'CRITICAL';
    ruleBasedValue.classList.add('status-critical');
  }

  aiStatusValue.classList.remove('status-normal', 'status-critical');

  // =======================
// AI SCORE (ANGKA)
// =======================
const aiScoreElement = document.getElementById('aiScoreValue');

if (aiScoreElement && data.ai_score !== undefined) {
  const score = parseFloat(data.ai_score);

  const formatted = score.toFixed(3).split('.');
  aiScoreElement.innerHTML = `
    ${formatted[0]}.<span class="decimal">${formatted[1]}</span>
  `;

  const card = document.getElementById('aiScoreCard');

  card.classList.remove('score-normal', 'score-warning', 'score-critical');

  if (score < -0.2) {
    card.classList.add('score-critical');
  } else if (score < 0) {
    card.classList.add('score-warning');
  } else {
    card.classList.add('score-normal');
  }
}
}

function updateMetricCards(data) {
  animateValue('delayValue', data.delay, ' ms');
  animateValue('packetLossValue', data.packet_loss, '%');
  animateValue('rxPowerValue', data.rx_power, ' dBm');
}

function animateValue(elementId, value, suffix = '') {
  const element = document.getElementById(elementId);
  element.classList.add('updating');
  element.textContent = value + suffix;

  setTimeout(() => {
    element.classList.remove('updating');
  }, 500);
}

function updateAnomalyIndicator(data) {
  const indicator = document.getElementById('anomalyIndicator');

  if (data.anomaly === -1) {
    indicator.classList.add('active');
  } else {
    indicator.classList.remove('active');
  }
}

function updateChart() {
  const ctx = document.getElementById('performanceChart').getContext('2d');

  const labels = networkData.map(item => formatTime(item.timestamp));
  const delayData = networkData.map(item => item.delay);
  const packetLossData = networkData.map(item => item.packet_loss);

  if (chart) {
    chart.data.labels = labels;
    chart.data.datasets[0].data = delayData;
    chart.data.datasets[1].data = packetLossData;
    chart.update('none');
  } else {
    chart = new Chart(ctx, {
      type: 'line',
      data: {
        labels: labels,
        datasets: [
          {
            label: 'Delay (ms)',
            data: delayData,
            borderColor: '#06b6d4',
            backgroundColor: 'rgba(6, 182, 212, 0.1)',
            borderWidth: 2,
            tension: 0.4,
            fill: true,
            pointRadius: 4,
            pointHoverRadius: 6,
            pointBackgroundColor: '#06b6d4',
            yAxisID: 'y'
          },
          {
            label: 'Packet Loss (%)',
            data: packetLossData,
            borderColor: '#3b82f6',
            backgroundColor: 'rgba(59, 130, 246, 0.1)',
            borderWidth: 2,
            tension: 0.4,
            fill: true,
            pointRadius: 4,
            pointHoverRadius: 6,
            pointBackgroundColor: '#3b82f6',
            yAxisID: 'y1'
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: true,
        aspectRatio: 2.5,
        interaction: {
          mode: 'index',
          intersect: false,
        },
        plugins: {
          legend: {
            display: true,
            position: 'top',
            labels: {
              color: '#f1f5f9',
              font: {
                size: 12,
                family: 'Inter'
              },
              usePointStyle: true,
              padding: 20
            }
          },
          tooltip: {
            backgroundColor: 'rgba(15, 23, 42, 0.9)',
            titleColor: '#06b6d4',
            bodyColor: '#f1f5f9',
            borderColor: '#475569',
            borderWidth: 1,
            padding: 12,
            displayColors: true,
            callbacks: {
              label: function(context) {
                let label = context.dataset.label || '';
                if (label) {
                  label += ': ';
                }
                label += context.parsed.y.toFixed(1);
                if (context.datasetIndex === 0) {
                  label += ' ms';
                } else {
                  label += '%';
                }
                return label;
              }
            }
          }
        },
        scales: {
          x: {
            grid: {
              color: 'rgba(71, 85, 105, 0.3)',
              drawBorder: false
            },
            ticks: {
              color: '#94a3b8',
              font: {
                size: 11
              }
            }
          },
          y: {
            type: 'linear',
            display: true,
            position: 'left',
            grid: {
              color: 'rgba(71, 85, 105, 0.3)',
              drawBorder: false
            },
            ticks: {
              color: '#06b6d4',
              font: {
                size: 11
              },
              callback: function(value) {
                return value + ' ms';
              }
            },
            title: {
              display: true,
              text: 'Delay (ms)',
              color: '#06b6d4',
              font: {
                size: 12,
                weight: 'bold'
              }
            }
          },
          y1: {
            type: 'linear',
            display: true,
            position: 'right',
            grid: {
              drawOnChartArea: false,
              drawBorder: false
            },
            ticks: {
              color: '#3b82f6',
              font: {
                size: 11
              },
              callback: function(value) {
                return parseFloat(value).toFixed(1) + '%';
              }
            },
            title: {
              display: true,
              text: 'Packet Loss (%)',
              color: '#3b82f6',
              font: {
                size: 12,
                weight: 'bold'
              }
            }
          }
        },
        animation: {
          duration: 750,
          easing: 'easeInOutQuart'
        }
      }
    });
  }
}

function updateTables(dataArray) {
  updateAnomalyTable();
  updateRecentDataTable(dataArray);
}

function updateAnomalyTable() {
  const tbody = document.getElementById('anomalyTableBody');

  if (anomalyData.length === 0) {
    tbody.innerHTML = '<tr><td colspan="4" class="no-data">No anomalies detected</td></tr>';
    return;
  }

  tbody.innerHTML = anomalyData.map(item => `
    <tr class="anomaly-row">
      <td>${formatDateTime(item.timestamp)}</td>
      <td>${item.delay}</td>
      <td>${item.packet_loss}</td>
      <td>${item.rx_power}</td>
    </tr>
  `).join('');
}

function updateRecentDataTable(dataArray) {
  const tbody = document.getElementById('recentDataBody');
  const recentData = dataArray.slice(0, MAX_TABLE_ROWS);

  if (recentData.length === 0) {
    tbody.innerHTML = '<tr><td colspan="4" class="no-data">Waiting for data...</td></tr>';
    return;
  }

  tbody.innerHTML = recentData.map(item => {
    const statusClass = item.status === 'NORMAL' ? 'status-normal' :
                       item.status === 'WARNING' ? 'status-warning' : 'status-critical';

    return `
      <tr${item.anomaly === -1 ? ' class="anomaly-row"' : ''}>
        <td>${formatDateTime(item.timestamp)}</td>
        <td>${item.delay}</td>
        <td>${item.packet_loss}</td>
        <td><span class="${statusClass}" style="padding: 4px 8px; border-radius: 4px; font-size: 0.85rem;">${item.status}</span></td>
      </tr>
    `;
  }).join('');
}

function formatTime(timestamp) {
  const date = new Date(timestamp);
  return date.toLocaleTimeString('en-US', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false
  });
}

function formatDateTime(timestamp) {
  const date = new Date(timestamp);
  return date.toLocaleString('en-US', {
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false
  });
}

function updateLiveClock() {
  const clockElement = document.getElementById('liveClock');
  const now = new Date();

  const timeString = now.toLocaleTimeString('en-US', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false
  });

  const dateString = now.toLocaleDateString('en-US', {
    month: 'short',
    day: '2-digit',
    year: 'numeric'
  });

  clockElement.textContent = `${timeString} | ${dateString}`;
}

function hideLoadingOverlay() {
  const overlay = document.getElementById('loadingOverlay');
  overlay.classList.add('hidden');
}

function hideConfigNotice() {
  const notice = document.getElementById('configNotice');
  notice.classList.add('hidden');
}

function showError(message) {
  console.error(message);
}

window.addEventListener('DOMContentLoaded', () => {
  updateLiveClock();
  setInterval(updateLiveClock, 1000);

  if (typeof window.firebaseModules !== 'undefined') {
    setTimeout(() => {
      initializeFirebase();
    }, 500);
  } else {
    console.error('Firebase modules not loaded');
    hideLoadingOverlay();
  }
});

const aiScoreCard = document.getElementById('aiScoreCard');
const modal = document.getElementById('aiScoreModal');
const closeBtn = document.querySelector('.modal-close');

// klik card → buka modal
aiScoreCard.addEventListener('click', () => {
  modal.style.display = 'block';
});

// klik X → tutup
closeBtn.addEventListener('click', () => {
  modal.style.display = 'none';
});

// klik luar modal → tutup
window.addEventListener('click', (e) => {
  if (e.target === modal) {
    modal.style.display = 'none';
  }
});

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    modal.style.display = 'none';
  }
});