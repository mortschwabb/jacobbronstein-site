// "Website > Publish site" menu for the sheet "Jacob Bronstein Work Site Content".
// Paste into the sheet's Extensions > Apps Script editor.
// Replace the placeholder below with the Deploy Hook URL from Cloudflare
// (Worker "jacobbronstein" > Settings > Builds > Deploy Hooks).
// Keep this URL private: anyone who has it can start a rebuild.

const DEPLOY_HOOK_URL = 'PASTE_DEPLOY_HOOK_URL_HERE';

function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu('Website')
    .addItem('Publish site', 'publishSite')
    .addToUi();
}

function publishSite() {
  const ui = SpreadsheetApp.getUi();
  const res = UrlFetchApp.fetch(DEPLOY_HOOK_URL, { method: 'post', muteHttpExceptions: true });
  if (res.getResponseCode() >= 200 && res.getResponseCode() < 300) {
    ui.alert('Publishing started. Your changes will be live in about two minutes.');
  } else {
    ui.alert('Publishing did not start (' + res.getResponseCode() + '). ' + res.getContentText().slice(0, 300));
  }
}
