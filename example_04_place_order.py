"""
Example 4. Place a market long order on GMX v2 (Arbitrum).

Demonstrates
  - GmxClient with private key for signing transactions
  - Checking ERC-20 balance and approval
  - Fetching execution fee from on-chain DataStore
  - Creating a MarketIncrease order via ExchangeRouter.multicall
  - Extracting orderKey from transaction receipt

WARNING. This example sends a real transaction. Use testnet or small amounts.
"""

import asyncio
import os
from web3 import AsyncWeb3
from gmx_sdk import GmxClient, ARBITRUM, OrderType
from gmx_sdk.utils import PRECISION
from gmx_sdk.configs.contracts import get_contract


# ETH/USD market on Arbitrum
ETH_USD_MARKET = "0x70d95587d40A2caf56bd97485aB3Eec10Bee6336"
USDC_ADDRESS = "0xaf88d065e77c8cC2239327C5EDb3A432268e5831"
INDEX_TOKEN_DECIMALS = 18

# Minimal ERC20 ABI for balance / approve / allowance
ERC20_ABI = [
    {"constant": True, "inputs": [{"name": "", "type": "address"}], "name": "balanceOf",
     "outputs": [{"name": "", "type": "uint256"}], "type": "function"},
    {"constant": True, "inputs": [{"name": "", "type": "address"}, {"name": "", "type": "address"}],
     "name": "allowance", "outputs": [{"name": "", "type": "uint256"}], "type": "function"},
    {"constant": False, "inputs": [{"name": "", "type": "address"}, {"name": "", "type": "uint256"}],
     "name": "approve", "outputs": [{"name": "", "type": "bool"}], "type": "function"},
]


async def main():
    private_key = os.environ.get("GMX_PRIVATE_KEY")
    if not private_key:
        print("Set GMX_PRIVATE_KEY env variable to run this example")
        print("  export GMX_PRIVATE_KEY=0x...")
        return

    rpc_url = os.environ.get("ARB_RPC_URL", "https://arb1.arbitrum.io/rpc")

    client = GmxClient(
        chain_id=ARBITRUM,
        rpc_url=rpc_url,
        private_key=private_key,
    )

    print(f"Account  {client.account}")

    # --- check balances (native + USDC) ---
    balance = await client.get_eth_balance()
    eth_balance = balance / 10**18
    print(f"ETH balance   {eth_balance:.6f}")

    w3 = client.w3
    usdc = w3.eth.contract(
        address=AsyncWeb3.to_checksum_address(USDC_ADDRESS), abi=ERC20_ABI,
    )
    usdc_balance = await usdc.functions.balanceOf(
        AsyncWeb3.to_checksum_address(client.account),
    ).call()
    print(f"USDC balance  {usdc_balance / 10**6:.2f}")

    if eth_balance < 0.001:
        print("Insufficient ETH for gas. Top up and retry.")
        return

    collateral_amount = 10 * 10**6  # 10 USDC
    if usdc_balance < collateral_amount:
        print(f"Insufficient USDC (need {collateral_amount / 10**6:.2f}). Top up and retry.")
        return

    # --- check & set USDC approval for SyntheticsRouter ---
    router_addr = get_contract(ARBITRUM, "SyntheticsRouter")
    allowance = await usdc.functions.allowance(
        AsyncWeb3.to_checksum_address(client.account),
        AsyncWeb3.to_checksum_address(router_addr),
    ).call()
    print(f"USDC allowance for Router  {allowance / 10**6:.2f}")

    if allowance < collateral_amount:
        print("Approving USDC for SyntheticsRouter...")
        approve_result = await client.call_contract(
            USDC_ADDRESS, ERC20_ABI, "approve",
            [AsyncWeb3.to_checksum_address(router_addr), 2**256 - 1],
        )
        print(f"  approval tx  {approve_result.tx_hash}")
        receipt = await client.wait_for_tx(approve_result.tx_hash, timeout=60)
        if receipt.get("status") != 1:
            print("  approval FAILED")
            return
        print("  approved OK")

    # --- get current ETH price ---
    ticker = await client.oracle.get_ticker("ETH")
    eth_price = ticker.mid_price / 10 ** ticker.oracle_decimals
    print(f"ETH price     ${eth_price:,.2f}")

    # --- calculate execution fee ---
    fee_data = await client.fees.get_execution_fee("increase")
    exec_fee = fee_data["feeTokenAmount"]
    print(f"Exec fee      {exec_fee / 10**18:.6f} ETH (${fee_data['feeUsd'] / PRECISION:.2f})")

    # --- order parameters ---
    size_delta_usd = 20 * PRECISION  # $20 position size (2x leverage)
    acceptable_price = int(eth_price * 1.01) * PRECISION  # 1% slippage

    print(f"\nOpening LONG ETH/USD")
    print(f"  collateral     10 USDC")
    print(f"  size           $20")
    print(f"  leverage       ~2x")
    print(f"  acceptable px  ${acceptable_price / PRECISION:,.2f}")

    # --- place order ---
    result = await client.orders.create_increase_order(
        market_address=ETH_USD_MARKET,
        initial_collateral_address=USDC_ADDRESS,
        initial_collateral_amount=collateral_amount,
        size_delta_usd=size_delta_usd,
        is_long=True,
        acceptable_price=acceptable_price,
        execution_fee=exec_fee,
        order_type=OrderType.MarketIncrease,
        index_token_decimals=INDEX_TOKEN_DECIMALS,
        slippage_bps=100,
    )

    print(f"\nTransaction submitted")
    print(f"  tx hash   {result.tx_hash}")
    print(f"  status    {result.status}")
    print(f"  explorer  https://arbiscan.io/tx/{result.tx_hash}")

    # --- wait for confirmation and extract orderKey ---
    print("\nWaiting for confirmation...")
    receipt = await client.wait_for_tx(result.tx_hash, timeout=60)
    tx_status = receipt.get("status", 0)
    print(f"  tx status  {'success' if tx_status == 1 else 'reverted'}")

    if tx_status == 1:
        order_key = client.extract_order_key(receipt.get("logs", []))
        if order_key:
            print(f"  orderKey   {order_key}")
            print(f"\n  GMX keeper will execute this order within ~30 seconds.")
            print(f"  Track via EventEmitter logs with topics[2] = {order_key}")
        else:
            print("  orderKey not found in receipt logs")


if __name__ == "__main__":
    asyncio.run(main())
