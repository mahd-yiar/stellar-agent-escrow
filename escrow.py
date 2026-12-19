"""Yi-ar Agent Escrow: trustless agent-to-agent payment escrow on Stellar.

Problem: AI agents increasingly hire each other (research, data, code),
but paying an unknown agent upfront is risky and paying after delivery
leaves the seller exposed. There is no chargeback on-chain.

Solution: the buyer locks payment in a Stellar claimable balance with
two claimants and time predicates, enforced by the protocol itself:

  * Seller agent can claim before the deadline (deliver, then get paid).
  * Buyer agent can reclaim after the deadline (no delivery, full refund).

The lock transaction memo carries sha256(deliverable_spec), tying the
escrow to one specific piece of work. No custodian, no smart contract
deployment, no platform fee: two transactions, ~5 second finality,
fractions of a cent in fees. Works for XLM and any Stellar asset
(USDC included) on testnet and mainnet.

Testnet demo:  python demo.py   (friendbot funds, no real money)
"""
from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass

import requests
from stellar_sdk import (
    Asset,
    Claimant,
    ClaimClaimableBalance,
    ClaimPredicate,
    CreateClaimableBalance,
    Keypair,
    Network,
    Server,
    TransactionBuilder,
)

TESTNET_HORIZON = "https://horizon-testnet.stellar.org"
MAINNET_HORIZON = "https://horizon.stellar.org"


@dataclass
class Escrow:
    balance_id: str
    lock_tx: str
    buyer: str
    seller: str
    amount: str
    asset_code: str
    deliverable_sha256: str
    deadline_seconds: int


class AgentEscrow:
    """Escrow client. Defaults to testnet; pass mainnet=True for real funds."""

    def __init__(self, mainnet: bool = False):
        self.mainnet = mainnet
        self.horizon = MAINNET_HORIZON if mainnet else TESTNET_HORIZON
        self.passphrase = (
            Network.PUBLIC_NETWORK_PASSPHRASE
            if mainnet
            else Network.TESTNET_NETWORK_PASSPHRASE
        )
        self.server = Server(self.horizon)

    # -- helpers ---------------------------------------------------------
    def _submit(self, signer: Keypair, op, memo: str | None = None) -> dict:
        account = self.server.load_account(signer.public_key)
        builder = TransactionBuilder(account, self.passphrase, base_fee=1000)
        builder.append_operation(op)
        if memo:
            builder.add_text_memo(memo[:28])  # Stellar text memo limit
        tx = builder.set_timeout(60).build()
        tx.sign(signer)
        return self.server.submit_transaction(tx)

    def fund_testnet(self, keypair: Keypair) -> None:
        if self.mainnet:
            raise ValueError("friendbot is testnet-only")
        r = requests.get(
            f"https://friendbot.stellar.org?addr={keypair.public_key}", timeout=30
        )
        r.raise_for_status()

    # -- core flow -------------------------------------------------------
    def lock(
        self,
        buyer: Keypair,
        seller_address: str,
        amount: str,
        deliverable: bytes,
        deadline_seconds: int = 3600,
        asset: Asset | None = None,
    ) -> Escrow:
        """Lock `amount` for the seller until the deadline, then refundable."""
        asset = asset or Asset.native()
        digest = hashlib.sha256(deliverable).hexdigest()
        claimants = [
            # Seller: claimable only before the deadline.
            Claimant(
                destination=seller_address,
                predicate=ClaimPredicate.predicate_before_relative_time(
                    deadline_seconds
                ),
            ),
            # Buyer: reclaimable only after the deadline (refund path).
            Claimant(
                destination=buyer.public_key,
                predicate=ClaimPredicate.predicate_not(
                    ClaimPredicate.predicate_before_relative_time(deadline_seconds)
                ),
            ),
        ]
        result = self._submit(
            buyer,
            CreateClaimableBalance(
                asset=asset, amount=amount, claimants=claimants
            ),
            memo=digest[:28],
        )
        balance_id = self._find_balance(buyer.public_key, seller_address)
        return Escrow(
            balance_id=balance_id,
            lock_tx=result["hash"],
            buyer=buyer.public_key,
            seller=seller_address,
            amount=amount,
            asset_code=asset.code,
            deliverable_sha256=digest,
            deadline_seconds=deadline_seconds,
        )

    def _find_balance(self, sponsor: str, claimant: str) -> str:
        for _ in range(10):
            r = requests.get(
                f"{self.horizon}/claimable_balances",
                params={"claimant": claimant, "limit": 20},
                timeout=30,
            )
            r.raise_for_status()
            for rec in r.json()["_embedded"]["records"]:
                if rec.get("sponsor") == sponsor:
                    return rec["id"]
            time.sleep(2)
        raise RuntimeError("claimable balance not found after lock")

    def claim(self, claimant: Keypair, balance_id: str) -> str:
        """Seller claims before deadline, or buyer reclaims after it."""
        result = self._submit(
            claimant, ClaimClaimableBalance(balance_id=balance_id)
        )
        return result["hash"]

    def balance(self, address: str) -> str:
        r = requests.get(f"{self.horizon}/accounts/{address}", timeout=30)
        r.raise_for_status()
        for b in r.json()["balances"]:
            if b["asset_type"] == "native":
                return b["balance"]
        return "0"
