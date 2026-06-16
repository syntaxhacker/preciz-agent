# Sensibull — Complete AI Agent Reference

## URLs

| Page | URL |
|------|-----|
| Home | `https://web.sensibull.com/home` |
| Strategy Builder | `https://web.sensibull.com/option-strategy-builder` |
| Expiry Trades | `https://web.sensibull.com/expiry-trades` |
| Draft Portfolios | `https://web.sensibull.com/draft-portfolios` |
| Strategy Wizard | `https://web.sensibull.com/trade-options-strategies` |
| Easy Options | `https://web.sensibull.com/trade-options` |
| Positions | `https://web.sensibull.com/positions` |
| Orders | `https://web.sensibull.com/orders` |
| Watchlist | `https://web.sensibull.com/stocks-watchlist` |
| Mindful Trading | `https://web.sensibull.com/mindful-trading` |
| Learn Options | `https://web.sensibull.com/learn-options-strategies` |
| Settings | `https://web.sensibull.com/profile` |
| Verified PnL | `https://web.sensibull.com/verified-pnl/hall-of-fame` |

## Authentication

- Login page: `web.sensibull.com/login`
- Use `rookiepy` to load cookies from Chrome session:
  ```python
  import rookiepy
  cookies = rookiepy.chrome(domains=["sensibull.com", "web.sensibull.com"])
  ```
- Sensibull requires ~15 cookies. Key ones: `jwt`, `refresh_token`, `session_id`.
- Cookie expiry: session-based; re-login if requests fail with 401.
- To login manually with Playwright when needed:
  ```python
  # Manual login: fill credentials, handle OTP, then save cookies
  page.goto("https://web.sensibull.com/login")
  page.fill("input[name='email']", email)
  page.fill("input[name='password']", password)
  page.click("button[type='submit']")
  # Wait for OTP if needed, then save
  ```

## Navigation Structure

### Top Navigation (Left Sidebar)

| Item | Type | Action |
|------|------|--------|
| Sensibull logo | Link | `/home` |
| Trade | Button | Opens dropdown with all trade pages |
| Analyse | Button | Opens dropdown |
| Watchlist (New) | Link | `/stocks-watchlist` |
| Positions | Link | `/positions` |
| Orders | Link | `/orders` |
| JR (user) | Button | Opens user menu dropdown |

### Trade Dropdown Items

1. **Strategy Builder** (Popular) → `/option-strategy-builder`
2. **Strategy Wizard** → `/trade-options-strategies`
3. **Expiry Trades** → `/expiry-trades`
4. **Easy Options** → `/trade-options`
5. **Practice Trade / Draft Portfolios** → `/draft-portfolios`
6. Mindful Trading (New) → `/mindful-trading`
7. Learn Options Strategies (New) → `/learn-options-strategies`
8. Verified By Sensibull → `/verified-pnl/hall-of-fame`

### User Menu (JR Dropdown)

1. Settings → `/profile`
2. Verified By Sensibull → `/verified-pnl/hall-of-fame`
3. FAQ → `sensibull.freshdesk.com`
4. Help / Support → `/support`
5. About Us → `sensibull.com/about.html`
6. What's New → `blog.sensibull.com`
7. Logout → `/logout`

### Builder Left-side Tabs (below trade nav)

`Ready-made` | `Positions` | `Saved Strategies` | `Draft Portfolios`

---

## Page 1: Strategy Builder (`/option-strategy-builder`)

### Top Bar
```
NIFTY 23930.95 (+0.32%) | [Info] [Settings ⚙]
```

### Info Panel (click "Info")
| Field | Value |
|-------|-------|
| Price | 23930.45 (+0.32%) |
| OHLC | O: 23923.9 H: 23977.8 L: 23888.2 C: 23853.9 |
| Expiry | 16 Jun (0 Days) ▼ |
| Futures | 16th Jun Weekly Futures: 23921.74 |
| Fut. OI Chg. | 0.1% Low |
| Lot Size | 65 |
| P&L/₹1 Price Move | 65 |
| ATM Strike | 23900 |
| ATM IV | 18.0 (+0.8) |
| IV Percentile | 86 |
| IndiaVIX | 13.6 (-0.8) |
| PCR | 1.04 |
| Max Pain | 23900 |

Info tabs: `F&O Data ✓` | `Events` | `Candlestick Patterns` | `Fut. Prices`

### Settings Dialog (gear icon)
| Setting | Options |
|---------|---------|
| Display Mode | `Lots ✓` | `Qty` (radio group) |
| Show Manual P&L | Toggle (switch) |

### Ready-made Strategy Tabs
`Bullish` | `Bearish` | `Neutral` | `Others`

