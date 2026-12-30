"""Regression tests for incompatible recurrence dates (issue #8)."""

import unittest
from datetime import date, datetime
from pathlib import Path

from src.pyiCalendar import iCalendar


EXAMPLES = Path(__file__).parent / "examples/inputs/RFC5545"


class RecurrenceTypeTests(unittest.TestCase):
    def setUp(self):
        self.calendar = iCalendar()

    def occurrences(self, *properties):
        self.calendar.string_load("\r\n".join((
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//pyICSParser//EN",
            "BEGIN:VEVENT",
            "UID:recurrence-types",
            "DTSTAMP:20260101T000000Z",
            *properties,
            "END:VEVENT",
            "END:VCALENDAR",
        )))
        rows = self.calendar.get_event_instances("20260101", "20260107")
        return [row[0] for row in rows]

    def test_mismatched_rdates_in_calendar_example(self):
        example = EXAMPLES / "SCM5545_3.8.5.2_0.ics"
        self.calendar.string_load(example.read_text(encoding="utf-8"))
        rows = self.calendar.get_event_instances("20110401", "20160310")
        self.assertEqual([row[0] for row in rows], [datetime(2011, 4, 3, 17)])
        self.assertEqual(self.calendar.lSCM.count("3.8.5.2_0"), 5)

    def test_skip_only_incompatible_dates_in_timed_series(self):
        starts = self.occurrences(
            "DTSTART:20260101T120000Z",
            "RRULE:FREQ=DAILY;COUNT=2",
            "RDATE:20260102T120000Z,20260103,20260104T120000Z,20260108T120000Z",
        )
        self.assertEqual(starts, [datetime(2026, 1, d, 12) for d in (1, 2, 4)])
        self.assertEqual(self.calendar.lSCM.count("3.8.5.2_0"), 1)

    def test_all_day_event_with_separate_rdate_lines(self):
        starts = self.occurrences(
            "DTSTART;VALUE=DATE:20260101",
            "RDATE:20260102T120000Z",
            "RDATE;VALUE=DATE:20260103,20260104",
            "EXDATE;VALUE=DATE:20260103",
        )
        self.assertEqual(starts, [date(2026, 1, 1), date(2026, 1, 4)])
        self.assertEqual(self.calendar.lSCM.count("3.8.5.2_0"), 1)

    def test_floating_start_with_date_only_rdate(self):
        starts = self.occurrences(
            "DTSTART:20260101T120000",
            "RDATE;VALUE=DATE:20260102",
        )
        self.assertEqual(starts, [datetime(2026, 1, 1, 12)])
        self.assertIn("3.8.5.2_0", self.calendar.lSCM)

    def test_incompatible_until_does_not_create_unbounded_rule(self):
        starts = self.occurrences(
            "DTSTART;VALUE=DATE:20260101",
            "RRULE:FREQ=DAILY;UNTIL=20260102T120000Z",
            "RDATE;VALUE=DATE:20260104",
        )
        self.assertEqual(starts, [date(2026, 1, 1), date(2026, 1, 4)])
        self.assertIn("3.3.10_6b", self.calendar.lSCM)

    def test_timed_event_with_date_only_until(self):
        starts = self.occurrences(
            "DTSTART:20260101T120000Z",
            "RRULE:FREQ=DAILY;UNTIL=20260103",
        )
        self.assertEqual(starts, [datetime(2026, 1, 1, 12)])
        self.assertIn("3.3.10_6b", self.calendar.lSCM)

    def test_matching_until_remains_inclusive(self):
        starts = self.occurrences(
            "DTSTART:20260101T120000Z",
            "RRULE:FREQ=DAILY;UNTIL=20260103T120000Z",
        )
        self.assertEqual(starts, [datetime(2026, 1, d, 12) for d in (1, 2, 3)])
        self.assertNotIn("3.3.10_6b", self.calendar.lSCM)

    def test_period_example_keeps_time_zones_and_overrides_duplicates(self):
        example = EXAMPLES / "SCM5545_5.2_1.ics"
        self.calendar.string_load(example.read_text(encoding="utf-8"))
        rows = self.calendar.get_event_instances("20050401", "20050430")
        self.assertEqual(
            [row[0].isoformat() for row in rows],
            [f"2005-04-{day}T10:00:00+00:00" for day in range(11, 16)],
        )
        self.assertNotIn("3.8.5.2_0", self.calendar.lSCM)

    def test_bad_rdate_between_period_and_regular_rdate(self):
        starts = self.occurrences(
            "DTSTART:20260101T120000Z",
            "RDATE;VALUE=PERIOD:20260103T120000Z/20260103T130000Z",
            "RDATE;VALUE=DATE:20260104",
            "RDATE:20260102T120000Z",
        )
        self.assertEqual([start.day for start in starts], [1, 2, 3])
        self.assertEqual(self.calendar.lSCM.count("3.8.5.2_0"), 1)
