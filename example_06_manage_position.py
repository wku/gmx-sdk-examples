"""
Example 6. View open positions and optionally close one.

Demonstrates
  - Loading markets, tokens, and positions for a wallet
  - Displaying full position details: size, collateral, entry/mark price, PnL,
    leverage, borrowing/funding fees, liquidation price
  - Interactive prompt to close a position
  - Creating a MarketDecrease order to fully close a position
"""

import asyncio
import os
from gmx_sdk import GmxClient, ARBITRUM, OrderType
from gmx_sdk.utils import format_units, PRECISION
from gmx_sdk.modules.position_utils import (
    get_entry_price, get_position_pnl_usd, get_leverage, get_liquidation_price,
)
from gmx_sdk.configs.contracts import get_contract


async def main():
    private_key = os.environ.get("GMX_PRIVATE_KEY")
    account_addr = os.environ.get("GMX_ACCOUNT")

    if not private_key and not account_addr:
        print("Set GMX_PRIVATE_KEY (to close) or GMX_ACCOUNT (read-only) env variable")
        return

    rpc_url = os.environ.get("ARB_RPC_URL", "https://arb1.arbitrum.io/rpc")

    client = GmxClient(
        chain_id=ARBITRUM,
        rpc_url=rpc_url,
        private_key=private_key,
        account_address=account_addr if not private_key else None,
    )
    can_trade = private_key is not None

    print(f"Account  {client.account}")
    if not can_trade:
        print("  (read-only mode, set GMX_PRIVATE_KEY to close positions)")

    # --- load markets, tokens, positions ---
    print("\nLoading markets and tokens...")
    markets = await client.markets.get_markets()
    tokens = await client.tokens.get_tokens_data()
    print(f"  {len(markets)} markets, {len(tokens)} tokens")

    print("Fetching positions...")
    positions = await client.positions.get_positions(markets, tokens)

    if not positions:
        print("\n  No open positions found.")
        return

    # --- display positions ---
    pos_list = list(positions.items())
    print(f"\n  Found {len(pos_list)} open position(s)\n")
    print("=" * 70)

    for idx, (key, pos) in enumerate(pos_list, 1):
        market = markets.get(pos.market_address)
        index_token = tokens.get(market.index_token_address) if market else None
        collateral_token = tokens.get(pos.collateral_token_address)

        symbol = index_token.symbol if index_token else "?"
        coll_symbol = collateral_token.symbol if collateral_token else "?"
        decimals = index_token.decimals if index_token else 18
        coll_decimals = collateral_token.decimals if collateral_token else 6

        direction = "LONG" if pos.is_long else "SHORT"
        size_usd = format_units(pos.size_in_usd, 30)
        size_tokens = format_units(pos.size_in_tokens, decimals)

        # Collateral USD (oracle compact format: amount * compact_price = USD in PRECISION)
        coll_price = collateral_token.prices.min_price if collateral_token else 0
        collateral_usd_raw = pos.collateral_amount * coll_price
        collateral_usd = format_units(collateral_usd_raw, 30)
        collateral_amount_fmt = format_units(pos.collateral_amount, coll_decimals)

        # Entry price (PRECISION format from size_in_usd / size_in_tokens)
        entry = get_entry_price(pos.size_in_usd, pos.size_in_tokens, decimals)
        entry_fmt = format_units(entry, 30) if entry else 0

        # Mark price: convert oracle compact to PRECISION for PnL
        mark_oracle = index_token.prices.min_price if index_token else 0
        mark_precision = mark_oracle * (10 ** decimals) if index_token else 0
        mark_display = format_units(mark_precision, 30)

        # PnL
        pnl = get_position_pnl_usd(
            pos.size_in_usd, pos.size_in_tokens,
            mark_precision, pos.is_long, decimals,
        )
        pnl_fmt = format_units(pnl, 30)
        pnl_pct = (pnl / collateral_usd_raw * 100) if collateral_usd_raw > 0 else 0

        # Leverage
        lev = get_leverage(pos.size_in_usd, collateral_usd_raw)

        # Fees
        borrow_fee_usd = format_units(pos.pending_borrowing_fees_usd, 30)
        funding_fee_fmt = format_units(pos.funding_fee_amount, coll_decimals)

        # Liquidation price
        liq = get_liquidation_price(
            size_in_usd=pos.size_in_usd,
            size_in_tokens=pos.size_in_tokens,
            collateral_amount=pos.collateral_amount,
            collateral_usd=collateral_usd_raw,
            collateral_decimals=coll_decimals,
            collateral_price=coll_price,
            pending_borrowing_fees_usd=pos.pending_borrowing_fees_usd,
            pending_funding_fees_usd=0,
            min_collateral_usd=1 * PRECISION,  # $1 minimum
            min_collateral_factor=50_000_000_000_000_000_000_000_000_000,  # 5%
            is_long=pos.is_long,
            index_decimals=decimals,
        )
        liq_fmt = format_units(liq, 30) if liq else None

        print(f"  [{idx}] {symbol}/USD {direction}")
        print(f"      Market          {pos.market_address}")
        print(f"      Size            ${size_usd:>12,.2f}  ({size_tokens:.6f} {symbol})")
        print(f"      Collateral      ${collateral_usd:>12,.2f}  ({collateral_amount_fmt:.4f} {coll_symbol})")
        print(f"      Entry price     ${entry_fmt:>12,.2f}")
        print(f"      Mark price      ${mark_display:>12,.2f}")
        print(f"      PnL             ${pnl_fmt:>+12,.2f}  ({pnl_pct:+.2f}%)")
        if lev:
            print(f"      Leverage        {lev / 10000:.1f}x")
        if liq_fmt:
            print(f"      Liq. price      ${liq_fmt:>12,.2f}")
        print(f"      Borrowing fee   ${borrow_fee_usd:>12,.4f}")
        print(f"      Funding fee     {funding_fee_fmt:>12,.6f} {coll_symbol}")
        print()

    print("=" * 70)

    if not can_trade:
        print("\nSet GMX_PRIVATE_KEY to enable closing positions.")
        return

    # --- ask user to close a position ---
    print(f"\nEnter position number to close (1-{len(pos_list)}), or 'q' to quit:")
    try:
        choice = input("> ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled.")
        return

    if choice.lower() in ("q", "quit", ""):
        print("Exiting.")
        return

    try:
        pos_idx = int(choice) - 1
        if pos_idx < 0 or pos_idx >= len(pos_list):
            raise ValueError
    except ValueError:
        print(f"Invalid choice: {choice}")
        return

    pos_key, pos = pos_list[pos_idx]
    market = markets.get(pos.market_address)
    index_token = tokens.get(market.index_token_address) if market else None
    decimals = index_token.decimals if index_token else 18
    symbol = index_token.symbol if index_token else "?"
    direction = "LONG" if pos.is_long else "SHORT"

    # Mark price for acceptable price calculation
    mark_oracle = index_token.prices.min_price if index_token else 0
    mark_precision = mark_oracle * (10 ** decimals)

    # For closing: long needs min price (selling), short needs max price (buying back)
    if pos.is_long:
        acceptable_price = int(mark_precision * 0.99)  # 1% slippage below mark
    else:
        mark_oracle_max = index_token.prices.max_price if index_token else 0
        mark_precision_max = mark_oracle_max * (10 ** decimals)
        acceptable_price = int(mark_precision_max * 1.01)  # 1% slippage above mark

    size_usd_fmt = format_units(pos.size_in_usd, 30)
    print(f"\nClosing {symbol}/USD {direction}  size=${size_usd_fmt:,.2f}")
    print(f"  acceptable price  ${format_units(acceptable_price, 30):,.2f}")

    # --- execution fee ---
    fee_data = await client.fees.get_execution_fee("decrease")
    exec_fee = fee_data["feeTokenAmount"]
    print(f"  execution fee     {exec_fee / 10**18:.6f} ETH")

    # Check ETH balance
    eth_balance = await client.get_eth_balance()
    if eth_balance < exec_fee:
        print(f"  Insufficient ETH for execution fee ({eth_balance / 10**18:.6f} < {exec_fee / 10**18:.6f})")
        return

    print("\nConfirm close? (y/n):")
    try:
        confirm = input("> ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled.")
        return

    if confirm not in ("y", "yes"):
        print("Cancelled.")
        return

    # --- close position (full size, withdraw all collateral) ---
    result = await client.orders.create_decrease_order(
        market_address=pos.market_address,
        initial_collateral_address=pos.collateral_token_address,
        initial_collateral_delta_amount=pos.collateral_amount,
        size_delta_usd=pos.size_in_usd,
        is_long=pos.is_long,
        acceptable_price=acceptable_price,
        execution_fee=exec_fee,
        order_type=OrderType.MarketDecrease,
        index_token_decimals=decimals,
        slippage_bps=100,
    )

    print(f"\nClose order submitted")
    print(f"  tx hash   {result.tx_hash}")
    print(f"  explorer  https://arbiscan.io/tx/{result.tx_hash}")

    print("\nWaiting for confirmation...")
    receipt = await client.wait_for_tx(result.tx_hash, timeout=60)
    tx_status = receipt.get("status", 0)
    print(f"  tx status  {'success' if tx_status == 1 else 'reverted'}")

    if tx_status == 1:
        order_key = client.extract_order_key(receipt.get("logs", []))
        if order_key:
            print(f"  orderKey   {order_key}")
            print(f"\n  Position close order created. Keeper will execute within ~30 seconds.")
        else:
            print("  orderKey not found in receipt logs")


if __name__ == "__main__":
    asyncio.run(main())
