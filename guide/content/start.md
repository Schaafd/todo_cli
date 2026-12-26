# Your first five minutes

Add a task, find it in Today and check it off. You can do this offline, with no account, payment or permissions. Pick a device below to practice first.

## Choose how to start

- **iPhone, Duo or iPad** · [Install Task Zen with TestFlight](install.md#install-with-testflight), then try the welcome tour below.
- **Mac app** · [Start with the Mac tour](mac.md#try-the-mac-app). Use a mouse or keyboard. You can skip the command line entirely.
- **Mac Terminal** · [Practice in the free dashboard](#start-from-a-mac-keyboard). You can start here without a TestFlight invitation.

In the app’s welcome tour, select the circle beside **Pick up film**. Select it again to undo. This example never enters your lists. Choose **Next** to see the shortcuts or **Skip** to start right away.

**Continue for free** keeps local tasks, Focus, alerts, Apple Reminders and file transfers available. [Plus](plus.md#compare-features) adds [task automations for Siri and Shortcuts](siri.md), iCloud folder sync, boards, subtasks, Week ahead and more backgrounds. Eligible accounts can start a seven-day trial. The U.S. renewal price is $4.99 monthly or $49.99 annually. Opening the plans screen won’t start a subscription.

Using a keyboard? **Return** advances the tour, **⌘[** goes back and **Esc** skips it. On the last page Return continues without buying anything. You can scroll the card when text is large.

To see the tour again, open **… → Settings → Replay welcome**. An existing workspace goes straight to your tasks after an update.

![The welcome tour with Pick up film and an empty circle](../../ios/TaskZenGuide/images/Welcome.jpg "Try the checkmark as many times as you like. Nothing is saved.")

## Start from a Mac keyboard

[Install the commands](mac.md#install-or-update), then run this in the macOS Terminal app. It opens a free local Task Zen workspace. Use the same command next time.

~~~sh
todo-zen --local tui
~~~

To practice without writing to the list, press **F2**, or press **:** and choose **Getting started**. Follow the keys shown. **Esc** leaves the exercise.

Press **a**, type `Choose a trail #daytrip due today`, then press **Return**. Press **v** to find **daytrip**. Select the task, press **Space** to check it off, then **u** to undo. Press **:** to find actions by name, **?** for keys or **q** to quit.

Already have a workspace? [Check which folder to use](mac.md#choose-a-workspace) before you add anything. The **Terminal** button inside the Apple app changes how you view your tasks. The Mac shell uses its own folder until you connect one.

## Add your first task

1. Open [Task Zen](install.md) on iPhone, Duo, iPad or Mac. If you see a numbered list, tap **calm** to return to the landscape.
2. Tap the list title or **Portals**, then **Lists → Today**. If a project is open, use the **Across projects** section. [See the controls on an iPhone](lists.md#find-the-controls).
3. Choose **+** or press **⇧⌘N** on Mac. Select **Single** and leave **Recognize fields** on. Type the line below.

~~~capture
Choose a trail #daytrip due today est:20m
~~~

Check the preview. **Choose a trail** is the title. The task belongs to the **daytrip** project, is due today and should take 20 minutes. Choose **Add**. A due day alone won’t trigger a notification.

> Trying this in a workspace you already use? Pick a new project name. Edits in connected projects travel to the devices and lists you’ve linked.

## Make a change

Tap the title, add a note such as “Find a loop near the lake” and tap **Save**. Touch and hold the row for **Details**, **Focus on this** and other actions. The circle next to the title is for finishing work.

Tap **Portals → Projects**, then open **daytrip**. The note you wrote in Today is here, too. A project holds the task. A list, like Today, shows tasks that meet a condition.

![Task Zen on the unfolded Duo with the selected task next to the Today list](../../docs/images/task-zen/Duo-Inner-Calm.jpg "On the wide display, your selection stays beside the list. These examples use sample tasks.")

## Try the other view

Tap **Terminal**. Find the same title with its task number. Tap the bottom prompt, type `show` and the number, then press Return. If the number is 12, use the example below.

~~~zen
show 12
~~~

Close the details and tap **calm**. You can switch modes whenever you like. The list, search and selected task carry over. [Browse the commands](commands.md) or [use a keyboard](keyboard.md).

## Check it off and undo

1. Tap the circle by **Choose a trail**. A check appears, a line crosses the title and the row briefly stays visible. In Terminal, tap the brackets.
2. Tap **Undo** on the message, or choose **… → Undo** before another change. The task reopens.
3. Want to keep the checkmarks? Open **Today**, tap the sliders by the progress ring and enable **Keep completed in Today**. Finish the task again. It will stay until local midnight.

To reopen it later, go to **Portals → Lists → Completed** and tap the check. You can also [try different effects and sounds for one row](effects.md#try-it-here).

## Pick your next step

- [Set an alert for 30 minutes before a deadline](capture.md#choose-when-to-get-an-alert).
- [Start a 25-minute timer](focus.md) by tapping the center of the clock.
- [Pair a Reminders list for free](reminders.md), [move a file](files.md) or [keep devices in sync with Plus](icloud.md).
