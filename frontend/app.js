"use strict";

const byId = (id) => document.getElementById(id);
const numberFormat = new Intl.NumberFormat();
let currentUsername = "";

function parseUsername(value) {
  let username = value.trim();
  if (/^(https?:\/\/|(?:www\.)?github\.com\/)/i.test(username)) {
    const url = new URL(/^https?:\/\//i.test(username) ? username : `https://${username}`);
    if (!["github.com", "www.github.com"].includes(url.hostname.toLowerCase())) {
      throw new Error("Enter a GitHub username or a github.com profile link.");
    }
    username = url.pathname.replace(/^\/+|\/+$/g, "");
  }
  if (!/^[a-z\d](?:[a-z\d]|-(?=[a-z\d])){0,38}$/i.test(username)) {
    throw new Error("Enter a valid GitHub username (up to 39 letters, numbers, or single hyphens).");
  }
  return username.toLowerCase();
}

function setBusy(busy, message = "") {
  document.querySelectorAll("input, button").forEach((element) => {
    element.disabled = busy;
  });
  byId("status").textContent = message;
  document.querySelector("main").setAttribute("aria-busy", String(busy));
}

function showError(error) {
  byId("error").textContent = error.message || "Something went wrong. Please try again.";
  byId("error").hidden = false;
}

async function request(path, method = "GET") {
  const baseUrl = window.PROGRAMMER_PROFILE_CONFIG?.apiBaseUrl?.trim().replace(/\/+$/, "");
  if (!baseUrl) {
    throw new Error("The API is not configured yet. Set apiBaseUrl in frontend/config.js to your API Gateway URL.");
  }

  let response;
  try {
    response = await fetch(`${baseUrl}${path}`, {
      method,
      headers: { Accept: "application/json" },
    });
  } catch {
    throw new Error("Could not reach the API. Check your connection, the API URL, and the API Gateway CORS settings.");
  }

  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error(`The API returned an unreadable response (HTTP ${response.status}).`);
  }
  if (!response.ok) {
    const message = typeof data?.message === "string" ? data.message :
      typeof data?.error === "string" ? data.error : `Request failed (HTTP ${response.status}).`;
    throw new Error(message);
  }
  return data;
}

function normalizeLanguages(languages) {
  if (typeof languages === "string") languages = JSON.parse(languages);
  if (!languages || typeof languages !== "object") {
    throw new Error("The API response is missing the profile's language data.");
  }
  // Support the planned list of {Name, Lines} and the current Python language map.
  const rows = Array.isArray(languages)
    ? languages.map((language) => ({ name: language.name ?? language.Name, lines: Number(language.lines ?? language.Lines) }))
    : Object.entries(languages).map(([name, lines]) => ({ name, lines: Number(lines) }));

  if (rows.some(({ name, lines }) => typeof name !== "string" || !Number.isFinite(lines) || lines < 0)) {
    throw new Error("The API returned invalid language statistics.");
  }
  return rows.sort((a, b) => b.lines - a.lines);
}

function renderProfile(profile, username) {
  const languages = normalizeLanguages(profile.languages);
  const total = languages.reduce((sum, language) => sum + language.lines, 0);
  const rows = languages.map(({ name, lines }) => {
    const row = document.createElement("tr");
    const values = [name, numberFormat.format(lines), `${(total ? lines / total * 100 : 0).toFixed(1)}%`];
    for (const value of values) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }
    return row;
  });
  if (!rows.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 3;
    cell.textContent = "No public language data found.";
    row.append(cell);
    rows.push(row);
  }

  byId("profile-heading").textContent = `Profile: ${username}`;
  byId("languages").replaceChildren(...rows);
  byId("total-lines").textContent = numberFormat.format(total);
  byId("summary").textContent = profile.summary || "No project summary available yet.";
  // The database timestamp is UTC; ISO strings with an explicit timezone also work.
  let timestamp = String(profile.created_at || "").trim().replace(" ", "T");
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?$/.test(timestamp)) timestamp += "Z";
  const updatedAt = new Date(timestamp);
  byId("updated-at").textContent = Number.isNaN(updatedAt.getTime())
    ? "Last updated: unavailable"
    : `Last updated: ${updatedAt.toLocaleString()}`;
  byId("profile").hidden = false;
  byId("compare").hidden = false;
  byId("comparison").hidden = true;
}

function formatScore(score, maximum = 100) {
  if (typeof score !== "number" || !Number.isFinite(score) || score < 0 || score > maximum) {
    throw new Error(`The API must return this score as a number from 0 to ${maximum}.`);
  }
  return maximum === 100 ? `${score.toFixed(1)}%` : `${score.toFixed(1)} / ${maximum}`;
}

function renderComparison(comparison, friend) {
  const overall = formatScore(comparison.overall_score);
  const language = formatScore(comparison.language_score, 50);
  const project = formatScore(comparison.project_score, 50);
  byId("comparison-heading").textContent = `${currentUsername} and ${friend}`;
  byId("overall-score").textContent = overall;
  byId("language-score").textContent = language;
  byId("project-score").textContent = project;
  byId("explanation").textContent = comparison.explanation || "No explanation available.";
  byId("comparison").hidden = false;
}

async function runAction(message, action, successMessage) {
  byId("error").hidden = true;
  setBusy(true, message);
  try {
    await action();
    setBusy(false, successMessage);
  } catch (error) {
    setBusy(false);
    showError(error);
  }
}

byId("profile-form").addEventListener("submit", (event) => {
  event.preventDefault();
  runAction("Loading profile. This can take a few minutes.", async () => {
    const username = parseUsername(byId("username").value);
    const profile = await request(`/profile/${encodeURIComponent(username)}`);
    renderProfile(profile, username);
    currentUsername = username;
  }, "Profile loaded.");
});

byId("refresh-button").addEventListener("click", () => {
  runAction("Refreshing profile from GitHub. This can take a few minutes.", async () => {
    const profile = await request(`/profile/${encodeURIComponent(currentUsername)}`, "POST");
    renderProfile(profile, currentUsername);
  }, "Profile refreshed.");
});

byId("compare-form").addEventListener("submit", (event) => {
  event.preventDefault();
  byId("comparison").hidden = true;
  runAction("Comparing profiles. This can take a few minutes.", async () => {
    const friend = parseUsername(byId("friend").value);
    if (friend === currentUsername) throw new Error("Enter a different GitHub user to compare with.");
    const comparison = await request(`/compare/${encodeURIComponent(currentUsername)}/${encodeURIComponent(friend)}`);
    renderComparison(comparison, friend);
  }, "Comparison loaded.");
});
