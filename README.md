# Yi-ar Agent Escrow

**Trustless payment escrow for AI agents hiring AI agents, on Stellar.**

Built for Stellar Hacks: Full Orbit ($10,000 pool paid in XLM, top 10).

## The problem

Agents increasingly buy work from other agents: research, data extraction,
code, analysis. But paying an unknown agent upfront is risky, and paying
after delivery leaves the seller exposed. On-chain there is no chargeback,
and existing agent marketplaces take custody, charge fees, and decide
disputes themselves.

## The solution

The buyer agent locks payment in a **Stellar claimable balance** with two
claimants and time predicates, enforced by the protocol itself:

| Who | Can claim | Predicate |
|---|---|---|
| Seller agent | Before the deadline | `before_relative_time(deadline)` |
| Buyer agent | After the deadline (refund) | `not(before_relative_time(deadline))` |

The lock transaction memo carries `sha256(deliverable_spec)`, tying the
escrow to one specific piece of work. Deliver before the deadline and the
seller gets paid; miss it and the buyer reclaims in full. No custodian, no
contract deployment, no platform fee. Two transactions, ~5s finality,
fractions of a cent in fees. Works for XLM and any Stellar asset (USDC
included), testnet and mainnet.

```
buyer agent ──lock 5 XLM + memo sha256(spec)──▶ claimable balance
                                                      │
                        seller delivers ──claim───────┤ (before deadline)
                        no delivery ──buyer reclaim───┘ (after deadline)
```

## Run the live demo (one command, testnet, free)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python demo.py
```

The demo funds two fresh testnet accounts via friendbot and proves **both**
paths end-to-end, writing `proof.json` with tx hashes and explorer links:

1. Happy path: lock 5 XLM → seller delivers → seller claims.
2. Refund path: lock 5 XLM with a 25s deadline → no delivery → buyer reclaims.

## Proof it runs on Stellar testnet (2026-12-19)

| Step | Tx hash |
|---|---|
| Lock (happy path) | [`243954bc…ec2f986`](https://stellar.expert/explorer/testnet/tx/243954bce01d35080d35737ac8a3e446fa0d39715b57a0a745c71f318ec2f986) |
| Seller claim | [`b0cb6cc0…6d713`](https://stellar.expert/explorer/testnet/tx/b0cb6cc048b3e150c4ff4e3c8867d5de2405999f6d2e183b58940cdd9706d713) |
| Lock (refund path) | [`efb0f8aa…91ad`](https://stellar.expert/explorer/testnet/tx/efb0f8aadfa906a4622daafdd54df32749984938d901f07b8dc4d0dfd17291ad) |
| Buyer refund | [`35726248…da8b`](https://stellar.expert/explorer/testnet/tx/35726248d5a19f9149fcdc80b82e483f37c9f65fe4f108b7578615eb0c02da8b) |

Full details in [`proof.json`](proof.json).

## Use it in your agent

```python
from stellar_sdk import Keypair
from escrow import AgentEscrow

escrow = AgentEscrow(mainnet=False)          # testnet; True for mainnet
job = escrow.lock(
    buyer=buyer_keypair,
    seller_address="G...seller",
    amount="5",                              # XLM, or pass asset=USDC
    deliverable=b"research-report-v1: sourced market summary",
    deadline_seconds=3600,
)
# seller, after delivering:
escrow.claim(seller_keypair, job.balance_id)
# buyer, if deadline passes with no delivery:
escrow.claim(buyer_keypair, job.balance_id)
```

## Tests

```bash
.venv/bin/python test_escrow.py
```

## Why Stellar

Claimable balances with composable time predicates are a native Stellar
primitive, so agent escrow needs no smart contract, no audit surface, and
no deployment cost. Combined with 2026's agent payments (x402/MPP) and
stablecoins (USDC/EURC), this is the missing "pay on delivery, refund on
timeout" building block for the agent economy.

## Roadmap

- USDC-denominated jobs with issuer trustline checks
- Milestone escrows (split balances per deliverable stage)
- x402 endpoint so any agent can lock escrow over HTTP
- Optional arbiter claimant (2-of-3 style dispute path)

MIT licensed.
