def is_legal(ball):
    return ball["extra"] not in ("wide", "noball")

def summarise(balls):
    """Score for one innings. ball["runs"] is every run from that delivery."""
    runs = sum(b["runs"] for b in balls)
    legal = sum(is_legal(b) for b in balls)
    return {
        "runs": runs,
        "wickets": sum(b["wicket"] for b in balls),
        "overs": f"{legal // 6}.{legal % 6}",
        "run_rate": round(runs * 6 / legal, 2) if legal else 0.0,
    }