# Changelog

All notable changes to the Todo CLI project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## Public terminal and field guide

- The stable installer and Task Zen channel include `todo` and `todo-zen`. Your regular collection stays separate from the shared folder.
- The terminal can open an existing Mac companion. Native apps and signing tools are maintained separately.
- The [illustrated guide](https://schaafd.github.io/todo_cli/) and [support links](ios/TaskZenGuide/Support.md) stay public. To contribute, start with a fresh clone. Avoid pushing branches from an older checkout.

## 0.7.0 · Task updates

- Run `todo brief` for today, choose one of twelve lists or check a task by number. Add `--json` for a short summary without notes, attachments or custom fields.
- Set an open task to pending, in progress or blocked with `todo edit ID --status`. Use `todo pin ID --on` or `--off` to repeat a command safely.
- Terminal commands remain free. The Apple apps offer task automations for Siri and Shortcuts with Task Zen Plus in the private beta.

## 0.6.0 · Task Zen and the keyboard dashboard

- Press **:** to find an action. Switch projects, review a batch, plan overdue work, run a Focus timer and move cards across five statuses.
- Preview six import formats, keep compatible styles and alerts, save an independent calendar block and share project order across devices.
- All Terminal features are free in `todo` and `todo-zen`, including shared folder access, boards, Week ahead and subtasks. The Apple apps now require Plus for automatic iCloud Drive sync in both Calm and Terminal views.
- TestFlight purchases now follow the same product checks as the release. Each one-time pack needs its own purchase or restore.
- Prevent stale updates, restrict connected files and web access, and keep per-device settings and undo out of shared folders.
- Practice in the welcome tour or the [interactive guide](https://schaafd.github.io/todo_cli/start.html).

## Task Zen 1.5 · Private beta

### Controls and feedback

- Use the microphone to speak a task. Tap the music note to play or pause. A slash means soundscapes are off.
- Hold the Home Screen icon to add a task, speak a task, open Today or open Focus. The first launch offers a skippable tour with a free path and an eligibility check for the seven-day Plus trial.
- Put tasks on either side in a wide workspace. See the selected portal carry the current screen into the next one when changing lists, modes and boards.
- Choose a visual effect, sound and speed for Done, Delete and Blocked. [Try the controls and listen to the seven sounds](https://schaafd.github.io/todo_cli/effects.html).
- On Mac and in the terminal, use the new speech, music, list placement and task controls. Keep the desktop and phone on the same Markdown workspace.
- Preserve task titles during terminal edits and cancel a drag if a sync refresh replaces its target. Reject inconsistent widgets, recover invalid Focus timers and check Mac task revisions. Read the [security and reliability review](ios/TaskZenGuide/Audit.md).

### Planning and widgets

- Spread past-due tasks across quieter days, reschedule individual tasks and propose a separate event in Apple Calendar.
- Style titles and descriptions, preview links and attach local photos or videos. Try the three themed sound and background packs in the private beta.
- Add a Home Screen widget or assign Speak to Task Zen to the Action Button. Widget titles start hidden.

### Workspace and purchasing

- Hide task content in the app switcher. Choose neutral task alerts and an optional alert when a Focus timer finishes.
- Open Activity → Week ahead with Plus to compare estimated time left, unestimated tasks and blocked work. What fits? now subtracts logged minutes. Activity shows labelled daily counts at accessibility text sizes.
- Undo a snapshot restore without writing the restored data to linked services. Check folder and import limits before reading files. Stop when two unlinked tasks could match the same reminder.
- Check current prices and trial eligibility again at checkout. Show subscription status, recovery options and direct links to [support](ios/TaskZenGuide/Support.md) and [privacy](ios/TaskZenGuide/Privacy.md).
- Add 13-inch iPad automation, dependency checks and a protected store staging process. The public product page and both subscription review screens can be regenerated from tested sample data.

### Desktop companions

- Keep web backups in the selected profile. Restore matching projects together, retain a safety copy and reject repeated task numbers across projects.
- Limit the local web interface to same-origin browser requests. Cache only static assets and avoid repeating writes after a lost reply.
- Require a fresh sign-in for the optional web services. Isolate their account stores, retire shared defaults and invalidate sessions on logout or refresh. [Upgrade notes](docs/PWA_SETUP.md#optional-web-services)

## Task Zen 1.4 · Private beta

- Reveal the next background inside the ripple or when it settles. Mark completions with a stroke and optional Check chime. Keep today’s finished tasks visible by choice.
- Start, pause and resume Focus from the dial. Save selected Music tracks and Apple Music or Spotify links.
- Preview and exchange CSV, JSON, Markdown, plain text and iCalendar task files. Preserve fractional completion timestamps between the CLI, Reminders and Task Zen.

## Task Zen 1.3 · Private beta

- See a falling drop, refraction and slower portal transitions. Choose a pace and preview it before switching lists.
- Choose the Reminders project explicitly before pairing. Keep the original completion date when exporting an already finished task.

## Task Zen 1.2 · iPhone and iPhone Duo beta

- Switch views faster with three widely spaced tidal crests and smoother refraction. Use native Liquid Glass controls on iOS 26 and newer, with accessible fallbacks.
- Play offline music in Silent Mode, blend six classical recordings or four original scores with six nature tracks, set a sleep timer and choose from three completion chimes. [Recording credits](ios/TaskZenGuide/Sound.md)
- Use seven Siri and Shortcuts actions. Turn on Spotlight to search open tasks by title or project, open a result or continue searching in the app.
- Create an optional on-device profile with Sign in with Apple. Pick a display name and Home list, sign out or delete the profile independently of task data.
- Eligible US customers can try Plus free for seven days on either plan. StoreKit checks eligibility across the subscription group. [Beta testing guide](ios/TaskZenGuide/TestFlight.md)

## [0.5.0] - Task Zen beta

- [Connect a local MCP client](docs/TaskZenSearch.md#local-mcp-server) to `todo` or `todo-zen` over stdio. Use 19 read-only tools or all 41 tools for reversible batches, nested subtasks, board ordering, focus sessions, reports and recurring schedules with previews.
- Install [Task Zen Search](docs/TaskZenSearch.md#mac-search) on macOS 14 or newer. Capture selected text from other apps. With an Apple Development identity, enable four Mac Siri and Shortcuts actions to add, find, open and complete tasks. Spotlight indexing is optional.
- Keep child IDs in a consistent order when reloading projects, so moving or undoing subtask edits works across platforms.

## Task Zen 1.1 · iPhone and iPhone Duo beta

- Switch projects and lists with Prism warp, Vortex, Tidal ripple, Soft fade or Off. Choose a scene for each list or project. Reduce Motion takes precedence.
- Enter times and alerts in plain English, review pasted lists, schedule local notifications and exchange supported alarms with Apple Reminders.
- Use the free Manual sort with drag handles, keyboard moves and undo. Task Zen Plus adds 23 backgrounds, subtask creation and status boards. The US plans are $4.99 monthly and $49.99 annually.
- [Try the three-way sync check](ios/TaskZenGuide/TestFlight.md) and [read the new controls](ios/TaskZenGuide/README.md).

## [0.4.0] - Task Zen beta

- Install `todo-zen` alongside `todo` for an isolated iCloud Drive workspace with automatic dashboard reload.
- Keep titles intact when they start with “Schedule” or include a location. Recognize dates such as “the day after tomorrow”, delays in minutes or hours and “tonight” in both the CLI and iPhone app.
- Capture due times and alerts in natural language, edit them in the dashboard or use `--at` and `--remind`. Read, edit and undo without losing Task Zen fields.
- Choose `--sort manual` or press `s` in the dashboard for Task Zen ordering. Use Shift+↑ or Shift+↓ and undo across projects.
- Exchange schedules with the iPhone app and Apple Reminders. Keep the original profile separate when installing, updating and uninstalling.
- Edit a shared schedule in the local web dashboard and see all five board states in manual order. Preserve wall-clock times, alert choices and existing task links through legacy server edits. Fix the original TodoCLI client’s offline dates and date clearing.

## [0.3.0] - Unreleased

### Terminal and commands

- Open `todo` for a daily agenda with a compact splash, or `todo tui` for a live workspace. Use `?` for keys, `a` to capture, `/` to filter, Space to finish and `u` to undo.
- Switch between nine views, inspect long notes, stage subtasks and edit dates with the keyboard. Narrow panes keep the task and current selection visible.
- Check the active profile with `todo info`. Discover commands with `todo -h` or `todo help COMMAND`. Added short aliases, plain output, structured task and dashboard data, accessible color choices and a [command guide](docs/commands.md).
- Load command implementations on demand, draw visible rows and avoid repeated scans during reporting. See [startup measurements](docs/performance_baseline.md).

### Reliability and data

- Protect task identities and metadata across local Markdown, the dashboard and the local API. Reject ambiguous IDs, stale saves, invalid profiles and conflicting restores.
- Correct date boundaries, query grouping, recurrence, undo, dependencies, backup verification, notification timing, focus history and report calculations.
- Improve all eight export formats, calendar exchange, provider pagination, conflict handling and local folder and Git sync. Omitted listings no longer trigger automatic deletion.
- Avoid replacing credentials on failed connection checks. Preserve a selected profile across development server reloads.

### Installation and upgrades

- [Install from GitHub](INSTALLATION.md#install-on-macos-or-linux) with one command. A checkout also supports `./install.sh`, `./install.sh update` and `./install.sh uninstall`. The installer leaves task data and shell startup files in place. The wheel now includes themes, terminal styles and web assets.
- Read the [installation guide](INSTALLATION.md) before upgrading. The first edit normalizes older Markdown. Keep a separate copy if you may return to a previous build.
- `todo list` shows up to 50 open tasks. Use `todo list --all --limit 0 --json` for all records. The [review](docs/TERMINAL_REVIEW.md) covers migration considerations and verification.

## [0.2.0] - 2026-03-20

### 🚀 New Features

#### Customizable Dashboard Widgets
- Rich terminal renderer for all widget types: metric, gauge, sparkline, bar/pie charts, tables, lists, progress bars
- CLI command group `dashboard-mgr` with subcommands: show, create, list, add-widget, remove-widget, delete, reset, templates
- Four dashboard templates: Productivity, Project Manager, Time Tracking, Minimal
- REST API endpoints for dashboard CRUD and widget data refresh

#### Voice Input (Speech-to-Task)
- `todo voice add` — record and create tasks from speech
- `todo voice status` — check voice backend availability
- `todo voice test` — test recording/transcription
- Local transcription via Vosk (offline, optional `voice` dependency group)
- Cloud transcription via OpenAI Whisper API (optional `voice-cloud` dependency group)
- Web Speech API integration in PWA with microphone button

#### Third-Party Integrations
- **GitHub Issues sync adapter** — bidirectional sync mapping issues to todos (title, labels→tags, milestones→projects, assignees, state→status, body→description, priority via labels)
- **Jira sync adapter** — bidirectional sync via REST v3 (summary, description, priority, labels→tags, sprint→project, status transitions, assignees)
- **Slack integration plugin** — event-driven notifications for task completion/creation, daily summaries with Block Kit formatting, `/todo` message parsing

#### Complete Sync Provider Coverage
- **Notion adapter** — sync with Notion databases (title, status, priority, tags, due date, assignee, description, project properties)
- **Microsoft Todo adapter** — sync via Microsoft Graph API (title, body, importance, status, due date, categories)
- **Google Tasks adapter** — sync via Google Tasks API (title, notes, due date, status; priority/tags stored as metadata)
- **TickTick adapter** — sync via TickTick Open API (experimental; title, content, priority, tags, due date, status, project)

### 🛠️ Improvements

#### Dependency Updates & Performance
- Upgraded all 57 dependencies to latest versions (FastAPI 0.115→0.135, Pydantic 2.11→2.12, pytest 8→9, etc.)
- Removed duplicate `itsdangerous` and `python-multipart` entries
- Widened FastAPI and httpx version ranges for easier future upgrades
- Lazy-loaded heavy CLI service imports (analytics, recommendations, query engine, export, notifications) for faster startup
- Removed unused sync imports from CLI module
- Enabled deprecation warnings in pytest
- Fixed mypy `follow_imports` from "skip" to "normal"

#### Configuration
- Added dashboard config fields (default layout, auto-refresh, refresh interval)
- Added voice input config fields (provider, language, model path, duration)
- Added Slack integration config fields (channel, notification preferences)
- Sensitive credentials (API keys, tokens) excluded from YAML serialization

#### AI/LLM Integration
- `AIProvider` ABC with `OpenAIProvider` (cloud) and `OllamaProvider` (local) backends
- `TaskAIAssistant`: suggest next task, auto-categorize, smart natural language queries, summarize tasks
- `AIInsightsDataSource` for dashboard widgets
- CLI commands: `ai suggest`, `ai ask`, `ai categorize`, `ai summary`, `ai status`
- 5 REST API endpoints for AI features
- Optional dependency groups: `ai` (openai), `ai-local` (ollama)

#### Pomodoro Focus Timer
- `PomodoroTimer` state machine: idle → focus → short break → focus → ... → long break
- Session tracking with JSON persistence, statistics (streaks, daily totals, averages)
- CLI: `focus start [TASK_ID]` with Rich Live countdown + progress bar, `focus break`, `focus stats`, `focus history`, `focus config`
- PWA circular SVG timer component with API integration
- 7 REST API endpoints for timer control and statistics

#### Collaboration
- `CollaborationDB`: SQLite storage for shared projects, members, activity feed, comments, task assignments
- `CollaborationManager`: role-based permission checking (owner > admin > editor > viewer)
- `RealtimeManager`: WebSocket connection tracking, project subscriptions, broadcasts
- CLI: `collab share`, `collab invite`, `collab members`, `collab activity`, `collab comment`, `collab assign`, `collab projects`
- 11 REST API endpoints + WebSocket endpoint `/ws/{user_id}`

#### iOS App (SwiftUI)
- Native iOS 17+ app with flat material design
- Quick Add: floating action button + always-visible quick add bar with spring animations
- Quick Access: Today/Overdue/Pinned sections, swipe gestures, instant search
- Personalization: 10 accent colors, light/dark/system modes, compact/comfortable density
- Focus Timer: circular pomodoro timer with session tracking
- Full REST API integration with configurable backend URL
- 24 Swift source files, Xcode project, asset catalogs

### 📊 Testing
- Test count: 173 → 705 (532 new tests)
- New test coverage: dashboards (35), voice input (24), Slack plugin (27), GitHub Issues (37), Jira (42), Notion (34), Microsoft Todo (41), Google Tasks (46), TickTick (36), AI assistant (30), Pomodoro (28), Collaboration (54), iOS API compat (14)

## [Unreleased]

### 🛠️ Fixes
- Adjusted weekly analytics calculations to use a rolling seven-day window so completion rates reflect the most recent tasks.
- Swapped the local httpx shim for the real `httpx` dependency with an upper bound to match FastAPI's test client expectations.
- Added missing web dependencies (`itsdangerous`, `python-multipart`) required for authentication and form handling routes.

## [0.1.1] - 2025-09-20

### 🚀 Major Improvements

#### App Sync Setup Reliability
- **Fixed critical setup hang issue** that could cause `todo app-sync setup` to freeze indefinitely
- **Added robust timeout handling** with configurable timeout values (default 60s, customizable via `--timeout`)
- **Improved interactive/non-interactive mode detection** - automatically detects terminal environments
- **Enhanced error handling** with graceful KeyboardInterrupt handling and clear error messages

#### Configuration System Overhaul  
- **Resolved YAML enum serialization issues** - enums now properly serialize to/from strings instead of Python objects
- **Fixed "No providers configured" bug** - AppSyncManager now correctly loads configured providers on initialization
- **Added backward compatibility** for existing configuration files with automatic migration
- **Improved configuration validation** with better error reporting

#### Enhanced Diagnostics and Troubleshooting
- **New `app-sync doctor` command** - comprehensive diagnostic tool for troubleshooting sync issues
  - Validates environment, configuration, credentials, and network connectivity
  - Provides actionable remediation suggestions
  - Checks both environment variables and keyring storage for tokens
- **Enhanced debug logging** throughout the app-sync system
- **Improved error messages** with specific guidance for common issues

### 🛠️ New Features

#### Command Line Interface
- **New setup options:**
  - `--skip-mapping` - Skip interactive project mapping for faster setup
  - `--timeout N` - Set custom timeout for network operations (default: 60 seconds)
  - `--no-interactive` - Force non-interactive mode (also auto-detected)
  - `--debug` - Enable detailed debug logging for troubleshooting

#### Environment Variable Support  
- **Full support for `TODOIST_API_TOKEN`** environment variable
- **Automatic fallback chain:** environment variable → command line flag → interactive prompt → keyring storage
- **Non-interactive automation** - perfect for CI/CD and scripted environments

### 🔧 Technical Improvements

#### Testing Infrastructure
- **Added comprehensive test suite** with 16 new tests covering:
  - App-sync models and enum functionality
  - Environment detection (interactive vs non-interactive)
  - Configuration directory and file handling
  - CLI command availability and import verification
  - Doctor command diagnostic components
- **Configured pytest** with proper settings, coverage reporting, and CI integration
- **Added GitHub Actions workflow** for automated testing on multiple Python versions
- **Test dependencies:** pytest-cov, pytest-mock, responses, respx for comprehensive mocking

#### Code Quality
- **Enhanced type safety** throughout the app-sync codebase
- **Improved error handling** with proper exception propagation
- **Better separation of concerns** between configuration, credentials, and sync logic
- **Consistent logging patterns** with structured debug information

### 📚 Documentation

#### User-Facing Documentation
- **Comprehensive troubleshooting guide** (`docs/troubleshooting-sync.md`) covering:
  - Common symptoms and quick fixes (setup hangs, authentication issues, network problems)
  - Step-by-step diagnostic procedures with copy-paste commands
  - Advanced recovery techniques including complete reset procedures
  - Professional issue reporting template with required debugging information
  - Prevention tips and maintenance best practices
- **Updated README** with troubleshooting guide link and quick health check commands
- **Enhanced command help text** with better descriptions and examples

### 🐛 Bug Fixes

#### Setup and Configuration
- **Fixed indefinite hang during interactive project mapping** - now has timeout and skip options
- **Resolved enum serialization in YAML config files** - no more Python object tags in config
- **Fixed AppSyncManager not loading configured providers** - status commands now work correctly
- **Improved keyring integration** with proper fallback to environment variables

#### Error Handling
- **Fixed timeout errors in non-interactive environments** - better environment detection
- **Improved network error handling** with retries and clear error messages  
- **Fixed authentication token validation** - better error reporting for invalid tokens
- **Enhanced configuration loading** - handles corrupt config files gracefully

### ⚡ Performance

- **Reduced setup time** with `--skip-mapping` option for users who don't need project mapping
- **Better timeout handling** prevents indefinite waits
- **Improved configuration loading** with lazy initialization where appropriate

### 🔒 Security

- **Enhanced credential security** - tokens never exposed in logs or error messages
- **Improved keyring integration** with secure fallback mechanisms
- **Better environment variable handling** with proper masking in debug output

### 💻 Developer Experience

- **Comprehensive test coverage** prevents regressions of the fixed issues
- **Improved debugging tools** with the new doctor command
- **Enhanced error messages** with actionable guidance
- **Better development workflow** with automated testing in CI

### 🎯 Migration Notes

#### For Existing Users
- **No breaking changes** - all existing configurations continue to work
- **Automatic config migration** - old YAML files with Python object serialization are handled gracefully
- **Recommended actions:**
  ```bash
  # Verify your setup is working correctly
  uv run todo app-sync doctor
  
  # Check status (should now show configured providers)
  uv run todo app-sync status
  
  # If you experience issues, see the troubleshooting guide
  # docs/troubleshooting-sync.md
  ```

#### For New Users
- **Setup is now more reliable** - use the new options for better experience:
  ```bash
  # Quick setup without project mapping
  export TODOIST_API_TOKEN="your_token"
  uv run todo app-sync setup todoist --skip-mapping
  
  # Verify everything is working
  uv run todo app-sync doctor
  ```

### 🙏 Acknowledgments

This release significantly improves the reliability and user experience of the app-sync functionality. The improvements are based on:
- Thorough analysis of setup hang issues
- Enhanced error handling and timeout management  
- Comprehensive testing to prevent regressions
- User-focused troubleshooting and documentation improvements

---

## [0.1.0] - 2025-09-16

### 🚀 Initial Release

#### Core Features
- **Full-featured todo management** with rich data models (40+ fields per task)
- **Advanced natural language parsing** - extract metadata from plain text
- **Multi-app synchronization** with Todoist integration
- **Project and context management** with flexible organization
- **Smart search and filtering** with query shortcuts
- **Export system** supporting multiple formats (JSON, CSV, Markdown, HTML, PDF, iCal, YAML)
- **Notification system** with desktop and email notifications
- **Calendar integration** with bidirectional sync capabilities
- **Recurring tasks** with intelligent pattern recognition

#### App Synchronization
- **Todoist adapter** with full bidirectional sync
- **Project and label mapping** between Todo CLI and external apps
- **Conflict resolution engine** with multiple strategies
- **Secure credential management** using system keyring
- **CLI commands** for complete sync management

#### Architecture
- **Clean, extensible architecture** with type safety throughout
- **Adapter pattern** for external app integrations
- **Robust storage system** using Markdown + YAML
- **Comprehensive configuration system** with YAML-based settings

#### Developer Experience
- **Modern Python tooling** with uv for dependency management
- **Comprehensive test suite** with pytest
- **Rich CLI interface** using Rich library for enhanced UX
- **Professional code quality** with type hints and clean architecture

---

For more details on any release, see the [GitHub releases page](https://github.com/Schaafd/todo_cli/releases).
