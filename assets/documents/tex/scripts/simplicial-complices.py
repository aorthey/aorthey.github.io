import numpy as np
import matplotlib.pyplot as plt
from scipy.spatial.distance import cdist
import networkx as nx
from matplotlib.path import Path

# Configuration parameters
FONTSIZE = 18

def generate_simplicial_complex(positive_samples, negative_samples,
                                epsilon=np.inf, boundary=None,
                                disable_circles=True, fontsize=FONTSIZE,
                                save_filename=None):
    """
    Generate a Vietoris-Rips simplicial complex in 2D from positive and negative samples,
    scaled to the unit square [0,1] x [0,1].

    Parameters:
    - positive_samples: list of [x, y] or np.array (n, 2) - positive points in S
    - negative_samples: list of [x, y] or np.array (m, 2) - negative points outside S
    - epsilon: float - maximum ball radius
    - boundary: np.array (k, 2) - optional boundary points to plot dashed
    - disable_circles: bool - if True, do not plot circles around positive samples
    - fontsize: int - fontsize for axis tick labels

    Returns:
    - complex: set of frozensets representing the simplices (vertices, edges, triangles)
    - Plots the points, balls (if not disabled), and simplicial complex in grayscale
    """
    V = np.array(positive_samples)
    W = np.array(negative_samples)
    n = V.shape[0]

    if W.shape[0] == 0:
        alphas = np.full(n, epsilon)
    else:
        dists_to_neg = cdist(V, W)
        min_dists = np.min(dists_to_neg, axis=1)
        alphas = np.minimum(min_dists, epsilon)

    # Compute pairwise distances between positives
    pair_dists = cdist(V, V)

    # Build graph: edge if dist <= alpha_i + alpha_j
    G = nx.Graph()
    G.add_nodes_from(range(n))
    for i in range(n):
        for j in range(i + 1, n):
            if pair_dists[i, j] <= alphas[i] + alphas[j]:
                G.add_edge(i, j)

    # Find triangles
    triangles = []
    for i in range(n):
        for j in range(i + 1, n):
            for k in range(j + 1, n):
                if G.has_edge(i, j) and G.has_edge(j, k) and G.has_edge(k, i):
                    triangles.append([i, j, k])

    # Build the complex as set of frozensets
    simplicial_complex = set()
    # Vertices
    for i in range(n):
        simplicial_complex.add(frozenset([i]))
    # Edges
    for edge in G.edges():
        simplicial_complex.add(frozenset(edge))
    # Triangles
    for tri in triangles:
        simplicial_complex.add(frozenset(tri))

    # Plot
    fig, ax = plt.subplots()

    # Draw boundary with very light gray fill
    if boundary is not None:
        ax.fill(boundary[:, 0], boundary[:, 1], color=(0.95, 0.95, 0.95), zorder=0)
        ax.plot(boundary[:, 0], boundary[:, 1], color='gray', linestyle='--', linewidth=1, zorder=0)

    # Positive samples as gray dots
    ax.scatter(V[:, 0], V[:, 1], c='gray', label='Positive samples', s=30, zorder=2)
    # Negative samples as black crosses
    if len(W) > 0:
        ax.scatter(W[:, 0], W[:, 1], c='gray', marker='x', label='Negative samples', s=10, zorder=2)

    # Solid circles around positives, if not disabled
    if not disable_circles:
        for i in range(n):
            circle = plt.Circle(V[i], alphas[i], color='gray', fill=False, linewidth=1)
            ax.add_patch(circle)

    # Edges in gray
    for edge in G.edges():
        pts = V[list(edge)]
        ax.plot(pts[:, 0], pts[:, 1], 'gray', linewidth=1, zorder=1)

    # Triangles in gray
    for tri in triangles:
        pts = V[tri]
        ax.fill(pts[:, 0], pts[:, 1], 'gray', alpha=0.2, zorder=1)

    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_aspect('equal')
    ax.set_xlabel('x',fontsize=30)
    ax.set_ylabel('y', rotation=0, labelpad=20, fontsize=30)

    ax.tick_params(labelsize=fontsize)
    #plt.title('Vietoris-Rips Simplicial Complex')
    plt.savefig(save_filename, dpi=300, bbox_inches='tight')
    #plt.show()

    return simplicial_complex

if __name__ == "__main__":
    N = 200  # Total number of samples

    # Generate random samples within [0,1] x [0,1]
    samples = np.random.rand(N, 2)

    # Define bean-like structure (limaçon)
    theta = np.linspace(0, 2 * np.pi, 1000)
    a = 0.33
    b = 0.6
    r = a * (1 + b * np.cos(theta))
    boundary_x = 0.5 + r * np.cos(theta)
    boundary_y = 0.5 + r * np.sin(theta)
    boundary = np.column_stack((boundary_x, boundary_y))

    # Create path for containment check
    bean_path = Path(boundary)

    # Classify samples
    inside = bean_path.contains_points(samples)
    positives = samples[inside]
    negatives = samples[~inside]

    # Scale all points and boundary together
    all_points = np.vstack((positives, negatives)) if len(positives) > 0 and len(negatives) > 0 else positives if len(positives) > 0 else negatives
    min_coords = np.min(all_points, axis=0)
    max_coords = np.max(all_points, axis=0)
    ranges = max_coords - min_coords
    ranges[ranges == 0] = 1
    def scale(pts):
        return (pts - min_coords) / ranges * 0.95 + 0.025

    samples = scale(samples)

    positives_scaled = scale(positives)
    negatives_scaled = scale(negatives)
    boundary_scaled = scale(boundary)

    # Generate simplicial complexes for different sample sizes
    sample_sizes = [40, 60, 80, 160]
    epsilon = 0.15

    for n in sample_sizes:
        n_samples = samples[:n]
        pos_subset = n_samples[inside[:n]]
        neg_subset = n_samples[~inside[:n]]
        title = f'Vietoris-Rips Simplicial Complex ({n} Samples)'
        filename = f'simplicial_complex_{n}.png'

        complex_ = generate_simplicial_complex(
            pos_subset,
            neg_subset,
            epsilon=epsilon,
            boundary=boundary_scaled,
            disable_circles=True,
            fontsize=FONTSIZE,
            save_filename=filename
        )
