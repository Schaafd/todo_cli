/* Search the same index from both https: and an unzipped file: guide. */
const guideSearch = (() => {
  const normalize = value => value.toLowerCase().normalize('NFKD').replace(/\p{M}/gu, '')
    .replace(/[’']/g, '').replace(/\s+/g, ' ').trim();
  const popular = ['start', 'capture', 'icloud', 'reminders', 'commands', 'music'];
  const ignored = new Set('a an how do i my the can to in for on is what with and of where'.split(' '));
  const synonyms = {
    backups: 'backup', billing: 'subscription', price: 'plans', pricing: 'plans', subscriptions: 'subscription',
    notifications: 'alert', alarm: 'alert', alarms: 'alert', chimes: 'chime',
    wallpaper: 'background', wallpapers: 'background', animation: 'motion',
    login: 'profile', logins: 'profile', cloud: 'icloud', 'to-do': 'task', tui: 'terminal',
    cli: 'mac', hotkeys: 'keyboard', '7': 'seven', 'seven': '7', settings: 'preferences'
  };
  // Terms a user may try before knowing the exact name on a screen.
  const keywords = {
    'install.html#install-from-the-app-store': ['app store', 'install task zen', 'get task zen', 'download task zen', 'iphone install', 'ipad install'],
    'install.html#install-with-testflight': ['testflight invitation', 'beta invitation', 'install beta'],
    'install.html#update-in-place': ['update task zen', 'update the app', 'update app'],
    'start.html': ['get started', 'quick start', 'first task', 'new task', 'tutorial'],
    'lists.html#find-the-controls': ['buttons', 'screen tour', 'icons', 'navigation', 'where to tap', 'toolbar'],
    'start.html#start-from-a-mac-keyboard': ['local only', 'offline on mac', 'no icloud', 'start in shell'],
    'icloud.html#when-folder-sync-is-paused': ['paused sync', 'folder sync paused', 'expired sync', 'restore sync'],
    'plus.html#free-terminal-commands': ['terminal price', 'terminal subscription', 'free cli', 'terminal cost', 'is todo-zen free', 'free terminal commands'],
    'plus.html#compare-features': ['what is free', 'paid features', 'is sync free', 'free tier', 'compare plans'],
    'start.html#choose-how-to-start': ['welcome', 'onboarding', 'replay welcome', 'skip tour'],
    'effects.html#try-it-here': ['preview sound', 'ash wash', 'tv blink', 'frost', 'freeze', 'embers', 'hear sounds'],
    'effects.html#set-it-up-in-task-zen': ['task effects', 'delete animation', 'blocked sound', 'task animation', 'completion animation', 'change chime'],
    'effects.html#keep-it-quiet': ['silent mode', 'task sounds', 'turn off chime'],
    'lists.html#move-the-list-to-the-right-or-left': ['swap sides', 'list side', 'left handed', 'right hand', 'move list to right', 'split view'],
    'widgets.html#hold-the-app-icon': ['hold app icon', 'long press', 'home screen menu', 'app icon', 'icon shortcuts'],
    'capture.html#write-a-deadline-in-plain-english': ['natural language', 'parse dates', 'due date'],
    'settings.html': ['settings', 'preferences', 'accessibility'],
    'capture.html#turn-a-note-into-tasks': ['bulk add', 'batch tasks', 'multiple tasks'],
    'organize.html#move-cards-on-a-board': ['kanban', 'drag and drop', 'board view', 'show board', 'switch to board', 'list view'],
    'organize.html#put-tasks-in-order': ['sort by manual', 'manual sort', 'reorder tasks'],
    'lists.html#sort-filter-or-select-several': ['view menu', 'view options', 'where is sort', 'sort tasks', 'select tasks', 'filter tasks'],
    'capture.html#open-the-full-editor': ['full editor', 'additional notes', 'hold plus', 'edit task', 'task fields', 'tags people estimate'],
    'settings.html#completion-feedback': ['check off', 'checkmark', 'strike through', 'haptics'],
    'settings.html#choose-a-home-list': ['apple login', 'sign in', 'account'],
    'scenes.html#set-a-scene-for-one-list': ['change background', 'wallpaper', 'per list', 'change scene'],
    'scenes.html#preview-a-portal': ['switch lists', 'animations', 'ripple speed'],
    'music.html#save-your-own-songs': ['spotify', 'apple music', 'playlist', 'my songs'],
    'reminders.html': ['reminders', 'reminders sync', 'apple reminders'],
    'reminders.html#test-both-directions': ['verify sync', 'two way sync', 'test sync'],
    'support.html#theres-no-music-or-chime': ['no sound', 'no audio', 'cant hear', 'sound not working', 'silent'],
    'support.html#an-alert-didnt-sound': ['no notification', 'missed alert', 'no reminder'],
    'support.html#changes-havent-arrived': ['sync problems', 'not syncing', 'sync not working', 'wrong project'],
    'support.html#i-cant-find-a-task': ['missing task', 'lost task', 'task disappeared'],
    'plus.html#plans-and-the-seven-day-trial': ['7 day trial', 'price', 'cost', 'pro', 'free trial'],
    'plus.html#restore-a-purchase': ['restore purchases', 'restore subscription', 'restore plus', 'bought on iphone', 'restore a purchase', 'missing purchase'],
    'plus.html#if-checkout-is-paused': ['checkout is paused', 'checkout paused', 'stuck restoring', 'app store hasnt answered', 'cant verify purchases', 'restore stuck', 'waiting for apple', 'still checking with apple', 'apple couldnt finish the account check', 'couldnt verify all your purchases'],
    'plus.html#purchases-in-testflight': ['testflight purchases', 'sandbox purchases', 'test subscription'],
    'plus.html#manage-or-cancel': ['cancel subscription', 'refund', 'unsubscribe'],
    'focus.html#start-pause-and-return': ['start timer', 'pomodoro', 'pause timer'],
    'siri.html': ['siri'],
    'siri.html#ask-siri': ['siri shortcuts', 'siri task status', 'check task status', 'siri commands', 'mark a task as done', 'add a task to task zen'],
    'siri.html#see-and-change-tasks-in-siri': ['siri widget', 'live task update', 'interactive snippet', 'siri card', 'pin in siri', 'siri buttons'],
    'siri.html#turn-15-spare-minutes-into-a-focus-session': ['15 minutes', 'focus shortcut', 'find tasks that fit', 'manage focus'],
    'siri.html#build-your-own-workflow': ['task automations', 'shortcuts actions', 'automation', 'reschedule shortcut'],
    'siri.html#find-tasks-in-spotlight': ['spotlight', 'spotlight index', 'rebuild search index'],
    'siri.html#if-siri-cant-finish': ['siri not working', 'shortcut not working'],
    'siri.html#use-the-terminal': ['todo brief', 'brief json'],
    'widgets.html#add-a-widget': ['home screen', 'add a widget', 'home screen widgets'],
    'widgets.html#show-titles-or-keep-them-private': ['show titles', 'hide titles', 'widget privacy'],
    'widgets.html#put-a-favorite-one-tap-away': ['launchpad', 'quick action', 'favorite widget', 'widget actions'],
    'widgets.html#set-up-the-action-button': ['action button', 'pomodoro shortcut', 'action button shortcut'],
    'widgets.html#speak-a-task-or-a-timer': ['speak', 'voice capture', 'microphone', 'speak a task', 'hands free', 'on device dictation'],
    'widgets.html#use-the-lock-screen-and-control-center': ['lock screen', 'control center', 'lock screen widgets'],
    'planning.html#try-the-daytrip-demo': ['demo', 'daytrip demo', 'beta demo', 'planning demo', 'sample video'],
    'planning.html#reschedule-all-overdue-tasks': ['reschedule overdue', 'reschedule all', 'move overdue', 'catch up', 'past due'],
    'planning.html#find-a-day-for-one-task': ['reschedule', 'suggest a day', 'find a day', 'schedule task'],
    'planning.html#how-suggestions-work': ['daily limits', 'daily capacity', 'overbooked', 'workload'],
    'planning.html#add-a-task-to-apple-calendar': ['apple calendar', 'calendar', 'calendar event', 'time blocking'],
    'writing.html#format-a-title-or-description': ['format title', 'rich text', 'bold', 'highlight', 'italics', 'underline'],
    'writing.html#insert-a-rich-link': ['rich link', 'link preview', 'embed video', 'video link', 'load video'],
    'writing.html#add-a-photo-or-video': ['add photo', 'attachment', 'attach image', 'insert video', 'add video'],
    'scenes.html#hear-the-three-packs': ['sample packs', 'listen to packs', 'pack previews'],
    'scenes.html#use-a-scene-and-sound-pack': ['packs', 'restore packs', 'sound packs', 'kyoto', 'alpine', 'cosmic'],
    'widgets.html#add-a-widget-on-mac': ['mac widgets', 'mac widget', 'desktop widgets', 'desktop widget', 'widgets on mac', 'notification center'],
    'icloud.html#reopen-a-folder-on-mac': ['mac folder permission', 'folder access expired', 'mac folder access', 'reopen folder', 'reconnect folder'],
    'icloud.html#connect-a-mac': ['mac sync', 'sync mac', 'mac icloud', 'connect a mac', 'sync mac app', 'connect mac folder'],
    'mac.html#pick-a-starting-point': ['mac install', 'mac setup', 'mac options'],
    'mac.html#try-the-mac-app': ['mac app', 'install mac app', 'install task zen on mac', 'install task zen mac', 'mac testflight', 'testflight mac', 'native mac', 'mac beta'],
    'mac.html#install-or-update': ['install cli', 'terminal setup', 'mac terminal commands', 'install mac cli'],
    'keyboard.html#on-the-mac-dashboard': ['mac board keys', 'mac dashboard keys', 'terminal dashboard shortcuts'],
    'files.html#download-an-example': ['sample files', 'file formats', 'practice files']
  };
  function prepare(rows) {
    const index = rows.map(([href, title, group, text]) => ({
      href, title, group, text, heading: normalize(title), parent: normalize(group),
      body: normalize(text), tags: keywords[href] || []
    }));
    return function matches(query) {
      if (!query) return popular.map(slug => index.find(x => x.href === slug + '.html')).filter(Boolean);
      const terms = query.split(' ').filter(word => !ignored.has(word));
      if (!terms.length) terms.push(query);
      const phrase = terms.join(' ');
      const alternatives = terms.map(word => {
        const choices = [word];
        if (word.length > 4 && word.endsWith('s')) choices.push(word.slice(0, -1));
        if (Object.hasOwn(synonyms, word)) choices.push(synonyms[word]);
        return choices;
      });
      return index.map(item => {
        const exact = item.tags.some(tag => query === tag || phrase === tag);
        const alias = exact || item.tags.some(tag => query.endsWith(' ' + tag));
        let score = exact ? 190 : alias ? 180 : item.heading === query ? 200 :
          item.heading.includes(query) ? 72 : item.body.includes(query) ? 12 : 0;
        if (!alias) {
          for (const choices of alternatives) {
            const points = Math.max(...choices.map(word =>
              item.heading.includes(word) ? 26 : item.tags.some(tag => tag.includes(word)) ? 16 :
              item.parent.includes(word) ? 12 : item.body.includes(word) ? 4 : 0));
            if (!points) return null;
            score += points;
          }
        }
        if (!item.href.includes('#')) score += 3;
        return { item, score };
      }).filter(Boolean).sort((a, b) => b.score - a.score).map(x => x.item);
    };
  }
  return { normalize, prepare, keywords };
})();
if (typeof module !== 'undefined') module.exports = guideSearch;
