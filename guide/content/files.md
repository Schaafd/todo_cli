# Import and export tasks

Use **… → Import & export** to move a set of tasks once. For ongoing changes across devices, [connect a folder](icloud.md). For a quick way back before a big edit, [save a local snapshot](recovery.md#save-a-local-snapshot).

## Try a practice import

1. Save [Daytrip.csv](../../ios/TaskZenGuide/examples/Daytrip.csv) to Files. In Task Zen, choose **… → Import & export → Import → Choose a file**. In Terminal, type `import`.
2. Pick the file. Under **Destination**, keep the projects in the file, choose an existing project or make a new one. Pick a fresh name if you already have a daytrip project.
3. Expect **three tasks**, including **Charge the camera** already checked. Check the count, titles, alerts and any linked Reminders lists. You can cancel here without adding anything.
4. To keep them, tap **Import 3 tasks → Add tasks**. If you change your mind, tap **Undo** on the message or use **… → Undo** before the next edit.

Keep **Skip likely duplicates** on for the first try. Task Zen compares the title, project, due day, time and parent title. Notes can differ and still count as a match. Switch it off only if you want both copies. Connected projects can sync a confirmed import.

![An example import review showing one new task and one duplicate skipped](../../ios/TaskZenGuide/images/Review.jpg "This separate example shows an existing match. A new daytrip project should have no matches.")

## Download an example

Each file has the same three practice tasks. Choose one to try. If your browser opens a preview, use **Share → Save to Files**. Keep the file extension.

| Practice file | What it’s for |
| --- | --- |
| [Daytrip.csv](../../ios/TaskZenGuide/examples/Daytrip.csv) | Spreadsheets. Include a `title` or `text` column. You can also import TSV. |
| [Daytrip.json](../../ios/TaskZenGuide/examples/Daytrip.json) | Moving the most detail between Task Zen and the CLI, including repeat settings and manual order. |
| [Daytrip.md](../samples/Daytrip.md) | A Markdown checklist grouped by project. Comments hold task details. |
| [Daytrip.txt](../samples/Daytrip.txt) | A plain checklist with titles and completion states. Pick a destination project. |
| [Daytrip.ics](../samples/Daytrip.ics) | iCalendar tasks for apps that read `VTODO`. Events and invites are ignored. Repeats become individual tasks. |
| [Daytrip-planner.json](../samples/Daytrip-planner.json) | Two overdue tasks and one completed task. Try [the planning demo](planning.md#try-the-daytrip-demo) with styles, a photo and a short video link. |
| [Daytrip-steps.json](../samples/Daytrip-steps.json) | A parent and child example. Keep the relationship with Plus, or choose **Import subtasks as separate tasks**. |

Use UTF-8 and stay within 10 MB and 10,000 tasks per file. Common spreadsheet columns include `project`, `priority`, `due_date` (YYYY-MM-DD), `due_time` (HH:mm), `reminder_minutes` and `completed`. JSON accepts a task array or a `todos` or `tasks` array inside an object.

New tasks get fresh numbers. Links within the import follow those numbers. If a parent or prerequisite was skipped or missing, review the warning about omitted links.

For text already on your clipboard, paste one title per line in Import and choose **Review list**. Use `[x]` for completed rows. For words like “tomorrow at 4 pm”, use [quick entry](capture.md) to recognize the deadline.

## Save a copy

1. Open **… → Import & export → Export**, or type `export` in Terminal.
2. Pick **Current view** for your filtered results, **Full project** for one project, or **Entire workspace** for all projects. The last two include completed and archived tasks.
3. Choose a format. For a task backup, use **JSON**. Check the number of tasks and tap **Save to Files**.
4. Save in a private folder outside the live `projects` directory. Open it through **Import** to check the preview, then cancel without adding copies.

Exports can contain notes and assignments. They leave out account details, song choices, sync keys and Undo history. A task export won’t restore device settings.

**JSON** and **Markdown** also carry title and description styles. Other apps can read the plain words. [Photos and videos](writing.md#add-a-photo-or-video) and their local file references are excluded from exports. To save a task as an actual event, open [Add to Calendar](planning.md#add-a-task-to-apple-calendar).
