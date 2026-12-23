# Task Zen Plus

Open **… → Settings → Task Zen Plus**, or type `plus` in the app’s Terminal view. Both plans unlock the same features. You can use the free plan without signing in or starting a trial.

The last page of the welcome tour lets you continue for free or see Plus plans. If you skipped it, choose **Settings → Replay welcome**. Apple confirms eligibility for each offer.

![Sample U.S. prices in the welcome tour with Continue for free and See Plus plans or restore](../../ios/TaskZenGuide/images/Choose-free.jpg "Example with standard prices. Eligible accounts also see the seven-day offer before the renewal price.")

## Compare features

| Included for free | What Plus adds |
| --- | --- |
| Quick entry and multiple tasks | [Create subtasks and generate steps from text](organize.md#break-a-task-into-steps). |
| Projects, lists and manual sorting | [Boards](organize.md#move-cards-on-a-board) with five status columns. |
| Next 7 days, Activity and What fits? | [Week ahead](activity.md#look-at-next-week) with estimated time left and blocked work for each day. |
| Apple Reminders, manual import, export and local backups | [Task Zen iCloud Drive sync](icloud.md) with folder review, merging and conflict resolution. |
| Four Essentials scenes and all portal animations | [Seven more scene packs](scenes.md#browse-the-packs), including gradients and solid colors. |

Calm and Terminal modes, [row effects](effects.md), voice capture, the left or right layout, alerts, Focus, included music, Siri, Spotlight and widgets are free on supported devices. In a shell, `todo-zen --local tui` opens a free workspace. The independent `todo` command keeps its existing local features.

[Rescheduling](planning.md), Calendar, [formatted writing and media](writing.md) are free. Each [scene and sound pack](scenes.md#use-a-scene-and-sound-pack) is a separate $2.99 U.S. purchase. Buying a pack unlocks only that pack. It works without Plus and stays yours when a subscription ends.

## Plans and the seven-day trial

The US plans are **$4.99 per month** or **$49.99 per year**, billed for the full period. Check the price, renewal date and offer on Apple’s confirmation sheet before purchasing.

Eligible customers can choose **Start 7-day free trial**. It includes all Plus features and automatically renews at the price of the selected plan unless cancelled. Monthly and annual plans share [one introductory offer per eligible subscriber](https://developer.apple.com/help/app-store-connect/manage-subscriptions/set-up-introductory-offers-for-auto-renewable-subscriptions/). Switching plans or reinstalling won’t create a second trial.

> Using TestFlight? Confirm the test environment on Apple’s sheet. [TestFlight purchases](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testing-subscriptions-and-in-app-purchases-in-testflight) use Apple’s sandbox. Renewals run faster and a test purchase does not buy a live subscription.

## Restore a purchase

Open **Task Zen Plus → Restore Purchases** with the Apple Account you used to buy the plan. Wait for the restore to finish. The optional Task Zen profile is separate. If Apple shows an active subscription and Plus still appears locked, check the network, retry the restore and [get support](support.md#contact-support) before buying again.

## Use Plus in a Mac terminal

1. In the Apple app, confirm that **Task Zen Plus** shows an active plan. Open **Use in Terminal → Save purchase file**. Save the JSON somewhere private, outside your task folder.
2. On the Mac, type `todo-zen plus import` followed by a space. Drag the purchase file into that Terminal window and press Return. This is a different command from importing tasks.
3. Run `todo-zen plus`. Check the plan and end date before opening a [shared workspace](icloud.md#connect-a-mac). Delete the transfer file when you finish.

Only share this file with your own computer. It includes Apple purchase identifiers and dates. A copy can grant terminal access until the signed billing period ends. The terminal verifies it offline and needs a **new file after renewal**. An early refund may take until that expiry to appear in an offline terminal. Run `todo-zen plus forget` to clear local access. This leaves your tasks and billing alone.

**Testing in TestFlight?** Use `todo-zen-beta` for each command above if your tester Mac has the private launcher. Test purchases work only in this separate setup. Connect the phone to a separate **Task Zen Beta** folder for sample tasks. The public `todo-zen` command accepts retail purchases only.

## Manage or cancel

Open **Manage Subscription** in Task Zen Plus or **Settings → your name → Subscriptions** on your phone. Choose Task Zen and follow [Apple’s cancellation instructions](https://support.apple.com/en-us/118428). Cancel at least 24 hours before a trial ends if you don’t want it to renew. Deleting the app or local profile leaves billing active.

When access ends, **Folder sync paused** keeps your connection in place. Local changes stay on the device. Edit or finish existing steps, use Apple Reminders, or [export your tasks](files.md) at any time. You can’t add new steps or move them under another parent. Boards and Week ahead close. A free background appears in place of a saved Plus scene. Restore the plan to resume folder syncing and recover your saved look.

[Privacy policy](../../ios/TaskZenGuide/Privacy.md) · [Apple’s terms of use](https://www.apple.com/legal/internet-services/itunes/dev/stdeula/) · [Request a refund from Apple](https://reportaproblem.apple.com/)
