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
    'How do I change background': 'scenes.html#set-a-scene-for-one-list',
    'What do the buttons do': 'lists.html#find-the-controls',
    'ash wash': 'effects.html#try-it-here',
    'what is free': 'plus.html#compare-features',
    'folder sync paused': 'icloud.html#when-folder-sync-is-paused',
    'is todo-zen free': 'plus.html#free-terminal-commands',
    'terminal price': 'plus.html#free-terminal-commands',
    'offline on mac': 'start.html#start-from-a-mac-keyboard',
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
  })) assert.equal(search(normalize(phrase))[0]?.href, href, phrase);
});

test('accented names and symbols work without sending a request', () => {
  assert.deepEqual(search(normalize('Gymnopédie')), search('gymnopedie'));
  assert.ok(search('gymnopedie').some(item => item.href.startsWith('music.html#')));
  assert.ok(search('⌘k').some(item => item.href.startsWith('keyboard.html#')));
  assert.ok(search('#studio').some(item => item.href.startsWith('capture.html#')));
  assert.equal(search('<img src=x onerror=alert(0)>').length, 0);
});
