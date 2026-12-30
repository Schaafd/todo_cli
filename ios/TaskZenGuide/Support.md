# Task Zen support

Email [schaafd@codingzen.co](mailto:schaafd@codingzen.co) for help with Task Zen on iPhone, iPad, Mac or in Terminal. You can also send privacy questions and feature requests. No GitHub account is required.

[Search the illustrated guide](https://schaafd.github.io/todo_cli/) · [Troubleshooting](https://schaafd.github.io/todo_cli/support.html) · [Privacy](Privacy.md) · [Terms of use](https://www.apple.com/legal/internet-services/itunes/dev/stdeula/)

## Install or update

[Find Task Zen in the U.S. App Store at launch](https://schaafd.github.io/todo_cli/install.html#install-from-the-app-store) or [use an existing TestFlight invitation](https://schaafd.github.io/todo_cli/install.html#install-with-testflight). Update the app in place. Deleting it can erase local tasks. [Restore Purchases](https://schaafd.github.io/todo_cli/plus.html#restore-a-purchase) recovers eligible purchases, while [sync and backups](https://schaafd.github.io/todo_cli/files.html) recover task data.

## Reporting a problem

Include the app version from **… → Settings** or the output of `todo --version`, your device and operating system, what you tried and what happened. A made-up example is enough. Leave out private task files, screenshots of your workspace, account details, receipts and verification codes.

You can also [report a bug publicly on GitHub](https://github.com/Schaafd/todo_cli/issues/new). For a beta, open **TestFlight → Task Zen → Send Beta Feedback**.

## Where did my task go?

Tap the list heading and choose **All tasks**. Clear the search and project filters. Look in **Completed** if you checked it off. Tap its circle to reopen it. In **Today**, open **View** (or the sliders) and turn on **Keep completed in Today** to keep finished work visible until midnight.

**… → Undo** reverses your last edit, including a batch or file import. For a larger recovery, see [Restore a workspace](README.md#recover-a-workspace).

## A reminder or a change hasn’t arrived

1. Check the project and list names in **… → Sync & backup**. A Reminders list paired with Inbox won’t follow a different project. Use one phone to pair a given list.
2. In Files, check that the same iCloud Drive folder is downloaded on each device. Choose the folder **containing** `projects`. Keep the phone online and open Task Zen.
3. Tap **Sync now**. If there is a conflict, review the differences before choosing a version. A local snapshot protects your current tasks. Reinstalling can remove that snapshot.
4. For a missed alert, check the time in the task, then check notification permissions for Task Zen and Reminders. A synced alarm comes from Reminders. Focus modes and scheduled summaries can delay alerts.

[Connect a folder](README.md#share-projects-through-icloud-drive) · [Pair a Reminders list](README.md#sync-with-apple-reminders)

## A widget or the Action Button isn’t working

[Update Task Zen](https://schaafd.github.io/todo_cli/install.html#update-in-place), open Task Zen once and finish any open edit. Check **Settings → Widgets & Action Button**. Turn on **Show titles on widgets** if you want more than counts. Tap **Refresh widgets** if a task appears out of date. After a project rename, hold the widget, tap **Edit Widget** and choose the project again.

Check microphone and Speech Recognition access in the device’s Settings. If on-device speech isn’t available, use the text field or choose **Start a Pomodoro** for a timer without voice. [Action Button setup](https://schaafd.github.io/todo_cli/widgets.html#set-up-the-action-button)

## Folder sync paused

The Apple apps use Task Zen Plus for automatic iCloud Drive sync. When a plan ends you can keep editing, export a copy and use Apple Reminders. Under **Sync & backup**, choose **Renew or restore sync** or disconnect to forget the folder. The free Terminal commands can still open that folder. Check its path with `todo-zen info`.

## A shortcut can’t read or update tasks

Open Task Zen once, unlock the device and finish any edit or sync review. Check **Settings → Siri & Search**. Running task automations through Siri, Shortcuts or the Action Button requires Plus. For interactive results on system version 26 or later, make **Live Task Update** the final action and run your named shortcut on a screen. [See setup and troubleshooting](https://schaafd.github.io/todo_cli/siri.html). The microphone in Task Zen, widgets, Control Center and Spotlight stay free.

## Restore or cancel Plus

With the Apple Account used for purchases, open **… → Settings → Task Zen Plus** or **Scene & sound packs**. Choose **Restore Purchases** once in either shop. It checks your plan and purchased packs together. Signing in to a Task Zen profile is optional.

If you see **Waiting for Apple**, look for Apple’s sign-in prompt and leave Task Zen running. You can close the shop. Task Zen checks both shops automatically when Apple replies. Retry only if the app asks. Don’t buy the same item again. [Check the result and get help](https://schaafd.github.io/todo_cli/plus.html#restore-a-purchase).

Use **Manage Subscription** in Task Zen Plus or [manage your Apple subscriptions](https://apps.apple.com/account/subscriptions). Cancel at least 24 hours before a free trial ends to avoid renewal. Deleting the profile or app won’t cancel billing. When Plus expires, existing subtasks remain readable and editable. Apple handles [refund requests](https://reportaproblem.apple.com/).

## A picture or video is missing

Open the task on the device where you selected it. Files from Photos stay there. A project can show a placeholder elsewhere. For web media, check that the HTTPS link points directly to an image or video and choose **Load image** or **Load video**. Use **Open** for a website or streaming page you trust. [Media limits and troubleshooting](https://schaafd.github.io/todo_cli/writing.html)

## A scene or sound pack is missing

Open **Settings → Scene & sound packs**. Unowned packs allow a 15-second sample. Each pack is a separate one-time purchase. **Restore Purchases** uses your Apple Account. TestFlight uses Apple’s test environment and no longer unlocks all packs automatically. A test purchase unlocks just that pack.

## The list stays in one column

The side switch appears when the task list and details fit together. Widen the window, open Duo fully or try iPad landscape. Larger accessibility text may keep the single column. Use **Settings → Workspace → Task list on wide screens** to save your preference ahead of time. Boards keep their columns in status order.

## An animation is missing

**Settings → Portal animation** controls travel between views. **Settings → Task effects** controls one task at a time. Check the effect for the action you used. **Off** and the system’s **Reduce Motion** setting limit movement. A task updated by sync or undo stays quiet. [Preview the effects](https://schaafd.github.io/todo_cli/effects.html) without editing your own tasks.

## How do I see the introduction again?

Choose **Settings → Replay welcome**. Existing installations skip the tour. You can use the free plan without signing in. A seven-day trial appears only when Apple confirms the offer for your account.

## Sound or music is silent

Check media volume and the selected output. Open **… → Settings → Task effects**, turn on **Task sounds** and choose an action. Set **Sound → Match effect** and tap **Preview**. Check **Play in Silent Mode** separately. In **Soundscapes**, check both mix levels. Built-in tracks work offline. Music library songs may need permission and a connection. A saved song link opens its own player.

## I restored the wrong snapshot

Open **… → Sync & backup → Undo last restore**. Your current workspace becomes the safety copy. Your manual snapshot stays separate. Check the tasks before reconnecting Files and Reminders. If you see the recovery screen, unlock the device and reopen Task Zen before choosing a saved copy.

## Before updating or deleting the app

Use **… → Import & export → Entire workspace → JSON** to save a task copy in a private folder outside the synced projects. Check Files and Reminders for pending edits. Choose **Update** in TestFlight for a beta or in the App Store for a public version. Keep the existing installation.

To disconnect, open **Sync & backup**. Disconnecting leaves existing external copies in place. **Settings → Account → Delete profile** removes the optional local profile. [Read about storage and deletion](Privacy.md#your-choices).