| Bullish Strategies | Bearish | Neutral | Others |
|---|---|---|---|
| Buy Call | Buy Put | Buy Straddle | |
| Sell Put | Sell Call | Sell Straddle | |
| Bull Call Spread | Bear Put Spread | Short Iron Butterfly | |
| Bull Put Spread | Bear Call Spread | Long Call Butterfly | |
| Call Ratio Back Spread | Put Ratio Back Spread | Short Strangle | |
| Long Calendar with Calls | Long Calendar with Puts | Short Iron Condor | |
| Bull Condor | Bear Condor | Long Iron Butterfly | |
| Bull Butterfly | Bear Butterfly | Long Call Condor | |
| Range Forward | Protective Put | Collar | |
| Long Synthetic Future | Short Synthetic Future | | |

**Expiry:** `textbox [16 Jun]` | `[dropdown ▼]`

### Inline Leg Editor (after strategy loads)

**Header:** `New Strategy` | `[✓] 2 selected - Bull Call Spread` | `Reset Prices` | `Clear New Trades`

**Columns:** `B/S` | `Expiry` | `Strike` | `Type` | `Lots` | `Price`

**Leg X (Buy example):**
```
[✓] B | 16 Jun ▼ | 23950 [-][+] | CE | 1 ▼ | 19.65 [-] | [⚙]
```

**Leg X (Sell example):**
```
[✓] S | 16 Jun ▼ | 24150 [-][+] | CE | 1 ▼ | 1.00 [-] | [⚙]
```

Each leg fields: `checkbox` | `B/S indicator` | `Expiry textbox/dropdown` | `Strike spinbutton` (with decrement/increment) | `Type button (CE/PE)` | `Lots spinner` | `Price input` | `settings ⚙` | `delete ✕`

**Shift/Width/Hedge controls:**
| Control | UI | Behavior |
|---------|----|----------|
| Shift | `[-] - [+]` | Moves both strikes together (+/-50 per click) |
| Width | `[-] - [+]` (disabled for presets) | Spread width in pts |
| Hedge | `[-] 200 [+]` | Default spread width |

**Multiplier:** `1 ▼` (qty multiplier for all legs)
**Price:** `Pay 18.65` (net debit/credit per unit)
**Premium:** `Pay 1,212` (total = price × multiplier × lot size)

### Add/Edit Dialog (Option Chain)

**Title:** `NIFTY 23928.55 (+0.31%) | [X] | Info | Settings`

**Top tabs:** `Straddles` | `Strangles` | `Strikes ✓` | `Futures`
**Data mode tabs:** `LTP ✓` | `OI` | `Greeks`
**Expiry selector:** `16 Jun ▼`

**Table columns (LTP mode):**
`Delta` | `Call LTP` | `Call OI` | `Strike` | `IV` | `Put OI` | `Put LTP` | `Delta`

| Delta | Call LTP | Call OI | Strike | IV | Put OI | Put LTP | Delta |
|-------|----------|---------|--------|----|--------|---------|-------|
| 0.92 | 130.05 | .. | 23800 | 21.2 | .. | 3.50 | -0.08 |
| 0.82 | 84.45 | .. | 23850 | 19.2 | .. | 8.05 | -0.18 |
| 0.63 | 47.00 | .. | 23900 | 18.4 | .. | 20.35 | -0.37 |
| 0.38 | 20.95 | .. | 23950 | 18.2 | .. | 45.00 | -0.62 |
| 0.19 | 9.05 | .. | 24000 | 19.7 | .. | 83.60 | -0.81 |
| 0.09 | 3.80 | .. | 24050 | 21.3 | .. | 127.75 | -0.91 |
| 0.04 | 1.85 | .. | 24100 | 23.5 | .. | 176.00 | -0.96 |
| 0.03 | 1.20 | .. | 24150 | 26.8 | .. | 225.50 | -0.97 |
| 0.02 | 0.95 | .. | 24200 | 30.6 | .. | 274.50 | -0.98 |
| 0.01 | 0.75 | .. | 24250 | 34.1 | .. | 324.00 | -0.99 |
| 0.01 | 0.60 | .. | 24300 | 37.4 | .. | 374.15 | -0.99 |

**Interactive elements per strike row:**
- `[B]` button — buy this option
- `[S]` button — sell this option
- `Qty: [65 ▼]` — quantity selector

**Buttons at bottom:** `2 legs selected` | `Clear All` | `Done` | `Show Editor`
- Add to an existing draft: after selecting legs, click `Done` to apply to editor
- To change strikes: click the new B/S button for the desired strike (replaces the existing selection)

### Right Panel Summary

