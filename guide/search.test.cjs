const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {normalize, prepare, keywords} = require('./static/rank.js');

const raw = fs.readFileSync(path.join(__dirname, '../dist/task-zen-guide/assets/search.js'), 'utf8');
const index = JSON.parse(raw.replace(/^window\.guideIndex=/, '').replace(/;\s*$/, ''));
const search = prepare(index);

test('all suggestions and keyword destinations exist', () => {
  const hrefs = new Set(index.map(row => row[0]));
  for (const href of Object.keys(keywords)) assert.ok(hrefs.has(href), href);
  assert.equal(search('').length, 6);
  assert.equal(search('not-a-real-destination').length, 0);
});

test('real questions go to the actionable answer first', () => {
  for (const [phrase, href] of Object.entries({
    'install Task Zen': 'install.html#install-from-the-app-store',
    'App Store': 'install.html#install-from-the-app-store',
    'TestFlight invitation': 'install.html#install-with-testflight',
    'update Task Zen': 'install.html#update-in-place',
    'How do I change background': 'scenes.html#set-a-scene-for-one-list',
    'Siri widget': 'siri.html#see-and-change-tasks-in-siri',
    'live task update': 'siri.html#see-and-change-tasks-in-siri',
    'check task status': 'siri.html#ask-siri',
    'Siri not working': 'siri.html#if-siri-cant-finish',
    'find tasks that fit': 'siri.html#turn-15-spare-minutes-into-a-focus-session',
    'todo brief': 'siri.html#use-the-terminal',
    'What do the buttons do': 'lists.html#find-the-controls',
    'View menu': 'lists.html#sort-filter-or-select-several',
    'where is sort': 'lists.html#sort-filter-or-select-several',
    'sort by manual': 'organize.html#put-tasks-in-order',
    'board view': 'organize.html#move-cards-on-a-board',
    'full editor': 'capture.html#open-the-full-editor',
    'additional notes': 'capture.html#open-the-full-editor',
    'hold plus': 'capture.html#open-the-full-editor',
    'ash wash': 'effects.html#try-it-here',
    'what is free': 'plus.html#compare-features',
    'folder sync paused': 'icloud.html#when-folder-sync-is-paused',
    'is todo-zen free': 'plus.html#free-terminal-commands',
    'terminal price': 'plus.html#free-terminal-commands',
    'offline on mac': 'start.html#start-from-a-mac-keyboard',
    'install mac app': 'mac.html#try-the-mac-app',
    'sync Mac app': 'icloud.html#connect-a-mac',
    'desktop widgets': 'widgets.html#add-a-widget-on-mac',
    'Mac widgets': 'widgets.html#add-a-widget-on-mac',
    'Mac folder permission': 'icloud.html#reopen-a-folder-on-mac',
    'Mac TestFlight': 'mac.html#try-the-mac-app',
    'install Task Zen on Mac': 'mac.html#try-the-mac-app',
    'mac install': 'mac.html#pick-a-starting-point',
    'install cli': 'mac.html#install-or-update',
    'Mac Terminal commands': 'mac.html#install-or-update',
    'mac board keys': 'keyboard.html#on-the-mac-dashboard',
    'task effects': 'effects.html#set-it-up-in-task-zen',
    'change chime': 'effects.html#set-it-up-in-task-zen',
    'turn off chime': 'effects.html#keep-it-quiet',
    'swap sides': 'lists.html#move-the-list-to-the-right-or-left',
    'move list to right': 'lists.html#move-the-list-to-the-right-or-left',
    'long press': 'widgets.html#hold-the-app-icon',
    'microphone': 'widgets.html#speak-a-task-or-a-timer',
    'onboarding': 'start.html#choose-how-to-start',
    'no sound': 'support.html#theres-no-music-or-chime',
    '7 day trial': 'plus.html#plans-and-the-seven-day-trial',
    'Spotify': 'music.html#save-your-own-songs',
    'Apple Reminders': 'reminders.html',
    'iCloud sync': 'icloud.html',
    'backup': 'recovery.html',
    '  IMPORT   csv  ': 'files.html#try-a-practice-import',
    'sync conflict': 'icloud.html#resolve-a-conflict',
    'kanban': 'organize.html#move-cards-on-a-board',
    '--remind': 'commands.html#set-dates-and-alerts',
    'siri': 'siri.html',
    'Quick action': 'widgets.html#put-a-favorite-one-tap-away',
    'Launchpad': 'widgets.html#put-a-favorite-one-tap-away',
    'Action button': 'widgets.html#set-up-the-action-button',
    'voice capture': 'widgets.html#speak-a-task-or-a-timer',
    'Lock Screen widgets': 'widgets.html#use-the-lock-screen-and-control-center',
    'show titles': 'widgets.html#show-titles-or-keep-them-private',
    'Home Screen widgets': 'widgets.html#add-a-widget',
    'settings': 'settings.html',
    'How do I reschedule all': 'planning.html#reschedule-all-overdue-tasks',
    'reschedule': 'planning.html#find-a-day-for-one-task',
    'Daytrip demo': 'planning.html#try-the-daytrip-demo',
    'Daily limits': 'planning.html#how-suggestions-work',
    'Apple Calendar': 'planning.html#add-a-task-to-apple-calendar',
    'rich text': 'writing.html#format-a-title-or-description',
    'How do I embed video': 'writing.html#insert-a-rich-link',
    'add photo': 'writing.html#add-a-photo-or-video',
    'Pack previews': 'scenes.html#hear-the-three-packs',
    'Restore packs': 'scenes.html#use-a-scene-and-sound-pack',
    'Restore Purchases': 'plus.html#restore-a-purchase',
    'restore subscription': 'plus.html#restore-a-purchase',
    'bought on iPhone': 'plus.html#restore-a-purchase',
    'checkout is paused': 'plus.html#if-checkout-is-paused',
    'Waiting for Apple': 'plus.html#if-checkout-is-paused',
    'Still checking with Apple': 'plus.html#if-checkout-is-paused',
    'Apple couldn’t finish the account check': 'plus.html#if-checkout-is-paused',
    'stuck restoring': 'plus.html#if-checkout-is-paused',
    'App Store hasn’t answered': 'plus.html#if-checkout-is-paused',
    'TestFlight purchases': 'plus.html#purchases-in-testflight',
  })) assert.equal(search(normalize(phrase))[0]?.href, href, phrase);
});

