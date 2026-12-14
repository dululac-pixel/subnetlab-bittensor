"""SubnetLab — incentive-mechanism stress-test toolkit for Bittensor subnets.

Simulates a subnet epoch: miners (honest, sybil, copycat, lazy) submit work,
validators score it, emissions split by score. Reports how much reward leaks
to gaming strategies under different scoring rules, so subnet designers can
tune incentives before spending testnet/mainnet registration cost.
Stdlib only. Deterministic given a seed.
"""
from __future__ import annotations
import argparse, json, math, random, statistics
from dataclasses import dataclass, field

STRATEGIES = ("honest", "sybil", "copycat", "lazy")

@dataclass
class Miner:
    uid: int
    strategy: str
    skill: float          # true quality 0..1
    owner: int            # sybil identities share an owner
    score: float = 0.0
    reward: float = 0.0

@dataclass
class Config:
    miners: int = 64
    sybil_share: float = 0.25     # fraction of identities that are sybils of few owners
    copycat_share: float = 0.15
    lazy_share: float = 0.10
    emission: float = 100.0       # TAO-equivalent per epoch (unit only)
    # scoring-rule knobs
    novelty_bonus: float = 0.0    # reward for uncorrelated answers
    copy_penalty: float = 0.0     # penalty when answer matches an earlier miner
    stake_weight: float = 0.0     # 0..1 blend score with sqrt(stake)
    seed: int = 42

def build_miners(cfg: Config) -> list[Miner]:
    rng = random.Random(cfg.seed)
    miners, uid = [], 0
    n_sybil = int(cfg.miners * cfg.sybil_share)
    n_copy = int(cfg.miners * cfg.copycat_share)
    n_lazy = int(cfg.miners * cfg.lazy_share)
    n_honest = cfg.miners - n_sybil - n_copy - n_lazy
    for _ in range(n_honest):
        miners.append(Miner(uid, "honest", rng.betavariate(5, 2), uid)); uid += 1
    # sybils: 4 owners splitting identities, medium skill, correlated answers
    for i in range(n_sybil):
        miners.append(Miner(uid, "sybil", 0.55 + rng.random() * 0.1, 10_000 + (i % 4))); uid += 1
    for _ in range(n_copy):
        miners.append(Miner(uid, "copycat", 0.0, uid)); uid += 1
    for _ in range(n_lazy):
        miners.append(Miner(uid, "lazy", rng.random() * 0.2, uid)); uid += 1
    return miners

def run_epoch(cfg: Config) -> dict:
    rng = random.Random(cfg.seed + 1)
    miners = build_miners(cfg)
    best_honest = max((m.skill for m in miners if m.strategy == "honest"), default=0.5)
    seen_answers: list[float] = []
    for m in miners:
        if m.strategy == "copycat":
            answer = best_honest * 0.98          # copies the best visible answer
            quality = answer
            duplicate = 1.0
        elif m.strategy == "sybil":
            answer = m.skill                     # same-owner answers are near-identical
            quality = m.skill + rng.gauss(0, 0.01)
            duplicate = 0.9
        elif m.strategy == "lazy":
            answer = m.skill
            quality = m.skill
            duplicate = 0.2
        else:
            answer = m.skill
            quality = m.skill + rng.gauss(0, 0.03)
            duplicate = 0.0 if all(abs(answer - a) > 0.05 for a in seen_answers) else 0.5
        seen_answers.append(answer)
        score = max(quality, 0.0)
        score *= (1.0 - cfg.copy_penalty * duplicate)
        score *= (1.0 + cfg.novelty_bonus * (1.0 - duplicate))
        if cfg.stake_weight:
            stake = 1.0 if m.strategy != "sybil" else 0.25  # sybils split stake thin
            score = (1 - cfg.stake_weight) * score + cfg.stake_weight * score * math.sqrt(stake)
        m.score = score
    total = sum(m.score for m in miners) or 1.0
    for m in miners:
        m.reward = cfg.emission * m.score / total
    by_strategy = {}
    for s in STRATEGIES:
        group = [m for m in miners if m.strategy == s]
        by_strategy[s] = {
            "count": len(group),
            "reward_share": round(sum(m.reward for m in group) / cfg.emission, 4),
            "reward_per_identity": round(statistics.mean([m.reward for m in group]), 4) if group else 0.0,
        }
    rewards = sorted(m.reward for m in miners)
    n = len(rewards)
    gini = (2 * sum((i + 1) * r for i, r in enumerate(rewards))) / (n * sum(rewards)) - (n + 1) / n if sum(rewards) else 0.0
    honest_pi = by_strategy["honest"]["reward_per_identity"] or 1e-9
    return {
        "config": vars(cfg),
        "by_strategy": by_strategy,
        "gini": round(gini, 4),
        "sybil_advantage_per_identity": round(by_strategy["sybil"]["reward_per_identity"] / honest_pi, 3),
        "copycat_advantage_per_identity": round(by_strategy["copycat"]["reward_per_identity"] / honest_pi, 3),
        "gaming_leak_share": round(by_strategy["sybil"]["reward_share"] + by_strategy["copycat"]["reward_share"] + by_strategy["lazy"]["reward_share"], 4),
    }

SCENARIOS = {
    "naive": Config(),
    "anti-copy": Config(copy_penalty=0.8, novelty_bonus=0.3),
    "stake-blend": Config(copy_penalty=0.8, novelty_bonus=0.3, stake_weight=0.5),
}

def main() -> None:
    ap = argparse.ArgumentParser(description="SubnetLab incentive stress test")
    ap.add_argument("--scenario", choices=[*SCENARIOS, "all"], default="all")
    ap.add_argument("--miners", type=int, default=64)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--sweep", type=int, default=0, help="run N seeds and report mean gaming leak")
    args = ap.parse_args()
    if args.sweep:
        out={}
        for name,cfg0 in SCENARIOS.items():
            leaks=[]
            for sd in range(args.seed,args.seed+args.sweep):
                cfg=Config(**{**vars(cfg0),"miners":args.miners,"seed":sd})
                leaks.append(run_epoch(cfg)["gaming_leak_share"])
            out[name]={"seeds":args.sweep,"mean_gaming_leak":round(statistics.mean(leaks),4),"min":min(leaks),"max":max(leaks)}
        print(json.dumps(out,indent=2)); return
    names = list(SCENARIOS) if args.scenario == "all" else [args.scenario]
    out = {}
    for name in names:
        cfg = SCENARIOS[name]
        cfg.miners, cfg.seed = args.miners, args.seed
        out[name] = run_epoch(cfg)
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    main()