| Section | Field | Example |
|---------|-------|---------|
| **Summary** | Max Profit | `+11,788 (+19%)` |
| | Max Loss | `-1,212 (-1.9%)` |
| | Breakeven | `23969 (+0.2%)` under `Expiry ✓` tab |
| | Breakeven toggle | `Target` / `Expiry` tabs |
| | Reward / Risk | `10` with `[?]` help + `[1/x]` invert |
| | POP | `28%` |
| | Time Value | `1,212` |
| | Intrinsic Value | `0` |
| **Funds & Margins** | Standalone Funds | `63,481` |
| | Standalone Margin | `63,416` |
| | Margin Available | `-179` |
| **Action buttons** | | `Add/Edit` | `Add to Drafts` | `Trade All` | `[⋮]` |
| **Charges** | (expandable) | See Charges section below |
| **Target** | NIFTY | `0.0%` | `[−][===slider===][+]` | `Reset` |
| **Date** | | `0 D to expiry` | `Tue, 16 Jun 12:42 PM ▼` | `[−][slider][+]` |
| | | `16 Jun` | `16 Jun` (start → end) |
| **OI reference** | | `Call OI: 4.11Cr` | `Put OI: 2.67Cr` at ATM strike |

### Charges Breakdown (popup)
| Charge | Amount |
|--------|--------|
| **Total Charges** | **₹47.86** |
| Brokerage Charges | ₹40.00 |
| STT | ₹0.10 |
| Exchange transaction charges | ₹0.48 |
| GST | ₹7.29 |
| Stamp Duty | ₹0.00 |
| SEBI Turnover fee | ₹0.00 |

### Strikewise IVs (bottom of right panel)
| Strike | Expiry | IV | Chg |
|--------|--------|----|-----|
| 23950 | 16 Jun | 17.9 [-][+] | (+0.5) |
| 24150 | 16 Jun | 26.4 [-][+] | (+7.3) |

### Greeks Summary (always visible)
`Delta: 0.33` | `Theta: -18` | `Decay: -18` | `Gamma: 0.0044` | `Vega: 1.4`

### Standard Deviation Table
| SD | Points | Price Range |
|----|--------|-------------|
| 1 SD | 424.0 (1.8%) | 23506.0 — 24354.2 |
| 2 SD | 847.9 (3.5%) | 23081.1 — 24777.0 |

**Target Day Futures:** `16 Jun FUT: 23921.75`

---

## Page 1b: Bottom Tabs (Strategy Builder)

### Greeks Tab

**Columns:** `Instrument` | `Delta` | `Theta` | `Decay` | `Gamma` | `Vega`

| B/S | Instrument | Delta | Theta | Decay | Gamma | Vega |
|-----|-----------|-------|-------|-------|-------|------|
| B | 1 x 16 Jun 23950 CE | 0.41 | -25 | -25 | 0.0047 | 1.7 |
| S | 1 x 16 Jun 24150 CE | -0.03 | 1.4 | +1 | -0.0006 | -0.3 |
| | **Total** | **0.38** | **-23** | **-23** | **0.0041** | **1.4** |

**Switches:** `Multiply by Lot Size` | `Multiply by Number of Lots`

### P&L Table Tab

**Columns:** `Instrument` | `Target P&L` | `Target Price` | `Entry Price` | `LTP`

| B/S | Instrument | Target P&L | Target Price | Entry Price | LTP |
|-----|-----------|-----------|-------------|-------------|-----|
| B | 1 x 16 Jun 23950 CE | 127 | 24.25 | 22.30 | 22.60 |
| S | 1 x 16 Jun 24150 CE | -9 | 1.35 | 1.20 | 1.15 |
| | **Total** | **119** | **22.90** | **21.10** | **21.45** |

### Payoff Graph Tab

**Sub-tabs:** `Payoff Graph ✓` | `Payoff Table`
**Dropdowns:** `SD Fixed ▼` | `Open Interest ▼`

**Chart Elements:**
- **X-axis (Strikes):** `23,200` | `23,400` | `23,600` | `23,800` | `24,000` | `24,200` | `24,400` | `24,600` | `24,800`
- **Y-axis left (P&L):** `0` | `2,000` | `4,000` | `6,000` | `8,000` | `10,000`
- **Y-axis right (OI):** `0` | `2Cr` | `4Cr` | `6Cr`
- **SD markers:** `-2SD` | `-1SD` | `1SD` | `2SD`
- **Current price line** | **Projected P&L:** `0 (+0%)`
- **Buttons:** `On Expiry` | `On Target Date`

### Strategy Chart Tab
Shows chart with toggle: `Invert Price`

---

## Page 2: Expiry Trades (`/expiry-trades`)

### Header
**Title:** `Expiry Trades`
**Question:** `Where will NIFTY close on Expiry?`
**Buttons:** `Bullish` | `Bearish` | `Neutral`

