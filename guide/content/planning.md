# Reschedule tasks and use Apple Calendar

Three reports were due yesterday. You have a half hour free today, and tomorrow is already packed. **Reschedule overdue** helps you decide which report to tackle first. You can review every proposed change before saving it.

## Try the Daytrip demo

[Download Daytrip-planner.json](../samples/Daytrip-planner.json) to try this on sample tasks. If your browser opens the file, use **Share → Save to Files**.

1. In **… → Import & export → Import → Choose a file**, open the download. Check that the destination is a fresh project called `daytrip-demo`. Use a new name if that project already exists. Confirm three tasks with no alerts. A confirmed import can sync to your connected folder.
2. Open the new project in **Portals → Projects**. Choose **… → Reschedule overdue** and turn on **Only** for the demo project. Check the two titles before applying. Set a daily limit of one task. The planner should put them on different days and leave **Charge the camera** completed.
3. Tap **Apply** and then **Undo**. Check that both original dates return. For a Calendar preview, open **Choose a trail → Add to Calendar**, check the 45-minute duration and tap **Cancel**.
4. Open **Choose a trail** to see its highlighted title and load a mountain image. **Pack tea, fruit and water** includes a short playable video and a link to the music samples. All three links go to this guide. [How previews work](writing.md#insert-a-rich-link)

The two open tasks have intentionally old deadlines. You can remove the demo tasks after testing. If you only want to see the import preview, cancel at step 1.

## Reschedule all overdue tasks

1. Open **… → Reschedule overdue**. This includes open tasks from every project, even if you have a search or filter on. A missed time today counts. A task due today without a time has until the end of the day.
2. For one project, open that project first and turn on **Only** next to its name. Tap **Choose tasks** to leave out anything that needs its original deadline. Tap **Done**.
3. Keep **Spread out** and choose a starting date. Open **Daily limits** and set how many tasks and minutes you want to plan each day. Turn on **Monday to Friday only** to skip weekends.
4. Read the proposed dates under the chart. The totals include other work already planned for those days. Check warnings about blocked tasks, early alerts and daily limits.
5. Tap **Apply**. If you change your mind, **Undo** restores the previous dates together. Connected projects send the changes on their next sync.

Want everything moved to one day? Choose **Pick a date**, or tap **Today**, **Tomorrow** or **In a week**. A specific day can exceed your limits. If a due time has already passed on that day, choose a later date or change the time on the task.

## Find a day for one task

Hold an open task and choose **Reschedule**. In the editor, the same control reads **Find a day** for a task with no due date. Keep **Suggest** for a recommendation. Tap a day in the chart to choose it yourself.

- The number below each bar is the task count after your change. A taller bar means the day is closer to your limit for tasks or minutes.
- **Apply** saves a change from the list. From the editor, tap **Use date** and then **Save**. If the task already has the suggested date, choose a different day or tap **Cancel**.
- For several tasks, use the list’s selection controls and choose **Reschedule**.

The due time, reminder offset and repeat rule stay attached. A missed scheduled work date or one that matched the old due date moves with it. A separate upcoming work date stays put.

## How suggestions work

Start with **5 tasks** and **240 minutes** per day. A task estimated at 45 minutes with 20 minutes logged uses 25 minutes. Tasks without estimates count as 25 minutes each. Put an estimate in **Estimate** in the task editor for a more accurate plan.

Task Zen counts open work across projects. A task scheduled for Monday and due Tuesday takes space on both days. If both dates are Monday, it counts once. The planner uses Task Zen dates and estimates on your device. It has no access to your meetings or free time in Calendar.

Earlier, quieter days score well. The planner considers priority, pinned tasks and prerequisites, allows time for existing reminders and looks beyond a busy week when needed. A single task larger than the daily budget can land on an empty day with a warning. You can break it into [smaller steps](organize.md#break-a-task-into-steps) or change the estimate.

## Add a task to Apple Calendar

1. Open the task and choose **Add to Calendar**. You can also hold its title and use the same action.
2. In Apple’s event editor, check the title, calendar, start, duration and any alerts. Change any field you like.
3. Save the event in Calendar or tap **Cancel**. If you started from an unsaved task, remember to save the task too.

Task Zen suggests the upcoming scheduled day first, then the due day. It uses the task’s time or 9 AM. If there’s no upcoming start, it offers the next hour or half hour on your local clock. For example, at 10:10 you’ll see 10:30. The duration uses the remaining estimate, up to one day, or 30 minutes by default.

**When the clocks change**

If your clock jumps from 1:59 to 3:00 AM, a 2:30 AM task keeps its label. The Calendar preview starts at 3:00 AM that day. When a time occurs twice, the preview uses the first one. Check the start before saving. The reschedule helper skips days that lack the requested time.

Only the title and proposed time block go to the editor. The event is a separate copy. Rescheduling, completing, deleting or undoing the task leaves the event in place. Edit that copy in Calendar. Keep [Reminders sync](reminders.md) for two-way task updates.

## Use the keyboard

In the app’s list, press **y** to reschedule a selected open task, **Shift Y** for overdue work or **c** for the Calendar editor. In [Terminal](commands.md#set-dates-and-alerts), try `reschedule overdue`, `reschedule 12` or `calendar 12`. Substitute the number from your list.
