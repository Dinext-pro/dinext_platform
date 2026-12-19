"""Server Script fixture imports must respect the persisted scheduler state."""

from unittest.mock import patch

import frappe
from frappe.modules.import_file import import_doc
from frappe.tests.utils import FrappeTestCase
from frappe.utils import get_datetime


class TestSchedulerFixtureReload(FrappeTestCase):
	def make_script(self):
		return frappe.get_doc(
			doctype="Server Script",
			name=f"_Test Scheduled Fixture {frappe.generate_hash(length=10)}",
			script_type="Scheduler Event",
			event_frequency="Daily",
			script="pass",
		).insert()

	def get_job(self, script):
		return frappe.get_doc("Scheduled Job Type", {"server_script": script.name})

	def reload_fixture(self, doc, **values):
		fixture = doc.as_dict()
		fixture.update(values)
		with patch.dict(frappe.local.flags, {"in_fixtures": True, "in_import": False}):
			return import_doc(fixture, data_import=True, reset_permissions=True)

	def test_reload_keeps_stopped_job_and_its_execution_history(self):
		script = self.make_script()
		job = self.get_job(script)
		executed_on = get_datetime("2026-01-15 12:00:00")
		job.db_set("last_execution", executed_on)
		job.db_set("stopped", 1)

		reloaded = self.reload_fixture(script, script="value = 1")

		self.assertEqual(reloaded.script, "value = 1")
		self.assertEqual(reloaded.disabled, 0)
		current = self.get_job(reloaded)
		self.assertEqual(current.name, job.name)
		self.assertEqual(current.creation, job.creation)
		self.assertEqual(current.stopped, 1)
		self.assertEqual(current.last_execution, executed_on)

	def test_explicit_fixture_disable_updates_existing_job(self):
		script = self.make_script()
		job = self.get_job(script)
		self.assertEqual(job.stopped, 0)

		disabled = self.reload_fixture(script, disabled=1)

		job.reload()
		self.assertEqual(disabled.disabled, 1)
		self.assertEqual(job.stopped, 1)

		enabled = self.reload_fixture(disabled, disabled=0)
		job.reload()
		self.assertEqual(enabled.disabled, 0)
		self.assertEqual(job.stopped, 0)

	def test_fixture_frequency_change_replaces_the_job(self):
		script = self.make_script()
		job_name = self.get_job(script).name

		moved = self.reload_fixture(script, event_frequency="Weekly")

		self.assertFalse(frappe.db.exists("Scheduled Job Type", job_name))
		self.assertEqual(self.get_job(moved).frequency, "Weekly")