### Available Instruments
| Instrument | Expiry | Status |
|-----------|--------|--------|
| NIFTY | 🔥Today (or weekday name) | Active with price |
| BANKNIFTY | Weekday | Active/disabled with timing |
| FINNIFTY | Weekday | Same |
| BANKEX | Weekday | Same |
| SENSEX | Weekday | Same |

### Price History Bar
`Jun 9` | `Jun 10` | `Jun 11` | `Jun 12` | `Jun 15` | `Jun 16 (today)`

### Countdown Timer
`⏰ Time left: 02:48:27` — `Expiry 🏁`

### Risk Level Tabs
`Defensive` | `Moderate` | `Aggressive` | `YOLO🔥😎`

### Strategy Cards (Bull Call Spread / Bear Put Spread variants)
| Target | Risk Level | Profit | Max Loss | Standalone Funds |
|--------|-----------|--------|----------|-----------------|
| Above 23900 | — | — | — | — |
| Above 23950 | Moderate | 1,619 | 1,631 | 66,937 |
| Above 24000 | — | — | — | — |
| Above 24050 | — | — | — | — |

### Strategy Detail Dialog (opens on card click)

**Header:** `NIFTY 23927.80 (+0.31%)` | `[Prev] Expiry above 23950 [Next]`

**Description:** `NIFTY Expiry above 23950 today — Moderate`
`This strategy will make 1619 Rs if NIFTY expires above 23950`
`It will not lose money if NIFTY ends above 23925`

**Tabs:** `Trades ✓` | `How does it work?`

**Trade Legs:**
| B/S | Instrument | Qty | Price |
|-----|-----------|-----|-------|
| S | NIFTY 16th Jun 23950 PE | 65 | 45.35 |
| B | NIFTY 16th Jun 23900 PE | 65 | 20.45 |

**Chart:** Y-axis `-1,500 .. 1,500`, X-axis `23,700 .. 24,200`
`NIFTY 23930 (0.00%)` | **P&L:** `+319`

**Summary:**
- **Profit:** `1,619` (If NIFTY ends above 23950)
- **Max Loss:** `1,631` (If NIFTY ends below 23900)
- **Breakeven:** If NIFTY ends at `23925 (-0.0%)`
- **Standalone funds:** `66,937` (Refundable)
- **Expiry:** Today, 3:30 PM
- **Quantity:** `65 [-]` | `1 Lot`
- **All Trading Charges:** `₹53.42`
- **Buttons:** `Cancel` | `Add to Drafts` | `Trade`

---

## Page 3: Draft Portfolios (`/draft-portfolios`)

### Draft Mode Banner
```
Drafts Mode | 0 of 4 Portfolios | Total P&L: 0 | Unbooked: 0 | Booked: 0
Total no. of Portfolios: 4
```

### Sort & Filter
`Sort by: Recently Updated ▼` | checkbox column

### Portfolio Table Columns
`Portfolio Name` | `Total P&L` | `Unbooked P&L` | `Booked P&L` | `Strategies`

### Portfolio Row (collapsed)
| Name | Total P&L | Unbooked | Booked | #Strats |
|------|-----------|----------|--------|---------|
| nifty bcs 16j | 0 | 0 | 0 | 1 Strategy |

Clicking a portfolio row navigates to `/draft-portfolios/{uuid}`.

### Portfolio Detail View

**Header:** `Practice Trade / Draft Portfolios`
**Sub-header:** `Drafts Mode | 1 of 1 Strategy`

**Summary:**
- `Total P&L: 0` | `Unbooked P&L: 0` | `Booked P&L: 0`
- `Total Decay 0`

**Switches:** `Show closed positions`

**Strategy Card:**
- `1 Strategy Selected`
- `23900-24100 Bull Call Spread`
- `0 of 0 Positions`

### "Add Orders" section
When no positions exist: `Hey there, you haven't added any orders yet.` | `Add Orders` button

### Empty portfolio options
- `Create New Strategy` button
- `Back to Portfolios`
- Each strategy has: `Edit` | `Delete` (when populated)

### Add to Drafts Dialog (from Strategy Builder)

**Step 1 — Select/Create:**
```
Add to draft portfolio
Select portfolio
[Create new]
○ new
○ newb
○ test 0dte
[Next] (disabled until selection)
```

**Step 2 — Create new portfolio (after clicking "Create new"):**
```
Create new portfolio
Enter Portfolio Name: [textbox] 0/40
Enter Strategy Name: [textbox] 0/40
[Cancel] [Create] (disabled until filled)
```

---

## Workflows

### 1. Build & Save a Strategy to Drafts

