"use strict";

export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

export function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

export function formatNumber(value, digits = 2) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return "—";
  return Number(value).toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function formatInteger(value) {
  const number = Number(value);
  return Number.isFinite(number) ? Math.round(number).toLocaleString() : "—";
}

export function formatDate(value, options = {}) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat(undefined, options).format(date);
}

export function humanize(value) {
  return String(value ?? "").replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export async function fetchJSON(url, options = {}) {
  const headers = new Headers(options.headers || {});
  headers.set("Accept", "application/json");
  const response = await fetch(url, {...options, headers});
  if (!response.ok) {
    let detail = "Request failed (" + response.status + ")";
    try {
      const payload = await response.json();
      if (typeof payload.detail === "string") detail = payload.detail;
      else if (payload.detail) detail = JSON.stringify(payload.detail);
    } catch {
      // Keep the status-based message when the response is not JSON.
    }
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }
  if (response.status === 204) return null;
  return response.json();
}

export function showToast(message, kind = "info", duration = 3600) {
  const region = $("#toast-region");
  if (!region) return;
  const toast = document.createElement("div");
  toast.className = "toast " + (kind === "error" ? "error" : kind === "success" ? "success" : "");
  toast.setAttribute("role", kind === "error" ? "alert" : "status");
  toast.textContent = String(message);
  region.append(toast);
  window.setTimeout(() => {
    toast.classList.add("toast-leave");
    window.setTimeout(() => toast.remove(), 220);
  }, duration);
}

export function animateMetric(element, target, digits = 0) {
  if (!element) return;
  const number = Number(target);
  if (!Number.isFinite(number)) {
    element.textContent = "—";
    return;
  }
  const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  if (reduced || !Number.isFinite(number) || number === 0) {
    element.textContent = number.toLocaleString(undefined, {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
    return;
  }
  const start = performance.now();
  const duration = 620;
  const previous = Number(element.dataset.value || 0);
  const difference = number - previous;
  element.dataset.value = String(number);
  const tick = (now) => {
    const progress = Math.min(1, (now - start) / duration);
    const eased = 1 - Math.pow(1 - progress, 3);
    element.textContent = (previous + difference * eased).toLocaleString(undefined, {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
    if (progress < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

export function applyTheme(theme) {
  const selected = theme === "light" ? "light" : "dark";
  document.documentElement.dataset.theme = selected;
  const icon = $("#theme-icon");
  const button = $("#theme-toggle");
  if (icon) icon.textContent = selected === "dark" ? "☼" : "◐";
  if (button) {
    button.setAttribute("aria-label", selected === "dark" ? "Switch to light theme" : "Switch to dark theme");
    button.title = selected === "dark" ? "Switch to light theme" : "Switch to dark theme";
  }
  try {
    localStorage.setItem("eon-theme", selected);
  } catch {
    // Theme still works for this page when storage is unavailable.
  }
}

export function initializeTheme() {
  let saved = "dark";
  try {
    saved = localStorage.getItem("eon-theme") || "dark";
  } catch {
    saved = "dark";
  }
  applyTheme(saved);
}
