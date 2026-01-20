"""Statistical utilities for drift detection."""

from typing import Any

import numpy as np
import numpy.typing as npt


def compute_histogram(
    data: npt.NDArray[Any],
    bins: int = 20,
    range_vals: tuple[float, float] | None = None,
) -> tuple[npt.NDArray[np.floating[Any]], npt.NDArray[np.floating[Any]]]:
    """Compute normalized histogram.

    Args:
        data: Input data array.
        bins: Number of histogram bins.
        range_vals: Optional (min, max) range for bins.

    Returns:
        Tuple of (normalized_counts, bin_edges).
    """
    counts, edges = np.histogram(data, bins=bins, range=range_vals)
    # Normalize to get probabilities
    probs = counts / counts.sum()
    return probs, edges


def compute_quantile_bins(
    data: npt.NDArray[Any],
    n_bins: int = 10,
) -> npt.NDArray[np.floating[Any]]:
    """Compute quantile-based bin edges.

    Args:
        data: Input data array.
        n_bins: Number of bins.

    Returns:
        Array of bin edges.
    """
    quantiles = np.linspace(0, 100, n_bins + 1)
    edges = np.percentile(data, quantiles)
    # Ensure unique edges
    edges = np.unique(edges)
    return edges


def bin_data(
    data: npt.NDArray[Any],
    bin_edges: npt.NDArray[Any],
) -> npt.NDArray[np.floating[Any]]:
    """Bin data and return normalized counts.

    Args:
        data: Input data array.
        bin_edges: Bin edges for histogram.

    Returns:
        Normalized bin counts (probabilities).
    """
    counts, _ = np.histogram(data, bins=bin_edges)
    # Add small epsilon to avoid division by zero
    probs = (counts + 1e-10) / (counts.sum() + 1e-10 * len(counts))
    return probs


def compute_category_counts(
    data: npt.NDArray[Any],
) -> dict[Any, int]:
    """Compute counts for categorical data.

    Args:
        data: Input categorical data.

    Returns:
        Dictionary mapping categories to counts.
    """
    unique, counts = np.unique(data, return_counts=True)
    return dict(zip(unique, counts))


def align_distributions(
    ref_counts: dict[Any, int],
    cur_counts: dict[Any, int],
) -> tuple[npt.NDArray[np.floating[Any]], npt.NDArray[np.floating[Any]]]:
    """Align two categorical distributions to same categories.

    Args:
        ref_counts: Reference category counts.
        cur_counts: Current category counts.

    Returns:
        Tuple of (ref_probs, cur_probs) with aligned categories.
    """
    all_categories = set(ref_counts.keys()) | set(cur_counts.keys())
    ref_total = sum(ref_counts.values()) or 1
    cur_total = sum(cur_counts.values()) or 1

    ref_probs = []
    cur_probs = []

    for cat in sorted(all_categories):
        ref_probs.append(ref_counts.get(cat, 0) / ref_total)
        cur_probs.append(cur_counts.get(cat, 0) / cur_total)

    return np.array(ref_probs), np.array(cur_probs)


def add_smoothing(
    probs: npt.NDArray[np.floating[Any]],
    epsilon: float = 1e-10,
) -> npt.NDArray[np.floating[Any]]:
    """Add smoothing to probability distribution.

    Args:
        probs: Probability array.
        epsilon: Smoothing factor.

    Returns:
        Smoothed probability array.
    """
    smoothed = probs + epsilon
    return smoothed / smoothed.sum()


def kl_divergence(
    p: npt.NDArray[np.floating[Any]],
    q: npt.NDArray[np.floating[Any]],
) -> float:
    """Compute KL divergence D(P || Q).

    Args:
        p: First probability distribution.
        q: Second probability distribution.

    Returns:
        KL divergence value.
    """
    # Add smoothing
    p = add_smoothing(p)
    q = add_smoothing(q)
    return float(np.sum(p * np.log(p / q)))


def js_divergence(
    p: npt.NDArray[np.floating[Any]],
    q: npt.NDArray[np.floating[Any]],
) -> float:
    """Compute Jensen-Shannon divergence.

    The JS divergence is symmetric and bounded [0, 1] when using log base 2.

    Args:
        p: First probability distribution.
        q: Second probability distribution.

    Returns:
        JS divergence value.
    """
    # Add smoothing
    p = add_smoothing(p)
    q = add_smoothing(q)

    m = (p + q) / 2
    return float(0.5 * np.sum(p * np.log2(p / m)) + 0.5 * np.sum(q * np.log2(q / m)))


def compute_statistics(
    data: npt.NDArray[Any],
) -> dict[str, float]:
    """Compute summary statistics for numeric data.

    Args:
        data: Input numeric data.

    Returns:
        Dictionary of statistics.
    """
    clean_data = data[np.isfinite(data)]
    if len(clean_data) == 0:
        return {
            "mean": 0.0,
            "std": 0.0,
            "min": 0.0,
            "max": 0.0,
            "median": 0.0,
            "q25": 0.0,
            "q75": 0.0,
            "n": 0.0,
        }

    return {
        "mean": float(np.mean(clean_data)),
        "std": float(np.std(clean_data)),
        "min": float(np.min(clean_data)),
        "max": float(np.max(clean_data)),
        "median": float(np.median(clean_data)),
        "q25": float(np.percentile(clean_data, 25)),
        "q75": float(np.percentile(clean_data, 75)),
        "n": float(len(clean_data)),
    }
