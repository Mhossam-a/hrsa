"""The guide that goes to Frappe Wiki: every page is in its menu, and every link and picture is there.
It stands beside the app in the repository, so a site that holds only the app skips this."""

import os
import re

import frappe

from ksa_leave_tickets.tests.utils import BaseTestCase

WIKI = os.path.abspath(os.path.join(frappe.get_app_path("ksa_leave_tickets"), "..", "docs", "wiki"))


def anchor(title):
	"""The name GitHub gives a heading."""
	return re.sub(r"[^\w\- ]", "", title.strip().lower()).replace(" ", "-")


class TestWiki(BaseTestCase):
	def setUp(self):
		if not os.path.isdir(WIKI):
			self.skipTest("the repository is not here")
		self.pages = {}
		for folder, _folders, names in os.walk(WIKI):
			for name in names:
				if name.endswith(".md"):
					path = os.path.join(folder, name)
					with open(path, encoding="utf-8") as f:
						self.pages[os.path.relpath(path, WIKI)] = f.read()

	def test_every_page_is_in_the_menu(self):
		with open(os.path.join(WIKI, ".wiki.yml"), encoding="utf-8") as f:
			menu = re.findall(r"^\s*- (\S+\.md)\s*$", f.read(), flags=re.M)
		self.assertEqual(sorted(menu), sorted(self.pages))

	def test_every_link_and_picture_is_there(self):
		used, wrong = set(), []
		for page, text in self.pages.items():
			for target in re.findall(r"\]\(([^)\s]+)\)", text):
				if re.match(r"[a-z]+:", target):
					continue
				path, _hash, place = target.partition("#")
				found = os.path.normpath(os.path.join(os.path.dirname(page), path)) if path else page
				if not os.path.exists(os.path.join(WIKI, found)):
					wrong.append((page, target))
				elif place and place not in {anchor(t) for t in re.findall(r"^#+ (.+)$", self.pages[found], flags=re.M)}:
					wrong.append((page, target))
				used.add(found)
		self.assertEqual(wrong, [])
		pictures = {os.path.join("images", name) for name in os.listdir(os.path.join(WIKI, "images"))}
		self.assertEqual(pictures - used, set())  # nor a picture that no page shows
