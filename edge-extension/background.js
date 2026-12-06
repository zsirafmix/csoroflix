"use strict";

var WEBAPP_URL = "https://zsirafmix.github.io/csoroflix/webos-app/index.html";

chrome.runtime.onInstalled.addListener(function () {
  chrome.storage.local.get({ adBlockEnabled: true }, function (items) {
    var enabled = items.adBlockEnabled !== false;
    chrome.declarativeNetRequest.updateEnabledRulesets({
      enableRulesetIds: enabled ? ["csoroflix_adblock"] : [],
      disableRulesetIds: enabled ? [] : ["csoroflix_adblock"]
    }).catch(function () {});
  });

  try {
    chrome.contextMenus.removeAll(function () {
      chrome.contextMenus.create({
        id: "csoroflix_search_selection",
        title: "Keresés CSOROFLIX-ben: \"%s\"",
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
    });
  } catch (e) {}
});

chrome.contextMenus.onClicked.addListener(function (info, tab) {
  if (info.menuItemId === "csoroflix_search_selection" && info.selectionText) {
    chrome.tabs.create({
      url: WEBAPP_URL + "?search=" + encodeURIComponent(info.selectionText.trim())
    });
  } else if (info.menuItemId === "csoroflix_open_link" && info.linkUrl) {
    chrome.tabs.create({
      url: WEBAPP_URL + "?addurl=" + encodeURIComponent(info.linkUrl)
    });
  } else if (info.menuItemId === "csoroflix_open_sidepanel" && tab && tab.windowId && chrome.sidePanel) {
    try {
      chrome.sidePanel.open({ windowId: tab.windowId });
    } catch (e) {}
  }
});
