# Task effects and sounds

Finish a task, see a line draw across its title and hear a soft check. Delete a task and its row folds into a point of light. Mark one blocked and a layer of frost settles over it. The rest of the screen stays still.

## Try it here

Choose **Done**, **Delete** or **Blocked**. Set the animation, speed and sound, then press **Preview**. This page recreates the motion with a sample row and plays the actual Task Zen recordings. Start with the volume low, or choose **Silent**.

## Set it up in Task Zen

1. Open **… → Settings → Task effects**. In Terminal, enter `effects`.
2. Choose **Done**, **Delete** or **Blocked**. Changes to one leave the other two alone.
3. Choose **Animation**, then **Brisk**, **Natural** or **Unhurried**. **Off** removes the animation.
4. Choose **Match effect**, **Silent** or an individual chime. Tap **Preview** to see and hear a sample. **Preview delete** never deletes a task.
5. Use **Restore defaults** for that action if you want its original combination back.

| Animation | Matching sound |
| --- | --- |
| Fade | Check, a soft tap as the title fades. |
| Ash wash | Embers, a rustle as the row scatters. |
| TV blink | Blink, a quick click as the row narrows to a dot. |
| Freeze | Frost, a glassy note as ice spreads across the row. |
| Off | The action’s usual chime. Choose Silent as well for a completely quiet change. |

**Bloom**, **Drop** and **Bowl** are extra sounds you can pair with any effect. A fresh installation uses Fade for Done, TV blink for Delete and Freeze for Blocked. If you updated from an older build, your previous sound and motion choices can change these starting settings.

![Task effects in Settings with Done, Delete and Blocked above a master sound switch](../../ios/TaskZenGuide/images/Task-effects.jpg "This example has Task sounds off. The animation still plays. The switch affects all three actions.")

## What happens to the task

**Done** saves the check first. The row usually disappears from open lists. Turn on [Keep completed in Today](lists.md#keep-completed-tasks-in-today) if you’d like to see it crossed out until midnight. A retained row settles back into place. You can always find it in **Completed** unless you archive or delete it.

**Delete** waits for confirmation. If you change your mind, tap **Undo** before the next edit. On a connected project, [review how deletion affects Reminders](reminders.md) before testing with real work.

**Blocked** means an open task is waiting. Hold its title and choose **Block**. Find it again in **Blocked**, then choose **Unblock** to return it to Pending. You can also press **Shift B** with a row selected. This changes status. It doesn’t remove dependencies.

![Preview Delete with the sample title Walk to the water and TV blink selected](../../ios/TaskZenGuide/images/Delete-preview.jpg "Use the preview to tune one action at a time. You can keep the animation and silence the tone.")

## Keep it quiet

- Choose **Silent** for one action, or turn off **Task sounds** for all three. You can still use [Soundscapes](music.md).
- **Play in Silent Mode** lets task sounds play when the phone is silenced. During a soundscape the app shares its output. A preview uses media volume.
- **Haptic feedback** controls touch feedback on supported phones. No device vibration is required to use the app.
- Turn on **Reduce Motion** in system accessibility settings for still indicators. Your chosen effects will be ready when you turn it off.

Checking off a task, deleting it or changing its status never needs a full-screen transition. [Portal animation](scenes.md#preview-a-portal) controls what happens when you travel between views.

## On Mac and in the terminal

Open [Task Zen Search](mac.md) to choose motion and sound on the Mac. In `todo-zen tui` press **,** to set the side of the list and the text effects, speeds and sounds for each action. The terminal uses characters and color, so it also works over a text connection. These preferences stay on each device. Task changes travel through your shared project files.
