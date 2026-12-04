# Changes

## Bugs fixed

### 1. Server did not start
- **Where:** `app/services.py`, imports and `build_context`
- **Why:** It imported `format_bdt`, which does not exist in `utils.py` (the helper is called `format_money`), so importing the app raised `ImportError`.
- **How:** Import and call `format_money`.
