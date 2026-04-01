"""
Example 5. Swap routing and amount calculation.

Demonstrates
  - Building markets adjacency graph from static data
  - Finding swap paths between any two tokens
  - Finding reachable tokens from a starting token
  - Calculating swap amounts with fees
  - Selecting optimal swap path
"""

from gmx_sdk import ARBITRUM
from gmx_sdk.utils import PRECISION, format_units
from gmx_sdk.configs.markets_static import get_static_markets
from gmx_sdk.configs.tokens_static import get_static_token_by_symbol
from gmx_sdk.modules.swap import (
    build_markets_adjacency_graph,
    find_reachable_tokens,
    find_swap_paths_between_tokens,
)
from gmx_sdk.modules.swap_strategy import (
    create_find_swap_path,
    find_best_swap_path,
    score_swap_path,
)
from gmx_sdk.modules.swap_values import (
    get_swap_amounts_by_from_value,
    get_swap_amounts_by_to_value,
)


def main():
    # --- build routing graph from static market configs ---
    markets = get_static_markets(ARBITRUM)
    graph = build_markets_adjacency_graph(markets)
    print(f"Markets adjacency graph built from {len(markets)} markets")
    print(f"Tokens in graph  {len(graph)}\n")

    # --- show connectivity for WETH ---
    weth_addr = get_static_token_by_symbol(ARBITRUM, "WETH")["address"]
    usdc_addr = get_static_token_by_symbol(ARBITRUM, "USDC")["address"]
    wbtc_addr = get_static_token_by_symbol(ARBITRUM, "BTC")["address"]

    weth_neighbors = list(graph.get(weth_addr, {}).keys())
    print(f"WETH direct swap partners  {len(weth_neighbors)} tokens")

    # --- find reachable tokens ---
    reachable = find_reachable_tokens(graph)
    weth_reachable = reachable.get(weth_addr, [])
    print(f"WETH reachable tokens (up to 3 hops)  {len(weth_reachable)}\n")

    # --- find all swap paths ---
    all_paths = find_swap_paths_between_tokens(graph)

    # --- ETH -> USDC (direct) ---
    eth_to_usdc = all_paths.get(weth_addr, {}).get(usdc_addr, [])
    print(f"WETH -> USDC paths  {len(eth_to_usdc)}")
    for i, path in enumerate(eth_to_usdc[:3]):
        print(f"  path {i+1}  intermediates = {path if path else '(direct)'}")

    # --- ETH -> BTC (may need 2 hops) ---
    eth_to_btc = all_paths.get(weth_addr, {}).get(wbtc_addr, [])
    btc_to_eth = all_paths.get(wbtc_addr, {}).get(weth_addr, [])
    all_eth_btc = eth_to_btc + [list(reversed(p)) for p in btc_to_eth]
    print(f"\nWETH <-> BTC paths  {len(all_eth_btc)}")
    for i, path in enumerate(all_eth_btc[:3]):
        print(f"  path {i+1}  intermediates = {path if path else '(direct)'}")

    # --- find best path using strategy ---
    best = find_best_swap_path(graph, weth_addr, usdc_addr, all_paths)
    print(f"\nBest WETH -> USDC path  {best}")

    best2 = find_best_swap_path(graph, weth_addr, wbtc_addr, all_paths)
    print(f"Best WETH -> BTC path   {best2}")

    # --- use factory-style path finder ---
    find_path = create_find_swap_path(graph, weth_addr, usdc_addr, all_paths)
    markets_path = find_path()
    print(f"\nFactory path WETH -> USDC  {markets_path}")

    # =============================================
    # Swap amount calculation
    # =============================================
    print("\n=== Swap Amount Calculations ===\n")

    # Swap 1 ETH -> USDC
    eth_price = 2500 * PRECISION
    usdc_price = 1 * PRECISION

    result = get_swap_amounts_by_from_value(
        token_in_decimals=18,
        token_in_price=eth_price,
        token_out_decimals=6,
        token_out_price=usdc_price,
        amount_in=1 * 10**18,                     # 1 ETH
        swap_fee_factor=PRECISION // 1000,         # 0.1%
    )
    print(f"Swap 1 ETH -> USDC")
    print(f"  amount in       1.0 ETH")
    print(f"  usd in          ${format_units(result['usdIn'], 30):,.2f}")
    print(f"  amount out      {format_units(result['amountOut'], 6):,.2f} USDC")
    print(f"  swap fee        ${format_units(result['swapFeeUsd'], 30):,.2f}")

    # Reverse - how much ETH to get 5000 USDC
    result2 = get_swap_amounts_by_to_value(
        token_in_decimals=18,
        token_in_price=eth_price,
        token_out_decimals=6,
        token_out_price=usdc_price,
        amount_out=5000 * 10**6,                  # 5000 USDC
        swap_fee_factor=PRECISION // 1000,
    )
    print(f"\nSwap ? ETH -> 5000 USDC")
    print(f"  amount in       {format_units(result2['amountIn'], 18):.6f} ETH")
    print(f"  usd in          ${format_units(result2['usdIn'], 30):,.2f}")
    print(f"  amount out      {format_units(result2['amountOut'], 6):,.2f} USDC")
    print(f"  swap fee        ${format_units(result2['swapFeeUsd'], 30):,.2f}")


if __name__ == "__main__":
    main()
