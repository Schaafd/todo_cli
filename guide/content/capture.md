# Add tasks and reminders

Tap **+** and write a task the way you’d say it. Quick Add starts with a single task. A preview separates the title, project, due time and alert. You can correct any surprises before you tap **Add**.

Use **Today** or **Tomorrow** to change the due date. Tap **…** by the date buttons for a project, priority, pin or estimate. If space is tight, **Add fields** holds those options and the dates.

Choose [Full editor](#open-the-full-editor) to keep working on the same draft. If you tap **Cancel** after typing, choose **Keep editing** to go back or **Discard draft** to clear it.

Prefer to decide on a date later? Save the task, then choose [Find a day](planning.md#find-a-day-for-one-task) in its editor. You can also [format the title and attach a photo](writing.md).

## Write a deadline in plain English

~~~capture
Pay all my bills tomorrow at 4 pm
~~~

You’ll get **Pay all my bills**, due tomorrow at **4:00 PM**, with an alert at **4:00 PM**. Try a different lead time in the same sentence.

~~~capture
Call Kai tomorrow at 4 pm, remind me 30 minutes before
~~~

The call is still due at 4 PM. The alert moves to **3:30 PM**.

Speaking instead? Try “Call Kai tomorrow at four PM, remind me thirty minutes before.” The iPhone, Mac and terminal understand both spellings. Give the time with **at** or **by** and say **AM** or **PM**. “Meet at four corners” stays a title.

| Try this | Check the preview |
| --- | --- |
| `Book train on Friday at noon a day before` | Friday at noon, with a Thursday noon alert. |
| `On Friday at 4 pm pick up film` | “Pick up film” due Friday at 4 PM. |
| `Take the train tomorrow at seven oh five AM` | Tomorrow at 7:05 AM with an on-time alert. |
| `Stretch in 45 minutes` | Due and alert times 45 minutes from now. |
| `Buy stamps this afternoon` | Today at 2 PM. If that time has passed, pick a later time. |

A time by itself uses the next occurrence. Morning, afternoon and evening mean 9 AM, 2 PM and 6 PM. Tonight means 7 PM. A day without a time has no automatic alarm. Ask for an alert without giving a time and Task Zen uses 9 AM as the due time.

If “Friday” belongs in a book title, turn off **Recognize fields**. List defaults still apply. For example, adding an undated task in **Today** gives it today’s date. Start from **All open** to leave it undated.

## Choose when to get an alert

In the preview, tap **Remind me**. For an existing task, tap its title, set **Due**, switch on **Due time**, choose a time and tap **Remind me**. Tap **Save** after editing.

- Choose **On time** or **5, 15 or 30 minutes** early.
- For more notice, choose **1 or 2 hours**, **1 or 2 days** or **1 week** early. Days and weeks preserve the local hour across daylight saving changes.
- Choose **Off** to keep the due time without an alert. Removing the time clears its alert.

![A 4 PM deadline with the reminder set to 30 minutes before](../../ios/TaskZenGuide/images/Reminder.jpg "Check the smaller Reminder line for the actual alert time.")

Allow notifications when asked. A past alert won’t play late. Task Zen schedules up to 60 upcoming local alerts and fills empty slots as you use the app. If a connected Apple Reminders list has the matching alarm, Reminders handles delivery. [Check missing alerts](support.md#an-alert-didnt-sound).

> To keep titles off the Lock Screen, turn on **… → Settings → Reminders → Hide task titles in alerts**. Change notification previews for Apple Reminders separately.

## Add fields while you type

~~~capture
Send proofs #studio @print due Friday ~high est:20m [pin]
~~~

| Enter | Meaning |
| --- | --- |
| `#studio` | Send the task to the studio project. Without a project, the active project or Inbox receives it. |
| `@print` | Add a tag. Known contexts like `@home` become contexts. Use `tag:home` or `ctx:print` to be explicit. |
| `+Kai` | Record an assignee. This doesn’t send an invitation. |
| `due Friday` | Set the due day. Use `start Monday` to record a separate start date. |
| `~high` | Set priority. From most urgent to least, use critical, high, medium or low. |
| `est:20m` | Estimate 20 minutes. `est:2h` and `energy:low` are useful for [planning](activity.md). |
| `[pin]` | Include this task in Pinned while it’s open. |

## Open the full editor

Tap **+ → Full editor** to continue a draft, or hold **+** and choose **Full editor** to start there. Tap a saved title for the description, project, dates, reminders and priority. Other fields open in groups. If a group has saved information, it opens automatically.

- **Tags, people & estimate** holds tags, contexts, assignees and estimates. Separate names with commas.
- **Additional notes** keeps extra details separate from the description.
- **Dependencies** lets a task [wait for another task](organize.md#wait-for-another-task).
- **Location, URL & archive** holds the place, a web address and the archive switch.
- **Planning, repeats & time → Repeat** sets daily, weekday, weekly, monthly or yearly schedules.

Completing a Task Zen repeat creates the next occurrence. Keep a repeating schedule in one place to avoid copies in Reminders.

## Turn a note into tasks

1. Choose **+ → Add task → Multiple**. You can also hold **+** and choose **Add multiple tasks**. Paste a checklist, one line per item. You can also separate items with semicolons or use a phrase like the one below.
2. Tap **Review**. Check the split and dates. Edit each title or use **…** to reorder or remove a row. **Back** returns the edited lines to the input.
3. Tap **Add** with the count. One **Undo** reverses that batch. Split longer lists into groups of up to 100.

~~~batch
Call Kai tomorrow at 4 pm then book a train on Friday
~~~

![Review tasks showing two editable rows, a menu for each and the Add 2 button](../../ios/TaskZenGuide/images/Batch.jpg "Check the count in the upper right before saving.")

For a strict one-task-per-line split, turn off **Recognize fields** before reviewing. To create steps under one parent, use [Subtasks](organize.md#break-a-task-into-steps).
