// Extension pages may not run inline scripts, so the text is filled in here.
for (const el of document.querySelectorAll("[data-i18n]")) el.textContent = chrome.i18n.getMessage(el.dataset.i18n);
document.documentElement.lang = chrome.i18n.getUILanguage();
if (chrome.i18n.getUILanguage().startsWith("zh")) document.getElementById("help").href = "https://mneva.org/zh/#help";
