'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {
  parseFinOpsCSV,
  forecastFinOps,
  detectFinOpsSpikes,
} = require('./finops_core');

function consecutiveCSV(days, duplicate = false) {
  const lines = ['date,provider,service,cost_usd'];
  for (let index = 0; index < days; index++) {
    const date = new Date(Date.UTC(2026, 0, index + 1)).toISOString().slice(0, 10);
    lines.push(`${date},AWS,EC2,10.25`);
    if (duplicate) lines.push(`${date},AWS,EC2,4.75`);
  }
  return lines.join('\n');
}

test('accepts a 14-day period', () => {
  const rows = parseFinOpsCSV(consecutiveCSV(14));
  assert.equal(rows.length, 14);
});

test('accepts partial periods and forecasts from complete weeks', () => {
  const rows = parseFinOpsCSV(consecutiveCSV(15));
  assert.equal(rows.length, 15);
  const forecast = forecastFinOps(rows);
  assert.equal(forecast.length, 3);
  assert.ok(forecast.every(value => Number.isFinite(value) && value >= 0));
});

test('duplicate provider/service rows on a date are summed', () => {
  const rows = parseFinOpsCSV(consecutiveCSV(14, true));
  assert.equal(rows.length, 14);
  assert.equal(rows[0].a[0], 15);
  assert.equal(rows[0].items.length, 2);
});

test('rejects short and overlong periods', () => {
  assert.throws(() => parseFinOpsCSV(consecutiveCSV(13)), /14–366/);
  assert.throws(() => parseFinOpsCSV(consecutiveCSV(367)), /14–366/);
});

test('rejects missing dates and date gaps', () => {
  const lines = ['date,provider,service,cost_usd'];
  for (let index = 0; index < 14; index++) {
    if (index === 5) continue;
    const date = new Date(Date.UTC(2026, 0, index + 1)).toISOString().slice(0, 10);
    lines.push(`${date},AWS,EC2,10`);
  }
  assert.throws(() => parseFinOpsCSV(lines.join('\n')), /consecutive dates/);
});

test('rejects malformed and non-finite CSV records', () => {
  assert.throws(
    () => parseFinOpsCSV('date,provider,service,cost_usd\n2026-02-30,AWS,EC2,10'),
    /Check date/,
  );
  assert.throws(
    () => parseFinOpsCSV(consecutiveCSV(14).replace('10.25', 'NaN')),
    /Check date/,
  );
  assert.throws(
    () => parseFinOpsCSV(consecutiveCSV(14).replace('AWS,EC2,10.25', 'AWS')),
    /four CSV fields/,
  );
  assert.throws(
    () => parseFinOpsCSV('wrong,header\n2026-01-01,AWS,EC2,10'),
    /first row/,
  );
});

test('quoted services remain valid and escaped quotes are preserved', () => {
  const lines = ['date,provider,service,cost_usd'];
  for (let index = 0; index < 14; index++) {
    const date = new Date(Date.UTC(2026, 0, index + 1)).toISOString().slice(0, 10);
    lines.push(`${date},AWS,"EC,""2""",10`);
  }
  const rows = parseFinOpsCSV(lines.join('\n'));
  assert.equal(rows[0].items[0].s, 'EC,"2"');
});

test('spike detection remains a review-only lead', () => {
  const rows = parseFinOpsCSV(consecutiveCSV(14)).map((row, index) =>
    ({...row, a: index === 13 ? [100, 10, 10] : [10, 10, 10]}));
  const flags = detectFinOpsSpikes(rows);
  assert.ok(flags.length > 0);
  assert.equal(flags[0].p, 'AWS');
});
