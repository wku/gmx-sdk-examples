"""
Example 1. Read market data, token prices, find best market for a given token.

Demonstrates
  - GmxClient initialization (read-only, no private key needed)
  - Oracle API for tickers
  - Static tokens / markets lookup
  - Formatted price output
"""

import asyncio
from gmx_sdk import GmxClient, ARBITRUM
from gmx_sdk.configs.tokens_static import get_static_token_by_symbol, get_static_tokens
from gmx_sdk.configs.markets_static import get_static_markets, get_market_by_token_address
from gmx_sdk.utils import format_units


async def main():
    # --- init (read-only, no private key) ---
    client = GmxClient(
        chain_id=ARBITRUM,
        rpc_url="https://arb1.arbitrum.io/rpc",
    )

    # --- fetch live prices from oracle ---
    print("Fetching tickers from GMX oracle...")
    try:
        tickers = await client.oracle.get_tickers()
        print(f"  received {len(tickers)} tickers\n")
    except Exception as e:
        print(f"  network error (expected if running offline): {e}")
        print("  falling back to static data only\n")
        tickers = []

    # --- show top-10 by symbol ---
    interesting = ["ETH", "BTC", "SOL", "ARB", "LINK", "DOGE", "AVAX", "UNI", "AAVE", "OP"]
    for symbol in interesting:
        ticker = next((t for t in tickers if t.token_symbol == symbol), None)
        if not ticker:
            continue
        mid = ticker.mid_price / 10 ** ticker.oracle_decimals
        print(f"  {symbol:6s}  ${mid:>12,.2f}")

    # --- static token lookup ---
    print("\nStatic token data (offline)")
    usdc = get_static_token_by_symbol(ARBITRUM, "USDC")
    print(f"  USDC address   {usdc['address']}")
    print(f"  USDC decimals  {usdc['decimals']}")
    print(f"  USDC stable    {usdc.get('isStable', False)}")

    eth_token = get_static_token_by_symbol(ARBITRUM, "ETH")
    print(f"  ETH native     {eth_token.get('isNative', False)}")

    # --- find market for ETH ---
    weth_addr = get_static_token_by_symbol(ARBITRUM, "WETH")["address"]
    eth_market = get_market_by_token_address(ARBITRUM, weth_addr)
    if eth_market:
        print(f"\nETH/USD market")
        print(f"  market token   {eth_market['marketTokenAddress']}")
        print(f"  long token     {eth_market['longTokenAddress']}")
        print(f"  short token    {eth_market['shortTokenAddress']}")

    # --- count available markets ---
    all_markets = get_static_markets(ARBITRUM)
    print(f"\nTotal Arbitrum markets  {len(all_markets)}")
    print(f"Total Arbitrum tokens   {len(get_static_tokens(ARBITRUM))}")


if __name__ == "__main__":
    asyncio.run(main())
