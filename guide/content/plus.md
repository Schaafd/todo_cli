# Task Zen Plus

Open **… → Settings → Task Zen Plus**, or type `plus` in the app’s Terminal view. Both plans unlock the same features. You can use the free plan without signing in or starting a trial.

The last page of the welcome tour lets you continue for free or see Plus plans. If you skipped it, choose **Settings → Replay welcome**. Apple confirms eligibility for each offer.

![Sample U.S. prices in the welcome tour with Continue for free and See Plus plans or restore](../../ios/TaskZenGuide/images/Choose-free.jpg "Example with standard prices. Eligible accounts also see the seven-day offer before the renewal price.")

## Compare features

| Included for free | What Plus adds |
| --- | --- |
| In-app microphone, widgets, Control Center and Spotlight | [Task automations for Siri, Shortcuts and the Action Button](siri.md), including interactive updates on supported devices. |
| Quick entry and multiple tasks | [Create subtasks and generate steps from text](organize.md#break-a-task-into-steps). |
| Projects, lists and manual sorting | [Boards](organize.md#move-cards-on-a-board) with five status columns. |
| Next 7 days, Activity and What fits? | [Week ahead](activity.md#look-at-next-week) with estimated time left and blocked work for each day. |
| Apple Reminders, manual import, export and local backups | [Task Zen iCloud Drive sync](icloud.md) with folder review, merging and conflict resolution. |
| Four Essentials scenes and all portal animations | [Seven more scene packs](scenes.md#browse-the-packs), including gradients and solid colors. |

Calm and Terminal are two views in the Apple app. The same plan works in both. [Row effects](effects.md), voice capture, the left or right layout, alerts, Focus, included music, Spotlight and widgets are free on supported devices. If Plus ends, saved task automations pause. Your lists and saved shortcuts remain in place.

[Rescheduling](planning.md), Calendar, [formatted writing and media](writing.md) are free. Each [scene and sound pack](scenes.md#use-a-scene-and-sound-pack) is a separate $2.99 U.S. purchase. Buying a pack unlocks only that pack. It works without Plus and stays yours when a subscription ends.

## Plans and the seven-day trial

The US plans are **$4.99 per month** or **$49.99 per year**, billed for the full period. Check the price, renewal date and offer on Apple’s confirmation sheet before purchasing.

Eligible customers can choose **Start 7-day free trial**. It includes all Plus features and automatically renews at the price of the selected plan unless cancelled. Monthly and annual plans share [one introductory offer per eligible subscriber](https://developer.apple.com/help/app-store-connect/manage-subscriptions/set-up-introductory-offers-for-auto-renewable-subscriptions/). Switching plans or reinstalling won’t create a second trial.

## Restore a purchase

Already paid on another device? Open Task Zen on the device where you want access. Use the **same Apple Account for purchases**. You can leave your Task Zen profile signed out.

1. Open **… → Settings**. Choose **Task Zen Plus** or **Scene & sound packs**.
2. Select **Restore Purchases** once. Either shop checks your active Plus plan and all your purchased packs together. You don’t need to run it in both.
3. Check the result. An active trial or subscription appears in **Task Zen Plus**. A pack you own shows **Purchased** with full tracks and scenes in [Scene & sound packs](scenes.md#use-a-scene-and-sound-pack).

For example, if you bought Monthly and Rainlit Kyoto on iPhone, restore once on Mac. If Monthly expires, Kyoto still works. Alpine Air and Cosmic Drift remain previews unless you bought them separately.

Restoring purchases leaves your tasks alone. To recover a previous copy of your tasks, [restore a workspace](recovery.md#restore-a-workspace) instead.

## If checkout is paused

Keep the app installed. **Do not buy again** while a purchase is missing. You can keep working on local tasks.

- **Still checking with Apple** means the request is in progress. Check for an Apple sign-in prompt. Only enter credentials in Apple’s own prompt.
- **Waiting for Apple** means you can close the shop. Leave Task Zen running. Both shops update automatically when Apple replies.
- **Checkout is paused** or **Apple couldn’t verify all your purchases** means Task Zen has paused new purchases. If Task Zen asks you to try again, check your connection and the Apple Account used for purchases. Choose **Restore Purchases** once.
- **No active Plus plan found** can mean a trial ended. Check [your subscriptions](https://apps.apple.com/account/subscriptions) and the Apple Account used for the purchase. A pack alone doesn’t include a subscription.

If the problem continues, [contact support](support.md#contact-support). Include the message, app version and device. Keep your receipt and Apple Account details private. [Apple’s restore instructions](https://support.apple.com/en-us/108096) cover other purchase issues.

## Purchases in TestFlight

[TestFlight purchases](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testing-subscriptions-and-in-app-purchases-in-testflight/) use Apple’s sandbox. To check a beta purchase on another device, open the TestFlight build there and [restore](#restore-a-purchase) with the same purchase account. Listening to a 15-second sample is free.

Test subscriptions renew faster and can expire during a beta. Test purchases stay separate from App Store purchases. If you are testing a new purchase, confirm that Apple’s sheet says it’s for testing with no charge. Stop if it shows a real charge.

## Free Terminal commands

Using a keyboard in the Terminal app on your computer? [Install the commands](mac.md#install-or-update). Every feature in `todo` and `todo-zen` is free, including boards, subtasks, Week ahead and editing files in an iCloud Drive folder. No account, subscription or purchase transfer is needed.

| I want to… | Try this |
| --- | --- |
| Try a board on this Mac | Run `todo-zen --local tui` and press **b**. Press **w** for Week ahead. |
| Use the same folder as my phone | [Connect your folder](icloud.md#connect-a-mac) with Plus in the Apple app. In Terminal, check `todo-zen info`, then run `todo-zen tui`. |
| Move tasks once for free | [Export and import a copy](files.md). Check the preview before saving. |

In the **Apple app’s Terminal view**, type `plus` to see your plan. The shell commands above run on your computer.

## Manage or cancel

Open **Manage Subscription** in Task Zen Plus or **Settings → your name → Subscriptions** on your phone. Choose Task Zen and follow [Apple’s cancellation instructions](https://support.apple.com/en-us/118428). Cancel at least 24 hours before a trial ends if you don’t want it to renew. Deleting the app or local profile leaves billing active.

When access ends, **Folder sync paused** keeps your connection in place. Local changes stay on the device. Edit or finish existing steps, use Apple Reminders, or [export your tasks](files.md) at any time. You can’t add new steps or move them under another parent. Boards and Week ahead close. A free background appears in place of a saved Plus scene. Restore the plan to resume folder syncing and recover your saved look.

[Privacy policy](../../ios/TaskZenGuide/Privacy.md) · [Apple’s terms of use](https://www.apple.com/legal/internet-services/itunes/dev/stdeula/) · [Request a refund from Apple](https://reportaproblem.apple.com/)
