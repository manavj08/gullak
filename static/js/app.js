/**
 * Gullak — the small amount of client-side behaviour the server-rendered
 * pages need. Everything here is progressive: if a script fails, every page
 * still submits and still reads.
 */
(function () {
  'use strict';

  const $ = (selector, scope) => (scope || document).querySelector(selector);
  const $$ = (selector, scope) => Array.from((scope || document).querySelectorAll(selector));

  const COLORS = {
    marigold: '#F5A524',
    mint: '#3FBF9F',
    chili: '#F2584B',
    muted: '#8C93A0',
    grid: 'rgba(234,231,224,0.07)',
  };

  const rupees = (value) =>
    '₹' + Number(value).toLocaleString('en-IN', { maximumFractionDigits: 0 });

  // -------------------------------------------------------------------------
  // Dashboard charts
  // -------------------------------------------------------------------------
  function readJson(id) {
    const node = document.getElementById(id);
    if (!node) return null;
    try {
      return JSON.parse(node.textContent);
    } catch (error) {
      return null;
    }
  }

  function baseOptions(valueFormatter) {
    return {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { intersect: false, mode: 'index' },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: '#1E2530',
          borderColor: '#2A3341',
          borderWidth: 1,
          titleColor: '#EAE7E0',
          bodyColor: '#EAE7E0',
          padding: 10,
          displayColors: false,
          callbacks: { label: (item) => valueFormatter(item.parsed.y ?? item.parsed) },
        },
      },
      scales: {
        x: {
          grid: { display: false },
          border: { display: false },
          ticks: { color: COLORS.muted, maxTicksLimit: 6, font: { size: 11 } },
        },
        y: {
          grid: { color: COLORS.grid },
          border: { display: false },
          ticks: { color: COLORS.muted, maxTicksLimit: 5, font: { size: 11 }, callback: rupees },
        },
      },
    };
  }

  function drawNetWorth() {
    const canvas = $('#net-worth-chart');
    const data = readJson('net-worth-data');
    if (!canvas || !data || !window.Chart) return;

    const context = canvas.getContext('2d');
    const gradient = context.createLinearGradient(0, 0, 0, canvas.height || 220);
    gradient.addColorStop(0, 'rgba(245,165,36,0.28)');
    gradient.addColorStop(1, 'rgba(245,165,36,0)');

    new window.Chart(context, {
      type: 'line',
      data: {
        labels: data.map((row) =>
          new Date(row.date).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })
        ),
        datasets: [
          {
            data: data.map((row) => row.net_worth),
            borderColor: COLORS.marigold,
            backgroundColor: gradient,
            borderWidth: 2,
            pointRadius: 0,
            pointHoverRadius: 4,
            pointHoverBackgroundColor: COLORS.marigold,
            fill: true,
            tension: 0.32,
          },
        ],
      },
      options: baseOptions((value) => 'Net worth ' + rupees(value)),
    });
  }

  function drawSpendByCategory() {
    const canvas = $('#spend-chart');
    const data = readJson('spend-data');
    if (!canvas || !data || !window.Chart) return;

    new window.Chart(canvas.getContext('2d'), {
      type: 'bar',
      data: {
        labels: data.map((row) => row.category),
        datasets: [
          {
            data: data.map((row) => row.amount),
            backgroundColor: COLORS.chili,
            hoverBackgroundColor: '#FF7568',
            borderRadius: 6,
            maxBarThickness: 34,
          },
        ],
      },
      options: baseOptions((value) => rupees(value) + ' spent'),
    });
  }

  // -------------------------------------------------------------------------
  // Account form: only show the fields the chosen category actually uses
  // -------------------------------------------------------------------------
  function accountCategorySwitcher() {
    const select = $('[data-category-select]');
    if (!select) return;

    const apply = () => {
      $$('[data-category-group]').forEach((group) => {
        const applies = group.dataset.categoryGroup.split(' ').includes(select.value);
        group.hidden = !applies;
      });
    };
    select.addEventListener('change', apply);
    apply();
  }

  // -------------------------------------------------------------------------
  // Expense forms: exact / percentage rows follow the split type and the
  // people actually ticked
  // -------------------------------------------------------------------------
  function splitTypeSwitcher() {
    const radios = $$('[data-split-type] input, input[data-split-type]');
    if (!radios.length) return;

    const apply = () => {
      const chosen = radios.find((radio) => radio.checked);
      const value = chosen ? chosen.value : 'equal';
      $$('[data-split-panel]').forEach((panel) => {
        panel.hidden = panel.dataset.splitPanel !== value;
      });
      syncParticipantRows();
    };

    radios.forEach((radio) => radio.addEventListener('change', apply));
    $$('[data-participant]').forEach((box) => box.addEventListener('change', syncParticipantRows));
    apply();
  }

  function syncParticipantRows() {
    const checked = new Set(
      $$('[data-participant]').filter((box) => box.checked).map((box) => box.value)
    );
    $$('[data-share-row]').forEach((row) => {
      const selected = checked.has(row.dataset.shareRow);
      row.hidden = !selected;
      $$('input', row).forEach((input) => {
        input.disabled = !selected;
      });
    });
  }

  // -------------------------------------------------------------------------
  // Tabs (add transaction: one-off vs transfer)
  // -------------------------------------------------------------------------
  function tabs() {
    $$('[data-tab-target]').forEach((button) => {
      button.addEventListener('click', () => {
        const group = button.closest('[data-tabs]');
        $$('[data-tab-target]', group).forEach((other) => {
          other.classList.toggle('tab-active', other === button);
          other.setAttribute('aria-selected', other === button ? 'true' : 'false');
        });
        $$('[data-tab-panel]', group).forEach((panel) => {
          panel.hidden = panel.dataset.tabPanel !== button.dataset.tabTarget;
        });
      });
    });
  }

  // -------------------------------------------------------------------------
  // Destructive actions ask once
  // -------------------------------------------------------------------------
  function confirmations() {
    document.addEventListener('submit', (event) => {
      const message = event.target.dataset ? event.target.dataset.confirm : null;
      if (message && !window.confirm(message)) event.preventDefault();
    });
  }

  // -------------------------------------------------------------------------
  // Invite box: say whether a username exists before the form is sent
  // -------------------------------------------------------------------------
  function usernameCheck() {
    const input = $('[data-username-check]');
    if (!input) return;
    const status = $('#username-status');
    if (!status) return;

    let timer = null;
    input.addEventListener('input', () => {
      window.clearTimeout(timer);
      const value = input.value.trim();
      if (!value) {
        status.textContent = '';
        return;
      }
      timer = window.setTimeout(() => {
        fetch('/username-lookup/?username=' + encodeURIComponent(value))
          .then((response) => response.json())
          .then((data) => {
            status.textContent = data.found ? 'Found @' + data.username : 'No account with that username';
            status.className = data.found ? 'mt-1.5 text-xs text-mint' : 'mt-1.5 text-xs text-chili';
          })
          .catch(() => {
            status.textContent = '';
          });
      }, 350);
    });
  }

  // -------------------------------------------------------------------------
  // Streak check-in posts the browser's own date, so a late-night tap lands
  // on the right day for the person rather than the server
  // -------------------------------------------------------------------------
  function localDateInputs() {
    $$('[data-local-date]').forEach((input) => {
      const now = new Date();
      const pad = (n) => String(n).padStart(2, '0');
      input.value = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
    });
  }

  // -------------------------------------------------------------------------
  // Disclosure panels (block / unblock / invite forms)
  // -------------------------------------------------------------------------
  function toggles() {
    $$('[data-toggle-target]').forEach((button) => {
      button.addEventListener('click', () => {
        const panel = document.getElementById(button.dataset.toggleTarget);
        if (!panel) return;
        panel.hidden = !panel.hidden;
        button.setAttribute('aria-expanded', panel.hidden ? 'false' : 'true');
        if (!panel.hidden) {
          const first = $('input, select', panel);
          if (first) first.focus();
        }
      });
    });
  }

  function init() {
    drawNetWorth();
    drawSpendByCategory();
    accountCategorySwitcher();
    splitTypeSwitcher();
    tabs();
    confirmations();
    usernameCheck();
    localDateInputs();
    toggles();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
