'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {
  validIncidentWindow,
  incidentStatus,
  incidentDecision,
  advanceIncidentWindow,
} = require('./incident_core');

test('rejects malformed and non-finite incident windows', () => {
  assert.equal(validIncidentWindow([100, 2, 750]), true);
  assert.equal(validIncidentWindow([100, 101, 750]), false);
  assert.equal(validIncidentWindow([100, 2, Infinity]), false);
  assert.equal(validIncidentWindow([100.5, 2, 750]), false);
  assert.equal(validIncidentWindow([100, true, 750]), false);
});

test('first advance records telemetry without false consecutive breach', () => {
  const first = advanceIncidentWindow([[250, 1, 310]], [250, 2, 900], false);
  assert.equal(first.pending, true);
  assert.equal(first.history.length, 2);
  assert.equal(first.confirmed, false);
  assert.equal(incidentDecision(first.history.at(-1), first.history.at(-1)), 3);
});

test('explicit unchanged confirmation is a distinct second window', () => {
  const first = advanceIncidentWindow([[250, 1, 310]], [250, 2, 900], false);
  const confirmed = advanceIncidentWindow(first.history, [250, 2, 900], first.pending);
  assert.equal(confirmed.pending, false);
  assert.equal(confirmed.confirmed, true);
  assert.equal(confirmed.history.length, 3);
  assert.equal(incidentDecision(confirmed.history.at(-2), confirmed.history.at(-1)), 3);
});

test('changing metrics resolves pending state and preserves actual consecutive breaches', () => {
  const first = advanceIncidentWindow([[250, 1, 310]], [250, 2, 900], false);
  const changed = advanceIncidentWindow(first.history, [500, 24, 810], first.pending);
  assert.equal(changed.pending, true);
  assert.equal(changed.confirmed, false);
  assert.equal(incidentStatus([500, 24, 810]), 1);
  assert.equal(incidentDecision([250, 2, 900], [500, 24, 810]), 3);
});
