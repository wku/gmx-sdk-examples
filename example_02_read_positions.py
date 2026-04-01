"""
Example 2. Read open positions for a given wallet address.

Demonstrates
  - GmxClient with account_address (read-only)
  - Loading markets from on-chain SyntheticsReader
  - Loading token data with live prices
  - Querying positions via getAccountPositionInfoList
  - Calculating PnL, leverage, entry price
"""

import asyncio
from gmx_sdk import GmxClient, ARBITRUM
from gmx_sdk.utils import format_units, PRECISION
from gmx_sdk.modules.position_utils import (
    get_entry_price, get_position_pnl_usd, get_leverage,
)


ACCOUNT = "0x4899684961A377079e4ff67Bd7624e41C7041b9D"  # example wallet


async def main():
    client = GmxClient(
        chain_id=ARBITRUM,
        rpc_url="https://arb1.arbitrum.io/rpc",
        account_address=ACCOUNT,
    )

    # --- load markets and tokens ---
    print(f"Loading markets for {ACCOUNT[:10]}...")
    markets = await client.markets.get_markets()
    print(f"  loaded {len(markets)} markets")

    tokens = await client.tokens.get_tokens_data()
    print(f"  loaded {len(tokens)} tokens with prices")

    # --- fetch positions ---
    print("\nFetching positions...")
    positions = await client.positions.get_positions(markets, tokens)

    if not positions:
        print("  no open positions found")
        return

    print(f"  found {len(positions)} open position(s)\n")

    for key, pos in positions.items():
        # find token info
        market = markets.get(pos.market_address)
        index_token = tokens.get(market.index_token_address) if market else None
        collateral_token = tokens.get(pos.collateral_token_address)

        symbol = index_token.symbol if index_token else "?"
        coll_symbol = collateral_token.symbol if collateral_token else "?"
        decimals = index_token.decimals if index_token else 18

        size_usd = format_units(pos.size_in_usd, 30)

        # Oracle prices are in compact format: price_usd * 10^(30 - token_decimals)
        # Position utils expect PRECISION format:  price_usd * 10^30
        # Convert: precision_price = oracle_price * 10^token_decimals

        # Collateral USD: amount * oracle_price = USD in PRECISION format
        coll_price = collateral_token.prices.min_price if collateral_token else 0
        collateral_usd_raw = pos.collateral_amount * coll_price  # in PRECISION
        collateral_usd = format_units(collateral_usd_raw, 30)

        # Entry price (already in PRECISION format from size_in_usd / size_in_tokens)
        entry = get_entry_price(pos.size_in_usd, pos.size_in_tokens, decimals)
        entry_fmt = format_units(entry, 30) if entry else 0

        # Mark price: convert oracle format to PRECISION for display and PnL calc
        mark_oracle = index_token.prices.min_price if index_token else 0
        mark_precision = mark_oracle * (10 ** decimals) if index_token else 0
        mark_display = format_units(mark_precision, 30)

        # PnL uses PRECISION-format price
        pnl = get_position_pnl_usd(
            pos.size_in_usd, pos.size_in_tokens,
            mark_precision, pos.is_long, decimals,
        )
        pnl_fmt = format_units(pnl, 30)

        lev = get_leverage(pos.size_in_usd, collateral_usd_raw) if collateral_usd_raw > 0 else None

        direction = "LONG" if pos.is_long else "SHORT"
        print(f"  {symbol}/USD {direction}")
        print(f"    size         ${size_usd:>12,.2f}")
        print(f"    collateral   ${collateral_usd:>12,.2f} ({coll_symbol})")
        print(f"    entry price  ${entry_fmt:>12,.2f}")
        print(f"    mark price   ${mark_display:>12,.2f}")
        print(f"    PnL          ${pnl_fmt:>+12,.2f}")
        if lev:
            print(f"    leverage     {lev / 10000:.1f}x")
        print()


if __name__ == "__main__":
    asyncio.run(main())
