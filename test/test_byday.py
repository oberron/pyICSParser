"""Regression tests for numeric BYDAY values (RFC 5545, section 3.3.10)."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.pyiCalendar import iCalendar


def calendar_text(rule):
    return (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Example//Calendar//EN\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:byday@example.com\r\n"
        "DTSTAMP:20251231T120000Z\r\n"
        "DTSTART:20260105T120000Z\r\n"
        "RRULE:" + rule + "\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )


class ByDayTests(unittest.TestCase):
    def assert_invalid_byday(self, rule):
        calendar = iCalendar()
        self.assertFalse(calendar.isCalendarStringCompliant(calendar_text(rule), False))
        self.assertEqual(calendar.lSCM, ["3.3.10_11"])
        self.assertEqual(calendar.dSCM, {8: ["3.3.10_11"]})

    def test_numeric_weekdays_require_monthly_or_yearly_frequency(self):
        for freq in ("SECONDLY", "MINUTELY", "HOURLY", "DAILY", "WEEKLY"):
            with self.subTest(freq=freq):
                self.assert_invalid_byday("FREQ=" + freq + ";BYDAY=1MO")

    def test_any_ordinal_in_the_list_counts(self):
        for days in ("MO,-1FR", "+2TU,WE", "MO,+1MO,-1MO"):
            with self.subTest(days=days):
                self.assert_invalid_byday("FREQ=WEEKLY;BYDAY=" + days)

    def test_yearly_ordinal_conflicts_with_week_number_in_either_order(self):
        self.assert_invalid_byday("FREQ=YEARLY;BYWEEKNO=1;BYDAY=MO,-1FR")
        self.assert_invalid_byday("FREQ=YEARLY;BYDAY=+1MO;BYWEEKNO=-1")

    def test_permitted_combinations(self):
        for rule in ("FREQ=MONTHLY;BYDAY=+1MO,-1FR",
                     "FREQ=YEARLY;BYDAY=1MO",
                     "FREQ=YEARLY;BYMONTH=1;BYDAY=-1FR",
                     "FREQ=YEARLY;BYWEEKNO=1;BYDAY=MO,TU",
                     "FREQ=WEEKLY;BYDAY=MO,FR"):
            with self.subTest(rule=rule):
                self.assertTrue(iCalendar().isCalendarStringCompliant(calendar_text(rule), False))

    def test_calendar_loads_do_not_share_warnings(self):
        calendar = iCalendar()
        self.assertFalse(calendar.isCalendarStringCompliant(
            calendar_text("FREQ=DAILY;BYDAY=+1MO"), False))
        self.assertTrue(calendar.isCalendarStringCompliant(
            calendar_text("FREQ=MONTHLY;BYDAY=+1MO")))
        self.assertEqual(calendar.dSCM, {})

    def test_file_preserves_crlf_and_reports_invalid_ordinals(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "event.ics"
            path.write_bytes(calendar_text("FREQ=MONTHLY;BYDAY=1MO").encode())
            calendar = iCalendar()
            self.assertTrue(calendar.isCalendarFileCompliant(path, False))
            path.write_bytes(calendar_text("FREQ=WEEKLY;BYDAY=1MO").encode())
            self.assertFalse(calendar.isCalendarFileCompliant(path, False))
            self.assertEqual(calendar.lSCM, ["3.3.10_11"])

    def test_bare_lf_is_still_noncompliant(self):
        calendar = iCalendar()
        text = calendar_text("FREQ=MONTHLY;BYDAY=1MO").replace("\r\n", "\n")
        self.assertFalse(calendar.isCalendarStringCompliant(text, False))
        self.assertIn("3.1_1", calendar.lSCM)
        self.assertNotIn("3.3.10_11", calendar.lSCM)

    def test_unicode_in_summary_is_not_a_calendar_line_ending(self):
        calendar = iCalendar()
        summary = "SUMMARY:Report\u2028review"
        text = calendar_text("FREQ=MONTHLY;BYDAY=1MO").replace(
            "RRULE:", summary + "\r\nRRULE:")
        self.assertTrue(calendar.isCalendarStringCompliant(text, False))
        self.assertIn(summary, calendar.sVCALENDAR)

    def test_blank_calendar_line_is_reported(self):
        calendar = iCalendar()
        text = calendar_text("FREQ=WEEKLY;BYDAY=MO").replace("UID:", "\r\nUID:")
        self.assertFalse(calendar.isCalendarStringCompliant(text, False))
        self.assertEqual(calendar.lSCM, ["3.1_2"])

    def test_monthly_byday_does_not_mask_invalid_byyearday(self):
        calendar = iCalendar()
        text = calendar_text("FREQ=MONTHLY;BYDAY=1MO;BYYEARDAY=1")
        self.assertFalse(calendar.isCalendarStringCompliant(text, False))
        self.assertEqual(calendar.lSCM, ["3.3.10_13"])
