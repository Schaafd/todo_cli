# Connect Apple Reminders

Pair one Task Zen project with one Reminders list. Finishing a task on either side updates the other. You can pair from the app on iPhone, Duo, iPad or Mac for free. If you also use iCloud Drive, pick just one device to exchange updates with each Reminders list.

## Pair a project and list

For a first test, use a new project and an empty private list. Pairing exchanges the **whole project and list**, including completed items. Anyone sharing the list can see exported details. [Back up existing tasks](files.md#save-a-copy) before connecting two populated collections.

1. In **Portals → Projects**, create a project named **Walks**. Open it and add one task, **Pack the map**. In Apple Reminders, create a list named **Weekend walks**.
2. Open **… → Sync & backup**, or **Tasks → Sync & Backup** in the Mac app. Select **Choose a Reminders list**. Allow full access so Task Zen can read and write. It fetches task details only for the lists you select.
3. Set **Project** to **Walks** and **List** to **Weekend walks**. Check the account shown beside the list if two names match.
4. Tap **Preview two-way sync**. With the fresh example, expect one outgoing task and no incoming tasks. Check the titles and notes, then tap **Connect and sync**.

Look for **Reminders · Walks** directly above **Weekend walks**. Check **Linked tasks** and **Last exchange**. On other devices, use the same Drive folder without pairing the list again. If you use the separate Terminal connector, keep that list disconnected there too.

## Read the preview

| Label | What will happen |
| --- | --- |
| Incoming | Changes will travel from Reminders to Task Zen. |
| Outgoing | Changes will travel from Task Zen to Reminders. |
| Identical pairs | Matching items will link without creating another copy. |

For example, two unique matches and one extra Task Zen task should show **2 identical pairs** and **1 outgoing**. If several items could match the same task, give each pair a distinct title or due date on both sides. Try the preview again.

## Test both directions

1. In Reminders, check off **Pack the map**. Return to Task Zen, tap **Sync now** and look under **Completed**. If you are also using [iCloud Drive](icloud.md), wait for that exchange to finish.
2. In Task Zen, tap the check to reopen it. Tap its title, rename it **Pack the trail map** and **Save**. Check the open reminder for the same title.
3. In Task Zen, check off the renamed task. If you use Drive, try this on a second device. You can also press **r** and check it off in the linked Mac dashboard. Wait for the file to download, then choose **Sync now** on the device paired with Reminders. In Apple Reminders, show completed items and check the result.

Keep Task Zen open and online on the paired device while testing. A closed app or a pending iCloud download can delay the next exchange.

## Know what travels

| Field | Behavior |
| --- | --- |
| Title and notes | The description becomes the reminder note. [Styled text](writing.md#what-appears-on-other-devices) and URLs arrive as plain text. Photos and video files stay on the device. If there’s never been a shared description, additional notes can supply the text. Check the preview for private notes. |
| Day, time and alert | The due date and local time travel both ways. A single supported relative alarm can sync. Manage multiple, location-based or absolute alarms in Reminders. |
| Priority and completion | You can change priority, finish and reopen on either side. An unset Reminders priority reads as medium. |
| Task Zen details | Tags, pins, dependencies, parent links, manual order, estimates and other statuses stay in the workspace and its Markdown. New archived and cancelled tasks stay out of Reminders. |
| Repeats | Reminders keeps its native rules and URLs. A repeat created in Task Zen can create the next task when completion arrives from Reminders. Use one repeat rule per task. |

**Choose an alert**

You can choose **On time**, 5, 15 or 30 minutes early, 1 or 2 hours early, or 1 day, 2 days or a week early. A day-before alert for 4 PM stays at 4 PM local time even when the clocks change. Shorter alerts count elapsed minutes. For example, if clocks jump from 1:59 to 3:00 AM, a 30-minute alert for 3:15 AM fires at 1:45 AM.

If the optional Mac terminal connector reports a repeated hour, pick a different alert or use the paired Task Zen app. Keep just one pairing for the same project and list.

A missing linked item can prompt you to restore it or delete its other copy. Use **Compare fields** before choosing a version. If the preview is unexpected, cancel it and check both apps first.

## Change a pairing

To pause temporarily, switch off **Sync both ways**. This preserves the links. To fix a project paired to Inbox by mistake, locate **Reminders · Inbox**, tap **Disconnect list** in that section and leave the Drive folder connected.

Disconnecting keeps copies already on each side. Check them separately before reconnecting. Choose the intended project and list again and review the preview. For a linked task moving to a new project, disconnect its original list before moving it. Check whether the new list needs a copy.
