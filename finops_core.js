'use strict';

const FINOPS_PROVIDERS = ['AWS', 'Azure', 'GCP'];
const FINOPS_DAY_MS = 86400000;

function finopsSum(values) {
  return values.reduce((total, value) => total + value, 0);
}

function finopsMedian(values) {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

function finopsDay(timestamp) {
  return new Date(timestamp).toISOString().slice(0, 10);
}

function parseFinOpsCSV(text) {
  const lines = text.replace(/^\uFEFF/, '').trim().split(/\r?\n/);
  const dates = new Map();
  if (lines.shift()?.trim() !== 'date,provider,service,cost_usd') {
    throw new Error('Expected date,provider,service,cost_usd as the first row.');
  }
  if (lines.length > 30000) {
    throw new Error('Limit the file to 30,000 data rows.');
  }
  lines.forEach((line, index) => {
    const fields = line.match(/(?:^|,)(?:"(?:[^"]|"")*"|[^",]*)(?=,|$)/g);
    if (!fields || fields.length !== 4 || fields.join('') !== line) {
      throw new Error('Check the four CSV fields at row ' + (index + 2) + '.');
    }
    const [date, provider, service, value] = fields.map((field, column) =>
      field.slice(column ? 1 : 0).trim().replace(/^"(.*)"$/, '$1').replace(/""/g, '"'));
    const timestamp = Date.parse(date + 'T00:00:00Z');
    const providerIndex = FINOPS_PROVIDERS.indexOf(provider);
    if (!/^\d{4}-\d\d-\d\d$/.test(date) ||
        !Number.isFinite(timestamp) ||
        finopsDay(timestamp) !== date ||
        date > '9999-12-24' ||
        providerIndex < 0 ||
        !service ||
        service.length > 90 ||
        !/^\d+(\.\d{1,6})?$/.test(value) ||
        Number(value) > 1e8) {
      throw new Error('Check date, provider, service or USD cost on row ' + (index + 2) + '.');
    }
    if (!dates.has(timestamp)) {
      dates.set(timestamp, {t: timestamp, a: [0, 0, 0], items: []});
    }
    const row = dates.get(timestamp);
    const cost = Number(value);
    row.a[providerIndex] += cost;
    row.items.push({p: provider, s: service, x: cost});
  });
  const rows = [...dates.values()].sort((a, b) => a.t - b.t);
  if (rows.length < 14 || rows.length > 366 ||
      rows.some((row, index) => row.t !== rows[0].t + index * FINOPS_DAY_MS)) {
    throw new Error('Provide 14–366 consecutive dates, including zero-spend days.');
  }
  return rows;
}

function forecastFinOps(rows) {
  const weekCount = Math.floor(rows.length / 7);
  if (weekCount < 2) {
    throw new Error('FinOps forecasting requires at least 14 complete dates.');
  }
  const completeRows = rows.slice(0, weekCount * 7);
  const midpoint = (weekCount - 1) / 2;
  return FINOPS_PROVIDERS.map((_, providerIndex) => {
    const weeks = Array.from({length: weekCount}, (_, weekIndex) =>
      finopsSum(completeRows.slice(7 * weekIndex, 7 * weekIndex + 7).map(row => row.a[providerIndex])));
    const denominator = finopsSum(weeks.map((_, index) => (index - midpoint) ** 2));
    const slope = denominator
      ? finopsSum(weeks.map((week, index) => (index - midpoint) * week)) / denominator
      : 0;
    return Math.max(0, finopsSum(weeks) / weekCount + slope * (weekCount - midpoint));
  });
}

function detectFinOpsSpikes(rows) {
  const flags = [];
  for (let index = 7; index < rows.length; index++) {
    const previous = rows.slice(index - 7, index);
    const totals = previous.map(row => finopsSum(row.a));
    const baseline = finopsMedian(totals);
    const deviations = totals.map(total => Math.abs(total - baseline));
    const mad = finopsMedian(deviations);
    const jump = finopsSum(rows[index].a) - baseline;
    if (jump > Math.max(5, baseline * 0.2, 4.4478 * mad)) {
      const providerDelta = rows[index].a.map((cost, providerIndex) =>
        cost - finopsMedian(previous.map(row => row.a[providerIndex])));
      flags.push({
        i: index,
        jump,
        p: FINOPS_PROVIDERS[providerDelta.indexOf(Math.max(...providerDelta))],
      });
    }
  }
  return flags.sort((a, b) => b.jump - a.jump);
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    FINOPS_PROVIDERS,
    FINOPS_DAY_MS,
    parseFinOpsCSV,
    forecastFinOps,
    detectFinOpsSpikes,
  };
}
if (typeof window !== 'undefined') {
  window.FinOpsCore = {
    FINOPS_PROVIDERS,
    FINOPS_DAY_MS,
    parseFinOpsCSV,
    forecastFinOps,
    detectFinOpsSpikes,
  };
}
