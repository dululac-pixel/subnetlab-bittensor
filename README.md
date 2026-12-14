# SubnetLab — Incentive-Mechanism Stress-Test Toolkit for Bittensor

Track 2 (Developer Tools & Infrastructure), 2026 Bittensor Global Hackathon.

Subnet owners tune scoring rules blind: a rule that looks fair on paper can leak
half the emissions to sybils and copycats. SubnetLab simulates a subnet epoch
locally — honest, sybil, copycat, and lazy miners scored by validators — and
reports exactly how much reward each gaming strategy extracts per identity,
before you spend testnet/mainnet registration cost.

## Run

```bash
python3 subnetlab.py --scenario all        # naive vs anti-copy vs stake-blend
python3 subnetlab.py --scenario naive --miners 128 --seed 7
```

Stdlib only, deterministic per seed. Tests: `python3 -m pytest tests -q`
(or run the four test functions directly).

## Measured result (64 miners, seed 42)

| Scenario | Gaming leak | Sybil advantage/identity | Copycat advantage/identity | Honest share |
|---|---|---|---|---|
| naive scoring | 44.81% | 0.873× | 1.334× | 55.19% |
| + copy penalty & novelty bonus | 21.10% | 0.305× | 0.323× | 78.91% |
| + stake blend | 18.72% | 0.229× | 0.323× | 81.28% |

Copycats earn 33% more per identity than honest miners under naive scoring;
the anti-copy rule cuts total gaming leak by more than half.

## Roadmap to submission
- Import real metagraph snapshots (btcli query metagraph --json) as miner sets
- Validator weight-matrix replay, emission projection per netuid
- Web dashboard for scenario comparison

## Robustness (20 seeds)
`python3 subnetlab.py --sweep 20` — mean gaming leak: naive 43.88%, anti-copy 21.15%, stake-blend 18.82%.
Dashboard: open `dashboard.html` (interactive sliders, no build step).