test('accented names and symbols work without sending a request', () => {
  assert.deepEqual(search(normalize('Gymnopédie')), search('gymnopedie'));
  assert.ok(search('gymnopedie').some(item => item.href.startsWith('music.html#')));
  assert.ok(search('⌘k').some(item => item.href.startsWith('keyboard.html#')));
  assert.ok(search('#studio').some(item => item.href.startsWith('capture.html#')));
  assert.equal(search('<img src=x onerror=alert(0)>').length, 0);
});

test('store downloads and invited testing have separate instructions', () => {
  const text = new Map(index.map(([href, , , body]) => [href, body]));
  const store = text.get('install.html#install-from-the-app-store');
  assert.match(store, /Task Zen – Calm To-Do Lists/);
  assert.match(store, /U\.S\./);
  assert.match(store, /Continue for free/i);
  assert.match(text.get('install.html#install-with-testflight'), /invitation/i);
  assert.match(text.get('install.html#update-in-place'), /App Store.*Update/);
});

test('recovery covers both shops, waiting and sandbox purchases', () => {
  const text = new Map(index.map(([href, , , body]) => [href, body]));
  const restore = text.get('plus.html#restore-a-purchase');
  assert.match(restore, /Scene & sound packs/i);
  assert.match(restore, /Restore Purchases/i);
  assert.match(restore, /Apple Account/i);
  assert.match(restore, /Plus.*packs/i);
  assert.match(restore, /expire[ds].+still works/i);
  const paused = text.get('plus.html#if-checkout-is-paused');
  assert.match(paused, /sign-in prompt/i);
  assert.match(paused, /leave Task Zen running/i);
  assert.match(paused, /automatically when Apple replies/i);
  assert.match(paused, /if Task Zen asks you to (?:try again|retry)/i);
  assert.match(text.get('plus.html#if-checkout-is-paused'), /avoid buying|do not buy/i);
  assert.match(text.get('plus.html#purchases-in-testflight'), /sandbox/i);
  assert.match(text.get('scenes.html#use-a-scene-and-sound-pack'), /restore/i);
  assert.doesNotMatch(index.map(row => row[3]).join(' '), /creates no purchase to restore/i);
});

test('Mac shell help keeps free commands separate from Apple app purchases', () => {
  const text = new Map(index.map(([href, , , body]) => [href, body]));
  for (const href of ['keyboard.html#on-the-mac-dashboard', 'activity.html#from-the-mac-terminal']) {
    const body = text.get(href);
    assert.match(body, /\bfree\b/i, href);
    assert.doesNotMatch(body, /(?:with|requires?|needs?) (?:task zen )?plus\b|\bplus folder\b/i, href);
  }
  assert.match(text.get('keyboard.html#on-the-mac-dashboard'), /board columns/i);
  assert.match(text.get('keyboard.html#on-the-mac-dashboard'), /week ahead/i);
  assert.match(text.get('plus.html#free-terminal-commands'), /(\btodo-zen\b.*free|free.*\btodo-zen\b)/i);
  assert.match(text.get('plus.html#compare-features'), /iCloud/i);
});

test('first steps include a Mac app path without the shell', () => {
  const text = new Map(index.map(([href, , , body]) => [href, body]));
  assert.match(text.get('install.html'), /macOS 14/);
  assert.match(text.get('start.html#choose-how-to-start'), /Mac app/);
  const home = fs.readFileSync(path.join(__dirname, '../dist/task-zen-guide/start.html'), 'utf8');
  assert.match(home, /href="mac\.html#try-the-mac-app"/);
  assert.match(home, /data-walk="desktop"/);
});
