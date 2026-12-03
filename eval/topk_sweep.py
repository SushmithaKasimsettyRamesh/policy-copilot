"""Top-k is a precision-recall tradeoff — prove it with numbers, don't guess.
Sweeps k and prints recall@k vs precision@k so you pick the k where recall
flattens. Run: python -m eval.topk_sweep"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from eval.run_eval import evaluate

if __name__ == "__main__":
    print(f"{'k':>3} {'recall@k':>9} {'precision@k':>12} {'MRR':>6}")
    for k in (1, 3, 5, 10, 20):
        r = evaluate(k=k, wide_k=max(20, k), verbose=False)
        print(f"{k:>3} {r['hit@k (recall)']:>9} {r['precision@k']:>12} {r['MRR']:>6}")
    print("\nPick the smallest k where recall flattens; past it you only add noise, tokens and cost.")
