# mneva browser extension: privacy policy

Last updated: 2026-12-20. Applies to the mneva extension for Chrome and Microsoft Edge, version 0.4.0 and later; the account settings section applies from 0.5.0, the profile saved in the browser from 0.6.0.

## What the extension does

The extension has one purpose: keep your AI profile in sync across AI chat sites. When you start a new chat on ChatGPT (chatgpt.com), Claude (claude.ai), Gemini (gemini.google.com), Grok (grok.com), DeepSeek (chat.deepseek.com), Doubao (www.doubao.com) or Kimi (www.kimi.com, www.kimi.ai), it puts your mneva profile into the message box, so the AI knows who you are from the first message. You can also insert the profile into any focused text field with Alt+Shift+M.

## Where your profile comes from

If the mneva program is installed, your profile is a set of Markdown files on your own computer, written and kept by that program. The extension reads it from the program through the browser's native messaging, which only works with a program installed on the same computer.

Without the program (from version 0.6.0), you write the profile on a page inside the extension. It is kept in `chrome.storage.local` in this browser on this computer, is never synced or uploaded, and is deleted when you remove the extension. "Export as Markdown" saves a copy as a file on your computer. If you install the mneva program later, the program's profile is used as soon as it has something in it, and the popup offers to save the browser profile as the program's Markdown files; it is handed only to the program on the same computer, and only when you click.

There is no mneva server and no mneva account. The extension makes no network requests of its own.

## What leaves your computer

- **The profile text you send.** Once the profile is in the message box, it is part of your message. If you send that message, the AI site receives it like anything else you type, under that site's own privacy policy. You can edit or delete the text before sending.
- **Your per-site on/off switches.** The popup lets you turn the extension off for each site. These switches are stored with `chrome.storage.sync`, so if browser sync is on, your browser vendor syncs them between your own browsers. They contain only site names and on/off values.

Nothing else leaves your computer. A profile you write in the extension stays in `chrome.storage.local` and is never synced. The popup also shows, for each site, when the profile was last placed there or that the chat box was not found; that note stays in `chrome.storage.local` on this computer and is never synced. The extension does not collect, sell, or share any data, does not track browsing, and contains no analytics or ads.

## What the extension reads on the AI sites

On the eight sites above, the extension checks the page address to tell whether you are starting a new chat, finds the chat input box, and checks that it is empty before placing your profile in it. It does not read, record or send your conversations.

## Account settings (from version 0.5.0)

Only when you click ChatGPT or Claude under "Account settings" in the popup: for ChatGPT, the extension opens chatgpt.com's personalization page, reads the "More about you" field, asks the mneva program on your computer for the field's new text, and fills it in. It changes only the part between mneva's own start and end lines and keeps the rest of your text. It never clicks Save: nothing changes on your account until you do. For Claude, and whenever the ChatGPT field cannot be found, it copies the profile to your clipboard and opens the site's settings page so you can paste it yourself. The field's text goes only to the mneva program on the same computer.

## Permissions and why each is needed

| Permission | Why |
|---|---|
| `nativeMessaging` | Read your profile from the mneva program on your computer. |
| `storage` | Keep the profile you write in the extension, remember your per-site on/off switches and the last result on each site, and avoid repeated reloads after an update. |
| `scripting`, `activeTab` | Insert the profile into the focused text field when you press Alt+Shift+M, and start working in AI tabs that were already open when the extension was installed. |
| Access to the eight AI site addresses | Find the chat input box on those sites only. |

## The profile page

If the mneva program is not installed yet, the extension opens its profile page, which is part of the extension itself, so nothing is loaded from the network. Its links go to mneva.org only when you click them. mneva.org counts page visits with Cloudflare Web Analytics, which sets no cookies; the mneva program and this extension send nothing to it.

## Limited Use

The use of information received from these permissions adheres to the Chrome Web Store User Data Policy, including the Limited Use requirements.

## Changes

If a future version reads more than described here (for example, recording your chats to update your profile), it will ask for your consent first and this page will be updated before that version is released.

## Contact

Open an issue at https://github.com/mneva-ai/mneva/issues.
