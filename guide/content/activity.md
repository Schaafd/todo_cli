# Activity and Week ahead

Tap the task count or progress ring above your tasks or choose **… → Activity**. In Terminal, type `info`. The heading tells you whether you’re looking at one project or all projects.

## Read your week

The chart shows completed tasks over the last seven days, including today. Large accessibility text replaces it with one labelled row per day. Activity uses your current local time. A task’s due day stays on the calendar date you chose when you travel.

**Progress** shows open and overdue counts, completion, estimated time left and time logged. **Focus on this device** counts finished sessions and records time spent without a task separately.

## Find work that fits

Have 25 minutes before a call? Under **What fits?**, set the available minutes and choose **Energy**. Leave it on **Any** to see more options. Tap a suggestion to inspect it.

1. Open a task and enter **45** in **Estimate**. Choose **Planning → Energy → Low** and save.
2. Log 20 minutes in [Focus](focus.md), or enter 20 under **Planning → Minutes spent** if you already worked on it.
3. Set **What fits?** to 25 minutes and Low energy. The remaining 25 minutes fit your window.

The app suggests up to four tasks. Work that’s blocked, deferred, waiting for a prerequisite or scheduled to start later won’t appear yet. Tasks without estimates carry a label.

## From the Mac terminal

Press **:** and type **fits**. Use **←** or **→** to change the time in five-minute steps. Press **e** to cycle through Any, Low, Medium and High. Choose a suggestion with **↑** or **↓** and press **Return** to highlight the task. Your project filter still applies. Press **Esc** to go back without changing anything.

For the same suggestions from the shell, run `todo-zen --local fits 25 --energy low`. Omit `--local` to use the folder shown by `todo-zen info`. Both commands are free. A prerequisite in another project still has to be finished.

## Catch up on overdue work

Choose **Reschedule overdue** to [spread open tasks across manageable days](planning.md). Review the dates before tapping **Apply**. The planner works on the free plan.

## Look at next week

**Next 7 days** in Portals gives everyone the list of tasks due from tomorrow through seven days from now. **Activity → Week ahead** adds a [Plus](plus.md) view of how much work falls on each day.

![Week ahead showing hours left, daily task counts and horizontal bars](../../ios/TaskZenGuide/images/Week-Ahead.jpg "A longer bar means more estimated time left on that day. Tap a day for its tasks.")

Each bar adds up the remaining minutes of open tasks due that day, including blocked work. A 90-minute task with 20 minutes logged adds 70 minutes. Tasks without estimates count toward the number of tasks and contribute no minutes to the bar.

In the free Terminal dashboard on Mac, press **w** to open the same seven days. Press **Return** on a date to see its tasks. **Esc** clears the day filter. From the shell, `todo-zen --local week` shows each day’s task count, remaining minutes, blockers and missing estimates. Add `-p daytrip` to focus on a project. A task waiting for a prerequisite counts as blocked even when the prerequisite is in a different project.

Tap a busy day, choose a task, then edit its **Due** date to move the deadline. If a parent and its subtasks each have due dates and estimates, the planner counts both. Put the estimate on the parent or divide it among its steps to avoid double counting.
