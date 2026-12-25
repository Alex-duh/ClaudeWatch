// Background service worker — only responsible for the poll schedule.
// Data is sent directly from content.js via fetch (Flask has CORS headers).

const ALARM_NAME = "claude-usage-poll";
const INTERVAL_MINUTES = 3;
const SETTINGS_URL = "https://claude.ai/settings/usage";

// Tabs we opened ourselves; closed when content.js sends "scrape-done".
const _autoCloseTabs = new Set();

chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create(ALARM_NAME, { periodInMinutes: INTERVAL_MINUTES });
  console.log("[ClaudeTracker] Installed. Polling every", INTERVAL_MINUTES, "minutes.");
});

// content.js signals us when scraping is complete so we can close the tab.
chrome.runtime.onMessage.addListener((msg, sender) => {
  const tabId = sender.tab?.id;
  if (msg.type === "scrape-done" && _autoCloseTabs.has(tabId)) {
    console.log("[ClaudeTracker] Scrape done — closing background tab", tabId);
    _autoCloseTabs.delete(tabId);
    setTimeout(() => chrome.tabs.remove(tabId).catch(() => {}), 500);
  }
});

chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm.name !== ALARM_NAME) return;
  console.log("[ClaudeTracker] Alarm fired — refreshing settings page.");

  const tabs = await chrome.tabs.query({ url: "https://claude.ai/settings/usage*" });
  if (tabs.length > 0) {
    chrome.tabs.reload(tabs[0].id);
    return;
  }

  // No settings tab open — open one in background, let content.js scrape, then close it.
  console.log("[ClaudeTracker] No settings tab found — opening one briefly.");
  const tab = await chrome.tabs.create({ url: SETTINGS_URL, active: false });
  _autoCloseTabs.add(tab.id);

  // Safety fallback: close after 30s in case content.js never sends scrape-done.
  const tabId = tab.id;
  setTimeout(() => {
    if (_autoCloseTabs.has(tabId)) {
      console.log("[ClaudeTracker] Fallback close for tab", tabId);
      _autoCloseTabs.delete(tabId);
      chrome.tabs.remove(tabId).catch(() => {});
    }
  }, 30000);
});
