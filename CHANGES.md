# Changes

## Bugs fixed

### 1. Server did not start
- **Where:** `app/services.py`, imports and `build_context`
- **Why:** It imported `format_bdt`, which does not exist in `utils.py` (the helper is called `format_money`), so importing the app raised `ImportError`.
- **How:** Import and call `format_money`.

### 2. Quantity ignored (2 x 1,500 showed 1,500)
- **Where:** `app/utils.py`, `line_total`
- **Why:** It returned the unit amount and never used `quantity`; the subtotal is built on it, so the totals were wrong too.
- **How:** Return `amount * quantity`.