```
1. Navigate to /option-strategy-builder?instrument_symbol=NIFTY
2. Click "Bullish" tab → click e.g. "Bull Call Spread"
3. Wait for "2 selected - Bull Call Spread" and "Pay X" to appear
4. (Optional) Click "Add/Edit" to open chain modal
   - Click new B/S buttons on desired strikes to change
   - Set Qty spinner (65 per lot)
   - Click "Done" to close modal
5. Use Shift de/increment to move both strikes (±50 per click)
6. Verify metrics in right panel (Max Profit/Loss, BE, POP, RR)
7. Click "Add to Drafts"
8. In dialog: click "Create new" (or select existing portfolio)
9. Fill Portfolio Name + Strategy Name → click "Create"
```

### 2. Trade a Draft Portfolio Live
```
1. Navigate to /draft-portfolios
2. Click portfolio row to open detail view
3. Verify strategy is correct
4. Click "Trade All" (in builder) or use Add Orders button
5. Confirm bank/account details
6. Review charges → Place order
```

### 3. Use Expiry Trades
```
1. Navigate to /expiry-trades
2. Select instrument (e.g., NIFTY 🔥Today)
3. Choose direction: Bullish / Bearish / Neutral
4. Select risk level: Defensive / Moderate / Aggressive / YOLO
5. Click a strategy card to view detail
6. Review trade legs, P&L, breakeven, charges
7. Click "Add to Drafts" or "Trade"
```

### 4. Adjust Strikes in Leg Editor

**Method A — Shift control (best for preset spreads):**
- Click `[-]` (Decrement) next to "Shift" to move both strikes down 50 pts
- Click `[+]` (Increment) to move both up 50 pts

**Method B — Individual strike spinbuttons:**
- Each leg row has `[-][Strike][+]` buttons
- Click individual `[-]` to decrease that leg's strike only

**Method C — Add/Edit modal (full chain):**
- Click "Add/Edit" → modal opens with full option chain
- Click `[B]` or `[S]` on the desired strike row
- Set quantity → "Done"

### 5. Read Strategy Data Programmatically

Python approach for getting all strategy data from the page:

```python
# Get page text
text = page.evaluate("() => document.body.innerText")
lines = [l.strip() for l in text.split('\n') if l.strip()]

# Key value extraction helpers
def find_value(lines, label):
    idx = lines.index(label) if label in lines else -1
    return lines[idx + 1] if idx >= 0 else None

pay = find_value(lines, lambda l: l.startswith('Pay '))  # "Pay 48"
max_profit = [l for l in lines if l.startswith('+') and '(' in l][0]  # "+13,130(+20%)"
max_loss = [l for l in lines if l.startswith('-') and '(' in l][0]  # "-3,120(-4.8%)"
be = [l for l in lines if 'Breakeven' in l][0]  # next line
pop = find_value(lines, 'POP ')  # "41%"
rr = lines[lines.index('Reward / Risk') + 1]  # "4.2" or "1/x"
multiplier = find_value(lines, 'Multiplier')  # "1"
```

---

## Playwright / Scraping Selectors

### Info Panel (OHLC & Market Data)

Click `Info` button to open. The panel appears as an overlay.

```
NIFTY 23957.90 (+0.44%)
O: 23923.9   H: 23977.8   L: 23888.2   C: 23853.9
Expiry: 16 Jun (0 Days)
Futures: 23955.80
```

| Field | DOM Structure | Selector |
|-------|--------------|----------|
| OHLC values | StaticText after "O:", "H:", "L:", "C:" labels | Page text: scan for `O: {value} H: {value} L: {value} C: {value}` |
| Futures | StaticText after "Futures:" | `"16th Jun Weekly Futures"` sibling's next StaticText |
| Lot Size | StaticText after "Lot Size" label | Label-value pair |
| ATM Strike | StaticText after "ATM Strike" | Label-value pair |
| ATM IV | StaticText after "ATM IV" | Label-value pair (e.g., "17.6") |
| IV Percentile | StaticText after "IV Percentile" | Label-value pair (e.g., "84") |
| IndiaVIX | StaticText after "IndiaVIX" | Label-value pair (e.g., "13.4") |
| PCR | StaticText after "PCR" | Label-value pair (e.g., "1.05") |
| Max Pain | StaticText after "Max Pain" | Label-value pair (e.g., "23950") |

Close Info panel by clicking the `Info` button again or the close `X` icon.

### Strategy Builder — Inline Leg Editor

