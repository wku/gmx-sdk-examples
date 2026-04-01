# GMX Python SDK - Usage Examples

Practical examples for the `gmx-python-sdk` — a Python SDK for interacting with
[GMX v2](https://gmx.io) perpetual DEX on Arbitrum and Avalanche.

## Prerequisites

```bash
# install from local source (editable)
cd ../gmx-python-sdk
pip install -e ".[dev]"

# or from built package
pip install gmx-python-sdk
```

**Dependencies:** `web3>=7.0.0`, `aiohttp>=3.9.0`, `eth-abi>=5.0.0`, `eth-account>=0.11.0`

**Environment variables** used across examples:

| Variable | Required by | Description |
|---|---|---|
| `GMX_PRIVATE_KEY` | examples 04, 06 | Wallet private key (`0x...`) for signing transactions |
| `GMX_ACCOUNT` | example 06 (read-only mode) | Wallet address for read-only position viewing |
| `ARB_RPC_URL` | examples 04, 06 | Arbitrum RPC endpoint (default: `https://arb1.arbitrum.io/rpc`) |

---

## Examples Overview

| # | File | Network | Private Key | Description |
|---|---|---|---|---|
| 1 | `example_01_read_markets.py` | Oracle API + static | No | Market data, token prices, market lookup |
| 2 | `example_02_read_positions.py` | RPC (on-chain reads) | No | Open positions with PnL and leverage |
| 3 | `example_03_trade_calculations.py` | None (offline) | No | Pre-trade fee/PnL/liquidation math |
| 4 | `example_04_place_order.py` | RPC (sends tx) | **Yes** | Place a market long order |
| 5 | `example_05_swap_routing.py` | None (offline) | No | Swap path finding and amount calculation |
| 6 | `example_06_manage_position.py` | RPC (reads + sends tx) | **Yes**/No | View positions in detail, close interactively |

---

## 1. Read Market Data and Prices

**File:** `example_01_read_markets.py`
**Network:** GMX Oracle API (HTTP) + static config data
**Private key:** Not required

Fetches live token prices from the GMX oracle API and demonstrates offline
lookups using the SDK's built-in static token/market configuration.

**What it covers:**
- Initializing `GmxClient` in read-only mode (no private key, no RPC calls)
- Fetching all live tickers from the GMX Oracle API (`client.oracle.get_tickers()`)
- Displaying mid-prices for top tokens (ETH, BTC, SOL, ARB, LINK, etc.)
- Looking up token metadata from static config (`get_static_token_by_symbol`)
- Finding the best market for a given token address (`get_market_by_token_address`)
- Counting total available markets and tokens on Arbitrum

**Sample output:**
```
Fetching tickers from GMX oracle...
  received 24 tickers

  ETH       $2,148.92
  BTC      $84,320.15
  SOL        $130.42
  ...

Static token data (offline)
  USDC address   0xaf88d065e77c8cC2239327C5EDb3A432268e5831
  USDC decimals  6
  ...
Total Arbitrum markets  127
```

```bash
python3 example_01_read_markets.py
```

---

## 2. Read Open Positions

**File:** `example_02_read_positions.py`
**Network:** Arbitrum RPC (on-chain contract reads via `SyntheticsReader`)
**Private key:** Not required (uses hardcoded wallet address)

Loads all markets and token prices from on-chain contracts, then queries all
open positions for a given wallet address. For each position it calculates
entry price, mark price, unrealized PnL, and current leverage.

**What it covers:**
- Loading markets from on-chain `SyntheticsReader.getMarkets()` (`client.markets.get_markets()`)
- Loading token data with live oracle prices (`client.tokens.get_tokens_data()`)
- Querying positions via `SyntheticsReader.getAccountPositionInfoList()`
- Understanding GMX price formats:
  - **Oracle compact format:** `price_usd * 10^(30 - token_decimals)`
  - **PRECISION format:** `price_usd * 10^30` (used by `position_utils`)
  - Converting between them: `precision_price = compact_price * 10^token_decimals`
- Calculating entry price from `size_in_usd / size_in_tokens`
- Computing unrealized PnL using mark price
- Computing leverage from `size_in_usd / collateral_usd`

**Note:** Edit the `ACCOUNT` constant at the top of the file to check a different wallet.

```bash
python3 example_02_read_positions.py
```

---

## 3. Trade Amount Calculations (Offline)

**File:** `example_03_trade_calculations.py`
**Network:** None — fully offline, no network calls
**Private key:** Not required

Pure math library demonstration. Calculates everything you need to validate
a trade before submitting it: position sizing, fee estimation, PnL projection,
and liquidation price.

**What it covers:**
- **Case A — Open position:** Given collateral and leverage, compute position size,
  size in tokens, entry price, acceptable price with slippage, position fees
- **Case B — Close position:** Given a position and exit price, compute proportional
  PnL, position fees, borrowing fees, net PnL after all fees
- **Case C — Liquidation price:** Given position parameters, compute the exact price
  at which the position would be liquidated, taking into account min collateral
  requirements and pending fees
- All calculations use the same math as GMX on-chain contracts (`position_utils`,
  `utils.apply_factor`, `utils.mul_div`, etc.)

**Sample output:**
```
=== Case A. Open 2x Long ETH/USD, 1000 USDC collateral ===
  position size        $2,000.00
  entry price          $2,510.00
  position fee         $2.00
  estimated leverage   2.0x

=== Case B. Close 50% of existing 2x Long ETH/USD ===
  PnL (proportional)   $+35.86
  net PnL after fees   $+29.86

=== Case C. Liquidation price for the position ===
  liquidation price    $1,561.57
```

```bash
python3 example_03_trade_calculations.py
```

---

## 4. Place a Market Order

**File:** `example_04_place_order.py`
**Network:** Arbitrum RPC (reads + sends transaction)
**Private key:** **Required** (`GMX_PRIVATE_KEY`)

End-to-end order placement: checks balances, handles ERC-20 approval,
fetches execution fee, builds and submits a `MarketIncrease` long order
on the ETH/USD market via `ExchangeRouter.multicall`.

**What it covers:**
- Initializing `GmxClient` with a private key for transaction signing
- Checking native ETH balance (`client.get_eth_balance()`)
- Checking ERC-20 token balance (USDC) via direct contract call
- Checking and setting ERC-20 allowance for `SyntheticsRouter`
  (GMX requires approval on the Router contract, not ExchangeRouter)
- Fetching current token price from oracle (`client.oracle.get_ticker("ETH")`)
- Computing execution fee with safety multiplier (`client.fees.get_execution_fee()`)
- Setting acceptable price with 1% slippage
- Submitting `MarketIncrease` order (`client.orders.create_increase_order()`)
- EIP-1559 gas pricing (maxFeePerGas / maxPriorityFeePerGas)
- Waiting for transaction confirmation (`client.wait_for_tx()`)
- Extracting `orderKey` from receipt logs (`client.extract_order_key()`)

**Order parameters in this example:**
- Market: ETH/USD (`0x70d95587d40A2caf56bd97485aB3Eec10Bee6336`)
- Collateral: 10 USDC
- Position size: $20 (2x leverage)
- Direction: Long

**Requirements:**
- ETH balance > 0.001 (for gas + execution fee)
- USDC balance >= 10

```bash
export GMX_PRIVATE_KEY=0x...
export ARB_RPC_URL=https://arb1.arbitrum.io/rpc  # optional
python3 example_04_place_order.py
```

---

## 5. Swap Routing and Amount Calculation (Offline)

**File:** `example_05_swap_routing.py`
**Network:** None — fully offline
**Private key:** Not required

Demonstrates the SDK's swap routing engine: builds a token connectivity graph
from all 127 Arbitrum markets, finds optimal multi-hop swap paths between
any two tokens, and calculates swap amounts with fees.

**What it covers:**
- Building a markets adjacency graph from static config
  (`build_markets_adjacency_graph`)
- Finding direct swap partners for a token
- Finding all reachable tokens within up to 3 hops (`find_reachable_tokens`)
- Enumerating all possible swap paths between two tokens
  (`find_swap_paths_between_tokens`)
- Selecting the optimal path using scoring heuristics (`find_best_swap_path`)
- Using the factory-style path finder (`create_find_swap_path`)
- **Forward calculation:** Given amount in, compute amount out and fees
  (`get_swap_amounts_by_from_value`) — e.g., "Swap 1 ETH, how much USDC do I get?"
- **Reverse calculation:** Given desired amount out, compute required amount in
  (`get_swap_amounts_by_to_value`) — e.g., "I want 5000 USDC, how much ETH do I need?"

**Sample output:**
```
Markets adjacency graph built from 127 markets
Tokens in graph  23

WETH direct swap partners  3 tokens
WETH reachable tokens (up to 3 hops)  22

Best WETH -> USDC path  ['0x70d95587d40A2caf56bd97485aB3Eec10Bee6336']
Best WETH -> BTC path   ['0x70d95...', '0x47c03...']

Swap 1 ETH -> USDC
  amount out      2,497.50 USDC
  swap fee        $2.50
```

```bash
python3 example_05_swap_routing.py
```

---

## 6. Manage Positions — View and Close

**File:** `example_06_manage_position.py`
**Network:** Arbitrum RPC (reads + optionally sends transaction)
**Private key:** Required to close positions; optional for read-only viewing

Interactive position manager. Loads all open positions for the wallet,
displays comprehensive details for each one, then offers an interactive
prompt to select and close a position.

**What it covers:**
- Loading markets, tokens with prices, and all open positions in one flow
- Displaying full position details for each open position:
  - Market address and direction (LONG / SHORT)
  - Position size in USD and in tokens
  - Collateral in USD and in native token (e.g., USDC amount)
  - Entry price (computed from `size_in_usd / size_in_tokens`)
  - Current mark price (from oracle)
  - Unrealized PnL in USD, as percentage of collateral
  - Current leverage
  - Estimated liquidation price
  - Accrued borrowing fees (USD)
  - Accrued funding fees (in collateral token)
- Interactive position selection with input validation
- Computing acceptable price for close order:
  - Long close: mark price - 1% slippage (selling)
  - Short close: mark price + 1% slippage (buying back)
- Fetching decrease-order execution fee
- Checking ETH balance covers execution fee
- Confirmation prompt before submitting
- Creating a full-close `MarketDecrease` order:
  - `size_delta_usd` = full position size (100% close)
  - `initial_collateral_delta_amount` = full collateral (withdraw all)
- Waiting for confirmation and extracting order key

**Two modes of operation:**

**Read-only mode** (view positions only):
```bash
export GMX_ACCOUNT=0xYourWalletAddress
python3 example_06_manage_position.py
```

**Trading mode** (view + close positions):
```bash
export GMX_PRIVATE_KEY=0x...
python3 example_06_manage_position.py
```

**Sample output:**
```
Account  0x4899684961A377079e4ff67Bd7624e41C7041b9D
Loading markets and tokens...
  127 markets, 24 tokens
Fetching positions...

  Found 1 open position(s)

======================================================================
  [1] ETH/USD LONG
      Market          0x70d95587d40A2caf56bd97485aB3Eec10Bee6336
      Size            $       20.00  (0.009302 ETH)
      Collateral      $        9.94  (9.9400 USDC)
      Entry price     $    2,150.29
      Mark price      $    2,148.92
      PnL             $       -0.01  (-0.13%)
      Leverage        2.0x
      Liq. price      $    1,089.46
      Borrowing fee   $       0.0000
      Funding fee        0.000000 USDC
======================================================================

Enter position number to close (1-1), or 'q' to quit:
> 1

Closing ETH/USD LONG  size=$20.00
  acceptable price  $2,127.43
  execution fee     0.000144 ETH

Confirm close? (y/n):
> y

Close order submitted
  tx hash   abc123...
  explorer  https://arbiscan.io/tx/abc123...
  tx status  success
  orderKey   0x...
```

---

## Key Concepts

### Price Formats in GMX v2

GMX uses two price representations internally:

| Format | Formula | Used by |
|---|---|---|
| **Oracle compact** | `price_usd * 10^(30 - token_decimals)` | Oracle API, on-chain storage |
| **PRECISION** | `price_usd * 10^30` | `position_utils` calculations |

To convert: `precision_price = compact_price * 10^token_decimals`

To get USD from token amount: `usd_raw = token_amount * compact_price` (result is in PRECISION scale, divide by `10^30` for human-readable USD).

### Execution Fee

GMX orders require an execution fee in ETH paid upfront. The keeper that executes
the order on-chain consumes this fee; any excess is refunded. The SDK applies a 1.5x
safety multiplier to ensure the fee is always sufficient.

### ERC-20 Approval

Before placing orders with ERC-20 collateral (e.g., USDC), you must approve the
**SyntheticsRouter** contract (not ExchangeRouter) to spend your tokens. Example 04
handles this automatically.

### Order Lifecycle

1. User submits `multicall` tx to `ExchangeRouter` (creates order + deposits tokens)
2. Transaction is confirmed on-chain, `orderKey` is emitted in logs
3. GMX keeper picks up the order and executes it (~30 seconds)
4. Position is opened/closed/modified; excess execution fee is refunded
