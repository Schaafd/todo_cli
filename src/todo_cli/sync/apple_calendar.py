"""Native Calendar transport. Use the same UID and conflict rules as file calendars."""

import json
import subprocess
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

from icalendar import Calendar, Event

from .calendar_integration import CalendarEvent
from .file_calendar import _event_hash, _time, reconcile_events

# Read arguments from a private file. No task or calendar text is executable code.
_SCRIPT = r"""
function run(argv) {
    ObjC.import('Foundation')
    const input = $.NSString.stringWithContentsOfFileEncodingError(argv[0], $.NSUTF8StringEncoding, null)
    const request = JSON.parse(ObjC.unwrap(input))
    const app = Application('Calendar')
    const matches = app.calendars.whose({name: request.name})()
    if (matches.length !== 1) throw Error('Choose one uniquely named calendar')
    const cal = matches[0]
    function day(d) {
        return [d.getFullYear(), ('0' + (d.getMonth() + 1)).slice(-2), ('0' + d.getDate()).slice(-2)].join('-')
    }
    function stamp(v) {
        return v.length === 10 ? new Date(v + 'T00:00:00') : new Date(v)
    }
    function row(e) {
        const allDay = e.alldayEvent()
        const start = e.startDate(), end = e.endDate()
        return {uid:e.uid(),title:e.summary() || 'Untitled event',description:e.description() || '',
                start:allDay ? day(start) : start.toISOString(),end:allDay ? day(end) : end.toISOString(),
                allDay:allDay,location:e.location() || '',modified:e.stampDate().toISOString()}
    }
    if (request.command === 'read') {
        const events = cal.events()
        return JSON.stringify(events.filter(e => !e.recurrence() && e.status() !== 'cancelled').map(row))
    }
    if (request.command !== 'write' || !cal.writable()) throw Error('Calendar is not writable')
    return JSON.stringify(request.changes.map(change => {
        const fields = {summary:change.title,description:change.description,location:change.location,
                        startDate:stamp(change.start),endDate:stamp(change.end),alldayEvent:change.allDay}
        let ev
        if (change.uid) {
            const found = cal.events.whose({uid:change.uid})()
            if (found.length !== 1 || found[0].recurrence()) throw Error('Event changed. Sync again.')
            ev = found[0]
            if (change.expected && ev.stampDate().toISOString() !== change.expected) throw Error('Event changed. Sync again.')
            ev.properties = fields
        } else {
            ev = app.Event(fields)
            cal.events.push(ev)
        }
        return row(ev)
    }))
}
"""


def exchange(name, command, changes):
    with tempfile.TemporaryDirectory(prefix="todo-calendar-") as temp:
        path = Path(temp, "request.json")
        path.write_text(json.dumps({"name": name, "command": command, "changes": changes}), encoding="utf-8")
        result = subprocess.run(
            ["/usr/bin/osascript", "-l", "JavaScript", "-e", _SCRIPT, str(path)],
            timeout=90,
            capture_output=True,
            text=True,
        )
    if result.returncode:
        raise ValueError("Calendar could not complete the request. Check its name, permissions and write access.")
    rows = json.loads(result.stdout)
    if not isinstance(rows, list):
        raise ValueError("Unexpected response from Calendar.")
    return rows


def _component(row):
    event = Event()
    event.add("uid", row["uid"])
    event.add("summary", row["title"])
    for key in ("description", "location"):
        if row.get(key):
            event.add(key, row[key])
    parse = date.fromisoformat if row["allDay"] else datetime.fromisoformat
    event.add("dtstart", parse(row["start"]))
    event.add("dtend", parse(row["end"]))
    event.add("last-modified", datetime.fromisoformat(row["modified"]))
    return event


def as_calendar_event(row):
    return _model(_component(row))


def _model(event):
    start = event.decoded("dtstart")
    all_day = not isinstance(start, datetime)
    end = event.decoded("dtend") if "dtend" in event else start + timedelta(hours=1)
    return CalendarEvent(
        uid=str(event["uid"]),
        title=str(event["summary"]),
        all_day=all_day,
        start_time=_time(start),
        end_time=_time(end),
        description=str(event.get("description", "")),
        location=str(event.get("location", "")),
        modified=_time(event.decoded("last-modified")),
    )


def native_row(event, existing):
    start = event.start_time
    end = event.end_time or start + timedelta(hours=1)
    if event.all_day:
        start, end = start.date(), start.date() + timedelta(days=1)
    return {
        "uid": existing["uid"] if existing else None,
        "expected": existing["modified"] if existing else None,
        "title": event.title,
        "description": event.description,
        "location": event.location,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "allDay": event.all_day,
    }


def sync_apple(storage, adapter, mappings, eligible):
    calendar = Calendar()
    existing = {}
    for row in adapter.exchange("read"):
        existing[row["uid"]] = row
        calendar.add_component(_component(row))

    def save(changes):
        models = [_model(event) for event in changes]
        sent = [native_row(model, existing.get(model.uid)) for model in models]
        received = adapter.exchange("write", sent)
        if len(received) != len(sent):
            raise ValueError("Calendar returned an incomplete response. Review the calendar before retrying.")
        for model, row in zip(models, received, strict=True):
            # Calendar assigns the definitive UID and modification time on creation.
            link = mappings.pop(model.uid)
            link["event"] = _event_hash(_component(row))
            mappings[row["uid"]] = link

    return reconcile_events(storage, adapter.config, mappings, eligible, calendar, save)