**HTML structure (per leg):**
```html
<div class="... strike-editor-root">
  <input type="checkbox" checked>              <!-- B/S checkbox -->
  <div class="...">B</div>                     <!-- B/S label text -->
  <input value="16 Jun">                       <!-- Expiry -->
  <select>...</select>
  <button>−</button>                           <!-- Strike decrement (-50) -->
  <input class="... strike-input" value="23550"><!-- Strike price -->
  <button>+</button>                           <!-- Strike increment (+50) -->
  <button>PE</button>                          <!-- Type (CE/PE) toggle -->
  <input class="... lot-qty-input" value="1">  <!-- Lots quantity -->
  <select>...</select>
  <input class="..." value="0.55">             <!-- Price -->
  <button>⚙</button>                           <!-- Settings menu -->
  <button>✕</button>                           <!-- Delete leg -->
</div>
```

**Per-leg CSS class selectors (stable naming):**

| Field | CSS Selector | Distinguishing logic |
|-------|-------------|---------------------|
| B/S label | Text content of row | First char: `B` or `S` |
| Strike | `input.strike-input` | value >= 20000, className contains `strike-input` |
| Decrement btn | Previous sibling of strike input | `<` button just before strike input |
| Increment btn | Next sibling of strike input | `>` button just after strike input |
| Type (CE/PE) | Button after increment btn | Text `CE` or `PE` |
| Lots | `input.lot-qty-input` | className contains `lot-qty-input` |
| Price | `input[type="number"]` after lots input | className starts with `sc-hiola-d` (not stable) |
| Expiry | `input[value="16 Jun"]` | Text input with date string |
| Checkbox | `input[type="checkbox"]` per leg | 4 total for 4-leg strategy |

**All number inputs across the page (in DOM order):**
```
Leg 1: strike-input | lot-qty-input | price-input
Leg 2: strike-input | lot-qty-input | price-input
Leg 3: strike-input | lot-qty-input | price-input
Leg 4: strike-input | lot-qty-input | price-input
       select-input (multiplier)
       target-input (target price slider)
       IV-inputs (6+ inputs, no stable class)
```

### Width/Hedge/Shift Controls

Located below the leg editor rows. Structure:

```
Shift:  [−]  [-]  [+]    ← textbox shows "-" when at 0
Width:  [−]  400 [+]      ← textbox shows total wing width
Hedge:  [−]  200 [+]      ← textbox shows body size
Multiplier: 1 ▼
```

| Control | CSS Selector | Step | Default |
|---------|-------------|------|---------|
| Shift decrement | Button after "Shift" label text | −50 | 0 |
| Shift increment | Button after shift value textbox | +50 | 0 |
| Width decrement | Button after "Width" label text | −50 per side (−100 total) | 400 |
| Width increment | Button after width value textbox | +50 per side (+100 total) | 400 |
| Hedge decrement | Button after "Hedge" label text | −50 | 200 |
| Hedge increment | Button after hedge value textbox | +50 | 200 |

**How Width/Hedge work for Iron Condor (strikes: B/S/S/B):**
```
Width (total) = 2 × (inner_strike - outer_strike)
  Each decrement reduces total width by 100 (=50 per side)
  Example: Width 400→100 = 6 decrements
Hedge = distance between short legs ÷ 2
  Each decrement reduces body by 50
  Example: Hedge 200→50 = 3 decrements
Shift = moves all 4 strikes together (±50 per click)
```

### Setting Strikes Programmatically

**Method 1 — Native setter (unreliable, no React trigger):**
```python
page.evaluate("""({strikes}) => {
  const native = Object.getOwnPropertyDescriptor(
    HTMLInputElement.prototype, 'value'
  ).set;
  const inputs = document.querySelectorAll('input.strike-input');
  inputs.forEach((inp, i) => {
    if (i < strikes.length) {
      native.call(inp, String(strikes[i]));
      inp.dispatchEvent(new Event('input', { bubbles: true }));
      inp.dispatchEvent(new Event('change', { bubbles: true }));
    }
  });
}""", {"strikes": [23850, 23900, 23950, 24000]})
```
**WARNING:** Does NOT trigger React. Must click increment/decrement after to force recalculation. Also dangerous if strike values overlap between legs.

**Method 2 — Async button clicks (RELIABLE, recommended):**
```python
page.evaluate("""(adjustments) => {
  async function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }
  async function adjust(fromVal, toVal) {
    const dir = toVal > fromVal ? 'up' : 'down';
    for (let s = 0; s < Math.abs(toVal - fromVal) / 50; s++) {
      const cur = fromVal + (dir === 'up' ? s * 50 : -s * 50);
      const inp = [...document.querySelectorAll('input.strike-input')]
        .find(i => parseFloat(i.value) === cur);
      if (!inp) break;
      const kids = [...inp.parentElement.children];
      const btn = kids[kids.indexOf(inp) + (dir === 'up' ? 1 : -1)];
      if (btn?.tagName === 'BUTTON') { btn.click(); await sleep(150); }
    }
  }
  for (const [from, to] of adjustments) { if (from !== to) await adjust(from, to); }
}""", [[23550, 23850], [23750, 23900], [24150, 23950], [24350, 24000]])
```

