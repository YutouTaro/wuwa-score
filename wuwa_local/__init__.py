"""Local features kept outside the upstream ``wuwa_score`` package.

Upstream files stay unchanged, except one import in ``main.py``, so upstream
updates rebase without conflicts. The features hook in by subclassing:

- ``priority``: substat priority ranking and short probability text
- ``overlay``: ``LocalOverlay`` adds priority lines to the detailed overlay
- ``app``: ``LocalScoreWindow`` adds the priority label and a check-only
  update button, and ``run`` allows only one score window
- ``check_update``: reports new upstream commits without merging them
"""
