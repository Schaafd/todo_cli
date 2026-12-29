# Task Zen on Mac

For the Mac app, [start here](#try-the-mac-app) on macOS 14 or later. For the free Terminal dashboard, start with `todo-zen --local tui` for a private workspace on this Mac, or use `todo-zen tui` to edit files in [your iCloud Drive folder](icloud.md#connect-a-mac). The Apple app has its own [Terminal view](commands.md) and [Plus features](plus.md#free-terminal-commands).

## Pick a starting point

| What you want | Where to start |
| --- | --- |
| Work in Terminal without the app | Install the Terminal commands below, run `todo-zen --local tui` and press **F2**. No purchase or iPhone is needed. |
| Work on the same projects as your phone | [Connect one folder](icloud.md) with Plus in the Apple app. The Mac command opens that folder for free. To copy tasks once, use [Import & export](files.md) on the free plan. |
| Add a task from another Mac app | If **Task Zen Search** is installed, open it in Spotlight. This optional companion handles quick actions. |
| Use landscapes, soundscapes and widgets | [Open the full Mac app](#try-the-mac-app). The Terminal installer only installs commands. |

## Try the Mac app

At launch, [get Task Zen from the U.S. Mac App Store](install.md#install-from-the-app-store). If you have a private invitation, [install with TestFlight](install.md#install-with-testflight) on the Mac using the Apple Account that received it. The Terminal commands and Task Zen Search are optional.

1. **Take a practice run.** Check off the example task and click it again. **Return** advances, **⌘[** goes back and **Esc** skips the tour. Choose **Continue for free** to land in a local workspace.
2. **Add one real task.** Press **⇧⌘N** for Quick Add. Type `Call the library tomorrow at 4 pm`. Check the date and alert, then save. Press **⌘F** and type `library` to find it. **⌘N** opens the full editor for notes, reminders and attachments.
3. **Arrange the window.** Make the window wider. Try **⇧⌘L** to swap the list side. In **Workspace**, switch to Terminal to see the same tasks as a numbered list. Switch back to Calm whenever you like.
4. **Start a quiet session.** Press **⇧⌘F** and click the timer to start or pause. Use **⇧⌘M** for sounds. Return to **Tasks → Projects** with **⇧⌘P**.
5. **Choose whether to connect.** For automatic sync with [Plus](plus.md), open **Tasks → Sync & Backup**. Start with a separate practice folder. Pick that same folder on your other device and review changes before confirming. For a one-time copy use **File → Import Tasks** or **Export Tasks** for free.

**Testing both interfaces?** The **Terminal view in Task Zen** shares the app’s tasks and Plus access. The free **Terminal commands** below read their own folder. If you try a private beta command, use `todo-zen-beta info` to check the path before adding test data. [Find all the keyboard shortcuts](keyboard.md#in-the-apple-app-menus).

## Install or update

Open the Mac **Terminal** app. [Read the installer](../../install.sh) if you’d like to inspect it first. This channel installs the Task Zen versions of both commands. Run the same line again for updates.

~~~sh
curl -fsSL https://raw.githubusercontent.com/Schaafd/todo_cli/codex/task-zen/install.sh | TODO_CHANNEL=task-zen sh -s -- update
~~~

If the installer prints a PATH instruction, follow it in the current terminal. Check the installation.

~~~sh
todo-zen --version
~~~

Both public install channels include the local and shared commands. [Installation details](../../INSTALLATION.md#task-zen-for-iphone-and-icloud-drive).

## Try a private workspace first

~~~sh
todo-zen --local tui
~~~

Want to try the keys first? Press **F2** or press **:** and choose **Getting started**. Practice with **a**, **Space** and **u**. Return advances each step and Esc exits. The example stays out of your tasks. At the end, Return opens a blank entry for your own task.

Press **a**, type `Book the museum tickets tomorrow at 4 pm`, then press Return. Press **Space** to complete it, **u** to undo and **q** to quit. Run the same command to reopen your work. The **:** key opens a searchable list of actions. Press **?** for keyboard help.

## Choose a workspace

Check a folder with `todo-zen --local info` or `todo-zen info` before adding tasks. If a list looks empty, make sure you opened the same workspace. Starting a local folder never copies or deletes the tasks on your phone.

| Where you want to work | Start here |
| --- | --- |
| Task Zen on this Mac | `todo-zen --local tui`. Keep `--local` before each task command. |
| Existing standalone Todo CLI profile | `todo tui`. Its independent local features stay available. |
| Same project files as your phone | Check `todo-zen info`, then open `todo-zen tui`. |
| Private TestFlight copy | On an enrolled Mac use `todo-zen-beta` and the separate **Task Zen Beta** folder. Keep practice tasks separate from your primary workspace. |

If you [started on the phone](icloud.md#start-on-iphone-or-ipad), check for **iCloud Drive → Task Zen → projects** in Finder. Wait for the folder to download and choose **Keep Downloaded**. Skip initialization for an existing workspace.

| Your situation | Next step |
| --- | --- |
| The default Task Zen folder already exists | `todo-zen info` to check the path. |
| You want a new shared workspace | `todo-zen --init` once. Connect the new folder from your phone. |
| You want a one-time copy of local Markdown | `todo-zen --copy-from "$HOME/.todo"` once, into a new destination. |
| You use a different folder | Set `TASK_ZEN_DIR` to the absolute path of the folder that contains `projects`. Use the same setting in each terminal session. |

For a custom location, replace the example path below with your folder before using these commands.

~~~sh
export TASK_ZEN_DIR="/absolute/path/to/your/folder"
todo-zen info
~~~

Confirm the path before making changes. For an iCloud connection, select that same folder in the phone’s **Sync & backup** screen.

## Use the dashboard

~~~sh
todo-zen tui
~~~

Press **a**, type `Choose a trail #daytrip due today` and press Return. Select the task with the arrows, press Space to complete it and **u** to undo. Use **e** for the editor, **?** for help and **q** to quit. The shared dashboard refreshes while idle. Press **r** to reload now.

Press **Shift L** to move the list across a wide terminal. If the details pane disappears, widen the window. **Shift B** blocks or unblocks a task. Press **,** for **Display & effects**. You can keep finished tasks in Today, pick a text animation and set a tone or terminal bell for each action. Audio starts off. Choose **Match** to use a corresponding sound.

Press **Shift M** for Forest stream, Rain & distant thunder or Satie. The terminal uses the local audio player. Stop playback from the same panel. Press **Shift V** for a reviewed voice draft. You can also try the microphone in Task Zen Search or use keyboard dictation in Quick add.

Prefer one command at a time? Check the list and use the number it prints in place of 12. The last command changes the task’s deadline.

~~~sh
todo-zen list
~~~

~~~sh
todo-zen edit 12 --due tomorrow --at 16:00 --remind 30m
~~~

Open the linked iPhone app to receive the change and schedule the alert. The [desktop command reference](../../docs/commands.md) covers other operations.

For a browser on this Mac, run `todo-zen --local web start` and open `http://127.0.0.1:8000`. Press **Ctrl C** in Terminal to stop sharing. Task Zen workspaces only accept a loopback address. Keep standalone `todo` profiles on the default address too. Its optional `--allow-lan` setting lets anyone who can connect read and change tasks.

## Ask for a task update

In the full Mac app, press **⌘,** and select **Siri & Search**. With [Plus](plus.md) you can say **“Check task status in Task Zen”**, tell Siri the task title and then say **“Mark a task as done in Task Zen.”** On macOS 26 or later, try [Live Task Update](siri.md#see-and-change-tasks-in-siri). The optional Task Zen Search companion uses the separate command-line workspace.

In Terminal, try these free commands. Substitute the number of your test task for `12`.

~~~sh
todo brief
todo brief 12
todo brief --list overdue --json
todo fits 15
todo pin 12 --on
todo edit 12 --status in_progress
todo done 12
~~~

Use `--off` to unpin. A brief omits notes and attachments. Its JSON includes the total count and up to three tasks by default. Use `--limit 0` for all matches. To use a connected folder, check `todo-zen info` first, then substitute `todo-zen` for `todo`.

## Plan, organize and transfer tasks

Press **:** and search for an action. The dashboard uses your current project where shown. Press **v** and choose **All projects** before a workspace-wide export or overdue review.

| To do this | In the dashboard |
| --- | --- |
| Reschedule | **y** for the selection or **Shift Y** for overdue tasks. Check capacity, press **Ctrl W** to skip weekends or **Ctrl T** for an exact day, then **Ctrl S** to apply. |
| Add several tasks | **Shift A**, type one task per line and press **Ctrl S** to review. Press **Ctrl S** again to add. Search for **subtasks** to create a parent with steps. |
| Find work for a short break | Choose [What fits?](activity.md#find-work-that-fits). Use **←** or **→** to set the minutes and **e** to choose energy. |
| Repeat a task | Choose **Repeat selected task**. Pick daily, weekdays, weekly, monthly or yearly. Choose **Off** on the newest occurrence to stop. |
| Style text | Choose **Format title or description**, then the text and style. Choose **Clear** to remove formatting. |
| Add a photo, video or link | Choose **Media**. Enter opens the options for an existing item. Choose **Open** to launch it, or **Detach** to remove a local reference. |
| Create a calendar block | Choose **Create a calendar event**, confirm the date and save a new `.ics`. Open it in Calendar to review or change the time. This creates an independent event. |
| Read a file | Choose **Import**, paste a path, press Return and review additions. **Ctrl F** makes separate tasks. **Ctrl S** adds new copies. Existing matches are skipped. |
| Write a file | Choose **Export** and enter a new path ending in `.json`, `.csv`, `.tsv`, `.md`, `.txt` or `.ics`. Review the count, then press **Ctrl S**. Choose JSON for the most detail. |
| Start Focus | **f**, then **Space** to start, pause or resume. **b** takes a break and **x** stops. Close with Esc to work while the clock runs. |
| Move a card | **b** opens the board. Select a card, use **1–5** for its status or **Shift ↑ / ↓** to reorder it. Use **u** to undo. |

To repeat task 12 every weekday, use `todo-zen --local repeat 12 weekdays`. Completing it creates the next task on this Mac, even offline. The new task keeps its due time and reminder. A short month uses its last valid day. Press **u** to reverse the completion and remove the new copy together. Reopening the original alone leaves the next copy in place.

Try a preview from the shell. Replace `12` with a task number you see in the list. The first two commands below show the proposed changes. Append `--apply` after reviewing. The final command creates a calendar file and opens it for review.

~~~sh
todo-zen --local reschedule --overdue --weekdays
todo-zen --local batch "Pack a snack; Fill the water bottle"
todo-zen --local calendar event 12 -o walk.ics --open-after
~~~

## Share a link or keep a photo local

Press **:** and type **media**. Choose **Add an HTTPS link** to append a web page, image or movie to the task description. Other devices can see the link after sync. To remove it, edit the description. Selecting a link shows its host. Choose **Open** only if you trust the site.

**Attach a photo or video** takes the path to a JPEG up to 24 MB or an MP4, MOV or M4V up to 100 MB. Keep the original on the same Mac. Use **Open in Quick Look** to view it. If you move or replace it, detach it and pick it again. A task can have eight local attachments and display twelve links.

In Terminal, `todo-zen --local media 12` lists the items on task 12. Add `--link https://example.org/` or `--attach ~/Pictures/trail.jpg`. Use `--open 1` and confirm to view the first item on a Mac. Use `--detach 1` for a local attachment. Detaching leaves the original untouched and removes the private reference on this Mac. Undoing the task edit can restore the ID only. Attach the file again to view it.

## What stays on this computer

Task Zen shares project Markdown files. Your undo history, Focus history, saved searches, local recurring templates, alerts, extension settings, user permissions and third-party sync connections belong to the local profile for that folder. Reconnect integrations on a new Mac. A shared folder cannot set them up for you.

If you used an earlier test version, your old settings files are left in place. Keep a private backup and review those files before sharing anything. Use a managed repeat on the task itself to carry a schedule between devices.

## Use Apple Reminders

For a shared project, pair one list in the [Apple app](reminders.md). If the Mac is the only bridge, the [optional Mac connector](../../docs/commands.md#pair-apple-reminders-on-a-mac) works from a free local workspace. Use a different list for testing. Connecting the same list twice can create duplicate tasks.

## Open a page in the Apple app

Run `todo-zen open --help` to see all 41 destinations. To open one on a different device, run `todo-zen open today --link`, copy the result and open it on the device with Task Zen. Links contain no task details. They never start recording or make a purchase.

If you have the full Mac app, `todo-zen open focus` and `todo-zen open packs` go straight to those screens. See the [keyboard menu](keyboard.md#in-the-apple-app-menus) for more options.

The shell and the full app share task fields through a connected folder. Apple controls such as the Photos picker, widgets, personal music library, StoreKit purchases and animated landscapes live in the app. The separate **Task Zen Search** window is a shortcut for quick actions. It does not install the full desktop app.

## Dictate offline in Terminal

If you already have the Mac companion you can use **Speak a Task** there. The steps below are for recording inside the terminal itself. Install the optional voice libraries with this command. Use the same command for updates.

~~~sh
curl -fsSL https://raw.githubusercontent.com/Schaafd/todo_cli/codex/task-zen/install.sh | TODO_CHANNEL=task-zen TODO_VOICE=1 sh -s -- update
~~~

Choose a small [Vosk model in your language](https://alphacephei.com/vosk/models). Check the license and unzip it on your Mac. Point the shell at the extracted folder. This example uses the small US English 0.15 model in Downloads. Change the path if yours differs.

~~~sh
export TASK_ZEN_VOICE_MODEL="$HOME/Downloads/vosk-model-small-en-us-0.15"
todo-zen tui
~~~

1. Press **Shift V** and choose **Record on device**. Allow microphone access for Terminal if prompted.
2. Say “Call Sam tomorrow at four PM.” You have five seconds by default. **Esc** cancels. Task Zen processes the audio locally.
3. Read the words in Quick add. Check the name, time and date. Edit anything the model misheard, then press Return to save. Check for **16:00** and an on-time alert.

Only seeing **Open Quick add**? Check the model folder in the same shell. The variable above takes priority over `voice_model_path` and lasts for that shell. Removing the variable or the terminal tools leaves your model folder intact.

## Search from other apps

Task Zen Search is a separate Mac companion. The public terminal tools can talk to a copy that is already installed. Commands, local dictation, MCP and iCloud Drive work without it. To open an existing copy for this profile, run the following.

~~~sh
todo-zen spotlight open
~~~

Open **Task Zen Search** from Spotlight. Use **⌘F** to find a title, project or task number. **⌘N** starts a task, **⌘Return** completes the selected task and **⌘R** refreshes. To capture selected text in a supported Mac app, choose **Services → Add to Task Zen**, check the draft and click **Add**.

Use **Open**, **Today** or **Blocked** to narrow the list. Click the sliders for **Layout and task effects**. Preview each [effect and sound](effects.md) on a sample before trying it on a task. The microphone starts an on-device draft that you can review. A slash through the music note means the player is off.

| Shortcut in Task Zen Search | What it does |
| --- | --- |
| **⇧⌘L** | Switch the list between left and right. |
| **⇧⌘D** | Dictate a task for review. |
| **⇧⌘M** | Open Soundscapes. |
| **⇧⌘B** | Block or unblock the selected task. |
| **⌘Delete** | Ask before deleting the selected task. |

To see open tasks in Spotlight, enable **Show open tasks in Spotlight** and keep the companion open for updates. Its index is separate from your phone’s. The four native Mac Shortcuts actions require an Apple Development signing identity. [Mac Shortcuts setup](../../docs/TaskZenSearch.md#mac-shortcuts-and-siri).

## Compare both sides

Choose a side below to see a sample window. In the app, click the split-pane button or use **⇧⌘L**. If the window is too narrow for a second pane, Task Zen keeps your choice for when you widen it.

## Connect a local assistant

The optional Model Context Protocol (MCP) server runs when a client starts it. Begin with read-only access. These commands print a configuration and the available tools without editing tasks.

~~~sh
todo-zen --local mcp --read-only --print-config
~~~

~~~sh
todo-zen --local mcp --read-only --list-tools
~~~

The read-only server lists 21 tools. Full access lists 44. To use your iCloud folder, leave out `--local`. Check **preview_reschedule** before using **apply_reschedule**. The same options and a matching revision are required to save a plan.

Add the generated **task-zen** entry to a trusted client’s server settings, keeping its other entries. Restart the client and ask it to preview a sample task without saving it. Check the workspace it names. For write access, review the [full tool list and setup](../../docs/TaskZenSearch.md#tool-reference) before using a configuration without `--read-only`.

Even read-only clients can read notes, task history and other workspace data. The server uses a local connection. The client may send results to its model provider. Check the client’s privacy settings before connecting.

## Update or remove the extras

After a CLI update, reopen an existing search companion and restart connected assistant clients. Keep the CLI path unchanged. Native app updates are separate.

To remove the integration, delete the Task Zen server entry in your client. Quit Task Zen Search, then run `todo-zen spotlight uninstall` with its original profile. [Uninstall the command-line tools](../../INSTALLATION.md#uninstall) if you no longer need them. Keep a verified copy of your projects and backups.
