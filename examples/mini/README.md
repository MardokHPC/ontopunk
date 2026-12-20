# ontopunk mini example

Smallest copy-paste project with a tracked `memory/` folder: one certified page
(`memory/billing/refunds.md`), one draft page (`memory/billing/notes.md`) and a
domain file, anchored to the class method `RefundLedger.apply` and the module
function `retry_delay` in `src/refunds.py`.

Install ontopunk from the repository root (`pip install -e .`) or put the
repository root on `PYTHONPATH`, then from this folder run:

```bash
python -m ontopunk review
python -m ontopunk domain
python -m ontopunk check
python -m ontopunk check --json
```

`onto check` exits 0 while both anchors still resolve and the certified page
body still matches its `certified_body` stamp. Edit `src/refunds.py` and check
again: the certified page becomes `needs-review`.
