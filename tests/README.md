# Offline tests

These scripts load the integration with the real Home Assistant modules and a faked VeSync cloud. They never contact the cloud and never touch a real device.

Requirements: a Python environment with Home Assistant (the version the integration targets) and `pyvesync>=3.5.1`. On Windows `pip` can fail on `lru-dict`; installing the Home Assistant requirements with `uv pip install -r` worked.

Run from the repository root:

```
python tests/tests_offline_entities.py   # builds all entities, reads values, checks translations
python tests/tests_offline_commands.py   # shows which cloud calls start/pause/resume/end would send
```

Status: the scripts were written and run against Home Assistant 2026.2.3 in a different folder layout. They have not been re-run since they were moved into this repository.