**Key points:**
- Each click triggers React re-render, detaching the DOM reference
- Must `await sleep(150)` between clicks for React to settle
- Re-find input by CURRENT value each step (not by index)
- `className.includes('strike-input')` is the stable filter (vs `lot-qty-input` or `target-input`)
- **Cross-leg interference**: if two strikes have same value mid-adjustment, `find()` returns first in DOM order (leg 1 before leg 2). Avoid overlapping values during adjustment.

### Add to Drafts — Full Dialog Flow

A 4-step dialog sequence. All dialogs use MUI `[role="dialog"]` element (MuiPaper-root).

#### Step 1: Portfolio Selection
```
┌─────────────────────────────────┐
│ Add to draft portfolio          │
│ Select portfolio                │
│ ○ iron condor h/l 2             │
│ ○ iron condor h/l               │
│ ○ agent test buy near itm       │
│ ○ nifty bcs 16j                 │
│ ...                             │
│ [Create new]           [Next]   │ ← disabled until selection
└─────────────────────────────────┘
```

| Element | Stable Selector | Notes |
|---------|----------------|-------|
| Dialog | `div[role="dialog"]` | MuiPaper-root, single dialog at a time |
| Portfolio radios | `input[type="radio"][name="portfolio"]` | Values are UUIDs (portfolio IDs) |
| Portfolio labels | Text label next to each radio | Portfolio display name |
| Create new btn | `button:has-text("Create new")` | Opens Step 2 |
| Next btn | `button:has-text("Next")` | Disabled until radio selected |

#### Step 2: Create New Portfolio
```
┌─────────────────────────────────┐
│ Add to draft portfolio          │
│ Create new portfolio            │
│ Enter Portfolio Name            │
│ [______________________]  0/40  │
│ Enter Strategy Name             │
│ [______________________]  0/40  │
│ [Cancel]              [Create]  │ ← enabled when both filled
└─────────────────────────────────┘
```

| Element | Stable Selector | Notes |
|---------|----------------|-------|
| Portfolio name input | `div[role="dialog"] input:first-of-type` | No id/name/placeholder; only distinguishable by order |
| Strategy name input | `div[role="dialog"] input:last-of-type` | Same class as above |
| Cancel btn | `button:has-text("Cancel")` | |
| Create btn | `button:has-text("Create")` | Has `Mui-disabled` class until both inputs filled |

**Filling inputs (reliable approach):**
```python
page.evaluate("""({name, strategy}) => {
  const inputs = document.querySelectorAll('div[role="dialog"] input');
  if (inputs.length >= 2) {
    const native = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    native.call(inputs[0], name);
    inputs[0].dispatchEvent(new Event('input', { bubbles: true }));
    native.call(inputs[1], strategy);
    inputs[1].dispatchEvent(new Event('input', { bubbles: true }));
  }
}""", {"name": "iron condor h/l", "strategy": "23850-23900-23950-24000 condor"})
page.wait_for_timeout(200)
```
The native setter approach works here because the dialog inputs are simple MUI TextFields that do respond to `input` events. For the Create button to become enabled, both inputs must have non-empty values.

#### Step 3: Confirm Trades
```
┌─────────────────────────────────┐
│ Add to draft portfolio          │
│ The following trades will be added
│ B NIFTY 16th Jun 23850 PE  ...  │
│ S NIFTY 16th Jun 23900 PE  ...  │
│ S NIFTY 16th Jun 23950 CE  ...  │
│ B NIFTY 16th Jun 24000 CE  ...  │
│ This is not a real trade.       │
│ [Cancel]              [Confirm] │
└─────────────────────────────────┘
```

| Element | Selector |
|---------|----------|
| Confirm | `button:has-text("Confirm")` |
| Cancel | `button:has-text("Cancel")` |

#### Step 4: Success
```
┌─────────────────────────────────┐
│ Draft orders added              │
│ Trades added to draft portfolio │
│ [Load in Builder]               │
│ [Open Full Draft Portfolio]     │
└─────────────────────────────────┘
```

| Element | Selector |
|---------|----------|
| Load in Builder | `button:has-text("Load in Builder")` |
| Open Full Draft | `button:has-text("Open Full Draft Portfolio")` |

### Reading Strategy State from the DOM

