# Siri and Spotlight

Say **“Siri, add a task to Task Zen.”** Wait for the question, then say **“Pick up film tomorrow at 4 pm.”** Listen for the title, project and deadline. You can put your phone back in your pocket.

Task Zen’s **task automations** are included with [Plus and the eligible seven-day trial](plus.md). This includes actions you run from Siri, Shortcuts and the Action Button. The microphone in the app, [widgets and Control Center](widgets.md), [Spotlight](#find-tasks-in-spotlight) and the [Terminal commands](#use-the-terminal) are free.

Open Task Zen once after installing or updating on your iPhone, Duo, iPad or Mac. In **… → Settings → Siri & Search**, try the sample card or check your plan. On Mac, press **⌘,** to open Settings. In Task Zen’s Terminal view, enter `siri`. Unlock the device for each request. You can leave Spotlight off.

## Ask Siri

The built-in phrases work without creating a personal shortcut. Say the phrase first, then answer Siri’s question. Try the first three in order with a throwaway task. **Add** saves a new task every time.

| Say | What happens without opening a list |
| --- | --- |
| “Add a task to Task Zen” | Say “Pick up film tomorrow at 4 pm” when prompted. It goes to Inbox with an on-time reminder. [Allow notifications](capture.md#choose-when-to-get-an-alert) in the app first to hear it. |
| “Check task status in Task Zen” | Give the title. Check the project, status and due date. Repeat after completion to check it’s done. |
| “Complete a task in Task Zen” | Choose the task. You can also say “Mark a task as done in Task Zen.” Running Complete again on that same task leaves it done. A repeating task can have a new occurrence. |
| “Show today in Task Zen” | Hear a short overview. On a screen, look for the first few tasks and a count. Try “Show overdue in Task Zen” too. |
| “Find tasks in Task Zen” | Say a word or project. Use [search filters](search.md) in a shortcut for more control. |
| “Start focus in Task Zen” | Start a 25-minute [Focus](focus.md) timer. Finish or resume an existing timer first. |

If two tasks have the same title, compare the project, status and task number before picking one. Type `#12` in the task picker to look up task 12. If you chose wrong, open the app’s Completed list and reopen the task.

Four phrases bring the app forward. Say **“Open a project in Task Zen”** or **“Open a task in Task Zen”** for details. **“Speak to Task Zen”** starts [on-device capture](widgets.md#speak-a-task-or-a-timer). **“Start a Pomodoro in Task Zen”** opens the timer and starts 25 minutes or returns to your current session.

## See and change tasks in Siri

Use **Live Task Update** for a small interactive card on iOS, iPadOS and macOS 26 or later. It works best when you can see the screen.

1. Open Apple’s **Shortcuts** app and create a shortcut with **+**. Search for **Task Zen** and add **Live Task Update**.
2. Choose **Today** or **All open**. Leave **Project** empty for every project, or pick one. Keep Live Task Update as the **last action**.
3. Name the shortcut **My day at a glance**. Run it once in Shortcuts and review any permissions. Then say **“Siri, my day at a glance.”**
4. On the card, tap the pin to pin or unpin an open task. Tap the checkmark to complete it. The list refreshes. A task can disappear when it no longer matches the list.

The card shows up to three rows. A larger result also gives you the total. Use **Show a List** in a shortcut to pass the matching tasks to the next step. Choose Today, All open, Overdue, Pinned, Next 7 days, No date, In progress, Blocked, Completed, Archived, Cancelled or All tasks.

![Task Zen’s Siri and Search settings with a Today practice card and pin and complete buttons](../../ios/TaskZenGuide/images/Siri-Setup.png "Practice in Settings. The two examples are separate from your real tasks. Tap a pin, complete a task and reset the sample.")

Apple decides when to display [an interactive result](https://developer.apple.com/documentation/appintents/displaying-static-and-interactive-snippets). A voice-only request can give you a spoken answer. On an older system or without the card, use **Show today** followed by **Mark a task as done**. For a list that stays on screen, [add a widget](widgets.md#choose-your-layout).

## Make a capture shortcut

1. In **Shortcuts**, create a shortcut. Search for **Task Zen**, then add **Add a Task**.
2. Set **Task** to **Ask Each Time** and choose an existing project like **Weekend**. Leave the project empty to use Inbox.
3. Name it **Weekend idea**. [Say its name to Siri](https://support.apple.com/guide/shortcuts/run-shortcuts-with-siri-apd07c25bb38/ios) or [put it on the Action Button](widgets.md#set-up-the-action-button). Give it a single task when asked.

## Turn 15 spare minutes into a Focus session

Create a shortcut called **Use my next 15 minutes**. Add these actions in order.

1. **Find Tasks That Fit** → **15** minutes. Optionally choose your energy and a project. It suggests up to four available tasks, including tasks without estimates. It skips blocked tasks, deferred tasks and tasks with unfinished prerequisites.
2. **Choose from List** → use the tasks from step 1. Leave multiple selection off so you pick one task.
3. **Start a Focus Session** → **15** minutes. Set **Task** to **Chosen Item** from step 2. If there are no suggestions, end the shortcut or try a larger window.

You can choose 5–180 minutes for suggestions and 1–120 minutes for a timer. To control it by voice, save **Manage Focus** as separate shortcuts named **Time left**, **Pause my timer**, **Resume my timer** and **Wrap up my session**. Select the matching operation in each one. The last one uses **Finish and log elapsed minutes**. The time check returns minutes left, rounded up.

## Build your own workflow

Start with **Find Tasks** or **Show a List**, then **Choose from List**. Give **Chosen Item** to one of the following actions. For a one-step shortcut, set **Task** to **Ask Each Time** instead.

| Action | Try this |
| --- | --- |
| **Check Task Status** | Use the **Completed** value with Shortcuts’ **If** action to skip work that’s already done. |
| **Update a Task** | Choose **Pin**, **Unpin**, **Mark in progress**, **Block** or **Mark pending**. Use **Reopen completed task** for finished work. |
| **Set Task Priority** | Choose a priority or ask for one when you run the shortcut. |
| **Move a Task** | Select a top-level task and an existing project. Its subtasks go with it. |
| **Reschedule a Task** | Pick a date. **On this day** keeps the time and reminder. **Find room from this day** considers your [daily limits](planning.md). **Use date and time** sets a new time and adds an on-time reminder to a previously untimed task. Choose a later time if its alert would already have passed. |
| **Complete a Task** | Check the selected task off. To review first, add **Show Alert** before this action and leave Cancel enabled. |

Shortcuts can reuse the task number, title, project, status, completion, priority, pin, due day and time, and estimated minutes left. Some fields can be empty. Your search can match text in a note. Notes and attachments stay out of the returned task fields. Titles may be spoken aloud or passed to other apps by your shortcut. Review the steps before sharing one. Apple handles Siri requests under your device settings.

## Capture selected text

In a new shortcut, add **Add a Task**. In the shortcut’s details, turn on **Show in Share Sheet** and accept **Text**. Set **Task** to **Shortcut Input**. Select a single line in another app, tap **Share** and choose your shortcut.

This saves a task immediately. Try a harmless line first, especially when the destination syncs to a shared Reminders list.

## Find tasks in Spotlight

1. Turn on **Show open tasks in Spotlight** in **Settings → Siri & Search**. This is optional and free.
2. Swipe down from the middle of the Home Screen, or open Spotlight on Mac. Type a task title or project. Choose a result to see the task.
3. Complete the task to remove it from search. If old results linger, open Task Zen and choose **Siri & Search → Rebuild search index**.

Task Zen indexes open titles, project names and matching information on this device. Notes stay out. Turn off the switch to remove Task Zen’s entries. The optional [Mac command-line companion](mac.md#search-from-other-apps) has its own setting.

## Use the Terminal

In the [free command-line app](mac.md), run `todo brief` for Today, `todo brief 12` for one task or `todo brief --list overdue --json` for a script. Use `todo fits 15` to find a short task, `todo pin 12 --on` to pin it, `todo edit 12 --status in_progress` to start it and `todo done 12` to finish. Substitute your own number. Run `todo-zen info` before using `todo-zen` in place of `todo` to work in a connected folder.

## If Siri can’t finish

- **No matching action?** Check for an [app update](install.md#update-in-place), open Task Zen once and search for Task Zen in the Shortcuts action picker. Try the action there. Check that Siri is enabled and use the full app name.
- **Asked for Plus?** Open [Task Zen Plus](plus.md#restore-a-purchase) on this device. Restore existing purchases once if needed. A scene pack alone doesn’t unlock automations. When Plus ends, your tasks stay accessible in the app.
- **A task changed?** Finish an open edit, selection or sync review, then ask for a fresh list. If a saved task or project was replaced, choose it again. Check for an existing task before retrying Add.
- **Missing on another device?** Actions use the local workspace. Bring Task Zen to the foreground to let [iCloud Drive](icloud.md) or [Reminders](reminders.md) catch up. Confirm that the same project is connected.
