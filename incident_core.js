'use strict';

function validIncidentWindow(window) {
  return Array.isArray(window) &&
    window.length === 3 &&
    window.every(value => Number.isInteger(value) && value >= 0) &&
    window[0] <= 2000 &&
    window[1] <= window[0] &&
    window[2] <= 2500;
}

function incidentStatus(window) {
  if (!validIncidentWindow(window) || window[0] < 100) return -1;
  return window[1] * 100 >= 2 * window[0] || window[2] >= 750 ? 1 : 0;
}

function incidentDecision(previous, latest) {
  const previousStatus = incidentStatus(previous);
  const latestStatus = incidentStatus(latest);
  return latestStatus < 0 || (!latestStatus && previousStatus < 0) ? 0 :
    !latestStatus ? 1 : previousStatus === 1 ? 3 : 2;
}

function advanceIncidentWindow(history, current, pending) {
  if (!validIncidentWindow(current)) {
    return {history, pending, changed: false, confirmed: false};
  }
  const nextHistory = [...history];
  const last = nextHistory.at(-1);
  if (JSON.stringify(last) !== JSON.stringify(current)) {
    nextHistory.push(current);
    return {history: nextHistory.slice(-6), pending: true, changed: true, confirmed: false};
  }
  if (pending) {
    nextHistory.push(current);
    return {history: nextHistory.slice(-6), pending: false, changed: true, confirmed: true};
  }
  return {history: nextHistory.slice(-6), pending: false, changed: false, confirmed: false};
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    validIncidentWindow,
    incidentStatus,
    incidentDecision,
    advanceIncidentWindow,
  };
}
if (typeof window !== 'undefined') {
  window.IncidentCore = {
    validIncidentWindow,
    incidentStatus,
    incidentDecision,
    advanceIncidentWindow,
  };
}
