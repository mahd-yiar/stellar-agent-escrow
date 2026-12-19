"""One-command live demo on Stellar testnet (free friendbot funds).

Proves both escrow paths end-to-end:
  1. Happy path: buyer locks 5 XLM, seller delivers, seller claims.
  2. Refund path: buyer locks 5 XLM with a 25s deadline, seller never
     delivers, buyer reclaims after the deadline.

Writes proof.json with every tx hash and explorer link.

    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
    .venv/bin/python demo.py
"""
import json
import time

from stellar_sdk import Keypair

from escrow import AgentEscrow

EXPLORER = "https://stellar.expert/explorer/testnet/tx/{}"


def main() -> None:
    escrow = AgentEscrow(mainnet=False)
    buyer, seller = Keypair.random(), Keypair.random()
    print("Funding buyer/seller via friendbot (testnet)...")
    escrow.fund_testnet(buyer)
    escrow.fund_testnet(seller)

    print("\n[1/2] Happy path: lock -> deliver -> seller claims")
    job = escrow.lock(
        buyer,
        seller.public_key,
        amount="5",
        deliverable=b"research-report-v1: sourced market summary",
        deadline_seconds=3600,
    )
    print(f"  lock tx   {job.lock_tx}")
    claim_tx = escrow.claim(seller, job.balance_id)
    print(f"  claim tx  {claim_tx}")

    print("\n[2/2] Refund path: lock (25s deadline) -> no delivery -> buyer reclaims")
    job2 = escrow.lock(
        buyer,
        seller.public_key,
        amount="5",
        deliverable=b"data-extraction-v1: 1000 rows CSV",
        deadline_seconds=25,
    )
    print(f"  lock tx   {job2.lock_tx}")
    print("  waiting for deadline to pass...")
    time.sleep(30)
    refund_tx = escrow.claim(buyer, job2.balance_id)
    print(f"  refund tx {refund_tx}")

    proof = {
        "network": "stellar-testnet",
        "buyer": buyer.public_key,
        "seller": seller.public_key,
        "happy_path": {
            "amount_xlm": job.amount,
            "deliverable_sha256": job.deliverable_sha256,
            "lock_tx": job.lock_tx,
            "claim_tx": claim_tx,
            "explorer_lock": EXPLORER.format(job.lock_tx),
            "explorer_claim": EXPLORER.format(claim_tx),
        },
        "refund_path": {
            "amount_xlm": job2.amount,
            "deliverable_sha256": job2.deliverable_sha256,
            "deadline_seconds": job2.deadline_seconds,
            "lock_tx": job2.lock_tx,
            "refund_tx": refund_tx,
            "explorer_lock": EXPLORER.format(job2.lock_tx),
            "explorer_refund": EXPLORER.format(refund_tx),
        },
    }
    with open("proof.json", "w") as f:
        json.dump(proof, f, indent=2)
    print("\nproof.json written:")
    print(json.dumps(proof, indent=2))


if __name__ == "__main__":
    main()
