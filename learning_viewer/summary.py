"""Condenses a whole run into the few numbers needed to compare it with others."""

from .explain import start_and_end


def thin(points, most):
    """Averages neighbouring points until at most `most` are left."""
    size = -(-len(points) // most) or 1
    groups = [points[i : i + size] for i in range(0, len(points), size)]
    return [[g[-1][0], sum(p[1] for p in g) / len(g)] for g in groups]


def summarize(history, quiz):
    losses = [loss for _, loss in history.points]
    return {
        "steps": history.steps,
        "points": thin(history.points, 200),
        "final_loss": start_and_end(losses)[1] if losses else None,
        "lowest_loss": min(losses, default=None),
        "quiz": quiz.best
        and {
            "total": quiz.total,
            "right": quiz.rounds[-1]["right"],
            "best": quiz.best[1],
            "best_step": quiz.best[0],
            "losses": [[r["step"], r["loss"]] for r in quiz.rounds if r["loss"] is not None],
        },
    }
