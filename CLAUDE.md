# KSA HR (ksa_leave_tickets)

- **Every change that users see also changes its explanation, in the same commit:** the guide text in
  `ksa_leave_tickets/guide/ar` and `guide/en`, and its animation in `ksa_leave_tickets/guide/demos.py`.
  A new topic of the guide comes with its own animation. The tests in `tests/test_dashboard.py` check
  the names and the figures on the animations against the app.
- The Arabic guide is written in clear Egyptian Arabic. The names on the screens, in `locale/ar.po`,
  are in formal Arabic.
