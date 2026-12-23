# Search and saved views

Tap **Search** or press **/** with the task list in focus. Choose **This view** to narrow your current list. Choose **All projects** to include other projects and closed tasks.

## Find a task

Start with a word from the title. Type two words to require both, or put a phrase in double quotes to keep the words together. Tap a result to select that task. Tap **Apply** or press Return to keep the whole filtered list. Use **×** or Escape to clear it.

Searching within Today? A task due tomorrow will be missing even if the title matches. Switch to **All projects** before trying another spelling.

## Combine filters

Try this in **All projects** for open work due today or already late.

~~~query
is:open (due:today OR is:overdue)
~~~

A space means **AND**. Use **OR** for alternatives, **NOT** to exclude and parentheses to group. Use the filter alone in Search. In the [Terminal prompt](commands.md), put `search` before it.

| Search for | Results |
| --- | --- |
| `project:studio tag:print` | Work tagged print in the studio project. |
| `is:open missing:due` | Unfinished tasks without a due day. |
| `due:today..tomorrow` | Either date, including completed tasks if the view contains them. |
| `priority:high,critical NOT is:archived` | High or critical items outside the archive. |
| `estimate:<=20 is:active` | Estimates up to 20 minutes, excluding closed, blocked and future-deferred tasks. |
| `has:estimate is:pinned` | Pinned tasks with an estimate. |
| `text:*proof*` | A title containing “proof”. Use `*` for any number of characters and `?` for one. |
| `id:12` | Task number 12, if your current view includes it. |

Use **Activity → What fits?** if you want to subtract time already logged. Search compares the full estimate.

## Save a search

1. Enter a filter, such as the example below. Check the matches.
2. Tap **Save search**, enter a unique name like **Quick wins** and tap **Save**.
3. Open **Portals → Lists → Saved searches** to run it again. You can also type `search @Quick wins` in Terminal.

~~~query
is:active estimate:<=20 NOT is:overdue
~~~

A saved search runs across all projects. Include `project:studio` if you always want that scope. Tap the minus beside a saved search in Portals to remove the shortcut. The tasks stay intact. Saved searches are local to the device.