```python
def read_strategy_state(page):
    """Return list of {bs, strike, type, lots, price} for each leg."""
    return page.evaluate("""() => {
        const legs = [];
        document.querySelectorAll('input.strike-input').forEach(inp => {
            const v = parseFloat(inp.value);
            if (v < 20000) return;
            const row = inp.closest('div')?.parentElement;
            const text = row?.textContent || '';
            const bs = text.match(/^\\s*([BS])/);
            const type = text.match(/(PE|CE)/);
            legs.push({
                bs: bs ? bs[1] : '?',
                strike: v,
                type: type ? type[1] : '?',
            });
        });
        return legs;
    }""")

def read_info_panel(page):
    """Return OHLC and key market data from Info panel."""
    text = page.inner_text("body")
    ohlc = re.search(r'O:\s*([\d.]+)\s*H:\s*([\d.]+)\s*L:\s*([\d.]+)\s*C:\s*([\d.]+)', text)
    atm_iv = re.search(r'ATM IV\s*([\d.]+)', text)
    return {
        'ohlc': ohlc.groups() if ohlc else None,
        'atm_iv': atm_iv.group(1) if atm_iv else None,
        'spot': re.search(r'NIFTY\s*([\d.]+)', text).group(1) if re.search(r'NIFTY\s*([\d.]+)', text) else None,
    }
```

---

## Common Patterns & Issues

### Price and Pay Interpretation

- **Pay X:** Net debit per unit (for debit spreads) or net credit (for credit spreads)
  - Example: `Pay 48` means net debit of ₹48 per unit
- **Premium:** Pay X × multiplier × lot size
  - Example: `Pay 3,120` = 48 × 65 = 3,120
- **Max Profit / Loss** shown in ₹ and percentage of funds
- **Breakeven** = Buy strike + net debit (for Bull Call Spread)
  - Example: 23900 + 48 = 23,948

### Strikewise IV format
Shown per selected leg: `Strike | Expiry | IV | Chg` with individual `[-][+]` adjustment buttons

### Greeks Data Structure
Two views:
1. **Greeks summary** (always visible in right panel) — single row totals
2. **Greeks tab** (bottom tab) — per-leg breakdown with Delta/Theta/Decay/Gamma/Vega

### Draft Portfolio UUID
Portfolio URL pattern: `/draft-portfolios/{uuid}` where UUID is v7 format (e.g., `019ecf3e-c949-7491-b327-434121cda0d7`)

### Page Resets
- Strategy Builder resets on navigation — must rebuild strategy after page load
- Draft Portfolio view is persistent (server-rendered)
- Expiry Trades data changes in real-time (30s refresh)

### Strategy Collapses on Narrow Width
Setting Width < 50 on an Iron Condor causes the short put/short call to converge, collapsing the strategy into an **Iron Butterfly** (shown as "Short Iron Butterfly" in the header). Always keep Width >= 50.

### React State Not Updating After Native Value Set
Setting `input.value` via `nativeInputValueSetter` updates the DOM but React doesn't recalculate strategy metrics. Always follow up with a click on any increment/decrement button to force recalculation. Or use the Width/Hedge/Shift buttons instead.

### Add to Drafts Opens Dialog (not silent)
"Add to Drafts" button opens a dialog asking to select an existing portfolio or create new. You must complete this dialog — clicking "Create new", filling names, and confirming — for the save to work.

### B/S Buttons Not in Strikes Tab
The Add/Edit modal's "Strikes" tab shows a read-only LTP table. The Buy/Sell buttons are only in the inline leg editor view. To change strikes, use the inline leg editor spinbuttons or close the modal and use Width/Hedge/Shift controls.

### Lot Size
- NIFTY: 65 (fixed)
- BANKNIFTY: 15 (fixed)
- FINNIFTY: 40 (fixed)
- Lot sizes fixed per instrument; qty spinner steps by lot size

### Margin & Funds
- Standalone Funds: total available funds
- Standalone Margin: margin required for current positions
- Margin Available = Standalone Funds - Standalone Margin (can be negative)
- Funds are calculated per-strategy; real margin depends on broker

---

## Market Data Reference

| Term | Meaning |
|------|---------|
| ATM IV | At-the-money implied volatility (e.g., 18.0) |
| IV Percentile | Where current IV ranks historically (e.g., 86 = high) |
| IndiaVIX | India Volatility Index (e.g., 13.6) |
| PCR | Put-Call Ratio (e.g., 1.04 = slightly bearish) |
| Max Pain | Strike where max options expire worthless (e.g., 23900) |
| Fut. OI Chg. | Futures open interest change (e.g., 0.1% Low) |
| OI | Open Interest (in Cr = crores) |
| SD | Standard Deviation (1 SD = ~1 sigma move) |

### IV Structure Notes
- OTM calls have higher IV than ATM (volatility smile)
- IV jumps sharply for strikes far from spot (e.g., 26.8 at 24150 vs 18.2 at 23950)
- This skew is typical for expiry day
