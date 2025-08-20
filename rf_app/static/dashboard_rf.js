function toggleIndexRows() {
  const indexMap = {
    "NIFTY": document.querySelector('input[name="enable_nifty"]'),
    "BANKNIFTY": document.querySelector('input[name="enable_banknifty"]'),
    "SENSEX": document.querySelector('input[name="enable_sensex"]'),
  };

  document.querySelectorAll(".index-row").forEach(row => {
    const idx = row.getAttribute("data-index");
    const checkbox = indexMap[idx];
    if (checkbox && checkbox.checked) {
      row.style.display = "";
    } else {
      row.style.display = "none";
    }
  });
}

// Call on page load
toggleIndexRows();

// Also bind to checkbox changes
document.querySelectorAll('input[name^="enable_"]').forEach(cb => {
  cb.addEventListener("change", toggleIndexRows);
});

const refreshInterval = 1000;
// Update both OHLC and LTP tables for all open positions dynamically
const index = "{{ index|default:'NIFTY' }}";


function updateohlcdata() {
  fetch('/ohlc-data/{{ index }}/')
    .then(response => response.json())
    .then(data => {
      const ohlcTable = document.getElementById("ohlc-table");
      ohlcTable.innerHTML = "";

      data.ohlc_data.forEach(pos => {
        ohlcTable.insertAdjacentHTML("beforeend", `
        <tr>
          <td class="p-2">${pos.type}</td>
          <td class="p-2">${pos.symbol}</td>
          <td class="p-2">${pos.ohlc.time}</td>
          <td class="p-2">${pos.ohlc.open}</td>
          <td class="p-2">${pos.ohlc.high}</td>
          <td class="p-2">${pos.ohlc.low}</td>
          <td class="p-2">${pos.ohlc.close}</td>
        </tr>
      `);
      });
    })
    .catch(error => {
      console.error("Error fetching OHLC data:", error);
    });
}

updateohlcdata();
setInterval(updateohlcdata, 10000);



function updateLtpAndMtm() {
  fetch('/ltp-data/{{ index }}/')
    .then(response => response.json())
    .then(data => {
      // --- OHLC Table ---
      // const ohlcTable = document.getElementById("ohlc-table");
      const ltpTable = document.getElementById("ltp-table");
      // ohlcTable.innerHTML = "";
      ltpTable.innerHTML = "";
      //   data.positions.forEach(pos => {
      //     ohlcTable.insertAdjacentHTML("beforeend", `
      //   <tr>
      //     <td class="p-2">${pos.type}</td>
      //     <td class="p-2">${pos.symbol}</td>
      //     <td class="p-2">${pos.ohlc.time}</td>
      //     <td class="p-2">${pos.ohlc.open}</td>
      //     <td class="p-2">${pos.ohlc.high}</td>
      //     <td class="p-2">${pos.ohlc.low}</td>
      //     <td class="p-2">${pos.ohlc.close}</td>
      //   </tr>
      // `);
      //   });

      // --- LTP Table with Initial and Current Entry Price ---

      // Calculate diff with explicit sign using current_entry_price!

      data.positions.forEach(pos => {
        ltpTable.insertAdjacentHTML("beforeend", `
      <tr>
        <td class="p-2">${pos.type}</td>
        <td class="p-2">${pos.symbol}</td>
        <td class="p-2">${pos.entry_price !== undefined ? pos.entry_price : '--'}</td>
        <td class="p-2">${pos.target_price !== undefined ? pos.target_price : '--'}</td>
        <td class="p-2">${pos.ltp}</td>
        <td class="p-2">${pos.qty}</td>
        <td class="p-2">
          <span class="${pos.diff > 0 ? 'text-green-600' : 'text-red-600'}">
            ${pos.diff}
          </span>
        </td>
      </tr>
    `);
      });

      // --- MTM ---
    });
}

updateLtpAndMtm();
setInterval(updateLtpAndMtm, refreshInterval);

// --- Config form confirmation and order history update unchanged ---

document.getElementById('config-form').addEventListener('submit', function (e) {
  const missingValues = Array.from(this.querySelectorAll("input[type=number]"))
    .filter(input => input.value === "" || input.value === "None");

  if (missingValues.length > 0) {
    e.preventDefault();
    alert("⚠️ Some configuration fields are missing or empty. Please fill all required values.");
    return;
  }

  if (!confirm("⚠️ You are about to change your strategy settings. Proceed?")) {
    e.preventDefault();
  }
});

function updateOrderHistory() {
  fetch('/order-history-data/{{ index }}/')
    .then(response => response.json())
    .then(data => {
      const tbody = document.getElementById("order-table");
      if (!tbody) return;
      tbody.innerHTML = ""; // Clear old rows
      data.orders.forEach(order => {
        const isCurrent = (
          order.symbol === "{{ config.ce_symbol }}" ||
          order.symbol === "{{ config.pe_symbol }}"
        );
        const rowClass = isCurrent ? "bg-yellow-100" : "";
        const row = `<tr class="${rowClass}">
          <td class="p-2">${order.time}</td>
          <td class="p-2">${order.symbol}</td>
          <td class="p-2">${order.type}</td>
          <td class="p-2">${order.qty}</td>
          <td class="p-2">${order.price}</td>
          <td class="p-2">${order.type}</td>
          <td class="p-2">${order.status}</td>
      </tr>`;
        tbody.insertAdjacentHTML("beforeend", row);

        document.getElementById('orders-count').textContent = "Total Orders: " + data.total_count;
      });
    })
    .catch(error => console.error("Order History fetch failed:", error));
}

setInterval(updateOrderHistory, refreshInterval);
updateOrderHistory();

// P&L fetch
function fetchPnl() {
  fetch('/api/pnl/{{ index }}/')
    .then(response => response.json())
    .then(data => {
      if (data.mtm !== undefined) {
        const mtm = parseFloat(data.mtm).toFixed(2);
        const mtmElem = document.getElementById("live-mtm");
        if (mtmElem) {
          mtmElem.innerText = `₹${mtm}`;
          mtmElem.className = `text-2xl font-bold ${mtm >= 0 ? 'text-green-600' : 'text-red-600'}`;
        }
      }

      document.getElementById('realized-pnl').textContent = "Realized P&L: " + data.realized_pnl;
      document.getElementById('unrealized-pnl').textContent = "Unrealized P&L: " + data.unrealized_pnl;
    });
}

// Fetch on page load
fetchPnl();

// Optionally, update every 10 seconds
setInterval(fetchPnl, 1000);