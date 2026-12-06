"use strict";

const WEBAPP_URL = "https://zsirafmix.github.io/csoroflix/webos-app/index.html";

async function syncAdBlockRuleset() {
  try {
    const items = await chrome.storage.local.get({ adBlockEnabled: true });
    const enabled = items.adBlockEnabled !== false;
    await chrome.declarativeNetRequest.updateEnabledRulesets({
      enableRulesetIds: enabled ? ["csoroflix_adblock"] : [],
      disableRulesetIds: enabled ? [] : ["csoroflix_adblock"]
    });
  } catch (_e) {}
}

async function registerContextMenus() {
  try {
    await chrome.contextMenus.removeAll();
    chrome.contextMenus.create({
      id: "csoroflix_search_selection",
      title: 'Keresés CSOROFLIX-ben: "%s"',
      contexts: ["selection"]
    });
    chrome.contextMenus.create({
      id: "csoroflix_open_link",
      title: "Videó megnyitása CSOROFLIX-ben",
      contexts: ["link"]
    });
    chrome.contextMenus.create({
      id: "csoroflix_open_sidepanel",
      title: "CSOROFLIX oldalsáv megnyitása",
      contexts: ["action"]
    });
  } catch (_e) {}
}

async function notifyUser(title, message) {
  try {
    await chrome.notifications.create({
      type: "basic",
      iconUrl: chrome.runtime.getURL("icons/icon128.png"),
      title,
      message
    });
  } catch (_e) {}
}

chrome.runtime.onInstalled.addListener(async () => {
  await syncAdBlockRuleset();
  await registerContextMenus();
});

chrome.runtime.onStartup.addListener(async () => {
  await syncAdBlockRuleset();
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId === "csoroflix_search_selection" && info.selectionText) {
    const q = info.selectionText.trim();
    await chrome.tabs.create({ url: `${WEBAPP_URL}?search=${encodeURIComponent(q)}` });
    await notifyUser("CSOROFLIX Keresés", `Keresés elindítva: ${q}`);
  } else if (info.menuItemId === "csoroflix_open_link" && info.linkUrl) {
    await chrome.tabs.create({ url: `${WEBAPP_URL}?addurl=${encodeURIComponent(info.linkUrl)}` });
    await notifyUser("CSOROFLIX Hozzáadás", "A videóhivatkozás megnyitva a lejátszóban.");
  } else if (info.menuItemId === "csoroflix_open_sidepanel" && tab?.windowId && chrome.sidePanel) {
    try {
      await chrome.sidePanel.open({ windowId: tab.windowId });
    } catch (_e) {}
  }
});

chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm?.name === "csoroflix_sleep_timer") {
    await chrome.storage.local.remove("sleepTimerUntil");
    await notifyUser("CSOROFLIX Elalvásidőzítő", "A beállított idő letelt. A lejátszási időzítő leállt.");
  }
});

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (!message || !message.type) return false;

  if (message.type === "setAdBlock") {
    (async () => {
      const enabled = !!message.enabled;
      await chrome.storage.local.set({ adBlockEnabled: enabled });
      await syncAdBlockRuleset();
      sendResponse({ ok: true, enabled });
    })();
    return true;
  }

  if (message.type === "setSleepTimer") {
    (async () => {
      const mins = Number(message.minutes) || 0;
      await chrome.alarms.clear("csoroflix_sleep_timer");
      if (mins > 0) {
        const until = Date.now() + mins * 60000;
        await chrome.storage.local.set({ sleepTimerUntil: until });
        chrome.alarms.create("csoroflix_sleep_timer", { delayInMinutes: mins });
        sendResponse({ ok: true, until });
      } else {
        await chrome.storage.local.remove("sleepTimerUntil");
        sendResponse({ ok: true, until: 0 });
      }
    })();
    return true;
  }

  return false;
});
