import numpy as np
import matplotlib.pyplot as plt
from scipy.spatial import KDTree
from math import sqrt
from matplotlib import font_manager
import os

# Set random seed for reproducibility
np.random.seed(42)

font_path = 'cmunrm.ttf'
if os.path.exists(font_path):
    font_manager.fontManager.addfont(font_path)
    # Use 'CMU Serif' as the font family name for cmunrm.ttf
    plt.rcParams['font.family'] = 'CMU Serif'
    # Verify the font family name (for debugging, optional)
    font = font_manager.FontProperties(fname=font_path)
    print(f"Loaded font: {font.get_name()}")
else:
    print(f"Warning: Font file '{font_path}' not found. Using default font.")
    plt.rcParams['font.family'] = 'DejaVu Sans'  # Fallback to default

def van_der_corput(k, base):
    v = 0.0
    factor = 1.0 / base
    while k > 0:
        digit = k % base
        v += digit * factor
        factor /= base
        k //= base
    return v

def halton_sequence(n, dim=2):
    bases = [2, 3]  # Primes for 2D
    samples = np.zeros((n, dim))
    for i in range(n):
        for j in range(dim):
            samples[i, j] = van_der_corput(i + 1, bases[j])
    return samples

def compute_dispersion(points, resolution=500):
    tree = KDTree(points)
    x = np.linspace(0, 1, resolution)
    y = np.linspace(0, 1, resolution)
    X, Y = np.meshgrid(x, y)
    grid_points = np.c_[X.ravel(), Y.ravel()]
    min_dist_to_points = tree.query(grid_points)[0]
    dist_to_boundary = np.minimum.reduce([grid_points[:, 0], 1 - grid_points[:, 0], grid_points[:, 1], 1 - grid_points[:, 1]])
    values = np.minimum(min_dist_to_points, dist_to_boundary)
    max_idx = np.argmax(values)
    r = values[max_idx]
    center = grid_points[max_idx]
    return center, r

def get_grid_dimensions(n):
    min_diff = float('inf')
    best_rows = 1
    best_cols = n
    for i in range(1, int(sqrt(n)) + 1):
        if n % i == 0:
            rows = i
            cols = n // i
            diff = abs(rows - cols)
            if diff < min_diff:
                min_diff = diff
                best_rows = rows
                best_cols = cols
    return best_rows, best_cols

def near_minimal_dispersion_samples():
    # Staggered 6x6 lattice for N=36 on the unit square, close to the
    # Euclidean covering / dispersion optimum. Parameters were obtained by
    # minimizing the covering radius of this lattice family.
    y0, y1 = 0.06621005, 0.93378992
    x_even0, dx_even = 0.03424653, 0.1757991
    x_odd0, dx_odd = 0.08675802, 0.17808219
    ys = np.linspace(y0, y1, 6)
    points = []
    for i, y in enumerate(ys):
        if i % 2 == 0:
            xs = x_even0 + dx_even * np.arange(6)
        else:
            xs = x_odd0 + dx_odd * np.arange(6)
        points.append(np.c_[xs, np.full(6, y)])
    return np.clip(np.vstack(points), 0.0, 1.0)

N = 36
tick_fontsize = 20  # Adjustable tick fontsize

# Generate samples
points_random = np.random.rand(N, 2)
points_halton = halton_sequence(N)

# Uniform grid
rows, cols = get_grid_dimensions(N)
x_coords = np.linspace(0.5 / cols, 1 - 0.5 / cols, cols)
y_coords = np.linspace(0.5 / rows, 1 - 0.5 / rows, rows)
X, Y = np.meshgrid(x_coords, y_coords)
points_uniform = np.c_[X.ravel(), Y.ravel()]
points_minimal = near_minimal_dispersion_samples()

# Compute dispersion for each
center_random, r_random = compute_dispersion(points_random)
center_halton, r_halton = compute_dispersion(points_halton)
center_uniform, r_uniform = compute_dispersion(points_uniform)
center_minimal, r_minimal = compute_dispersion(points_minimal)
print(f"Dispersion radii: random={r_random:.4f}, halton={r_halton:.4f}, "
      f"uniform={r_uniform:.4f}, near-minimal={r_minimal:.4f}")

# Plot Random Sampling
fig, ax = plt.subplots(figsize=(6, 6))
ax.scatter(points_random[:, 0], points_random[:, 1], color='black', s=20)
circle_random = plt.Circle(center_random, r_random, color='gray', fill=False, linewidth=2)
ax.add_patch(circle_random)
ax.plot(center_random[0], center_random[1], 'x', color='black', markersize=5)
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.set_aspect('equal')
ax.tick_params(axis='both', which='major', labelsize=tick_fontsize)
plt.tight_layout()
plt.savefig('dispersion_random.png', bbox_inches='tight')
plt.close()

# Plot Halton Sampling
fig, ax = plt.subplots(figsize=(6, 6))
ax.scatter(points_halton[:, 0], points_halton[:, 1], color='black', s=20)
circle_halton = plt.Circle(center_halton, r_halton, color='gray', fill=False, linewidth=2)
ax.add_patch(circle_halton)
ax.plot(center_halton[0], center_halton[1], 'x', color='black', markersize=5)
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.set_aspect('equal')
ax.tick_params(axis='both', which='major', labelsize=tick_fontsize)
plt.tight_layout()
plt.savefig('dispersion_halton.png', bbox_inches='tight')
plt.close()

# Plot Uniform Grid
fig, ax = plt.subplots(figsize=(6, 6))
ax.scatter(points_uniform[:, 0], points_uniform[:, 1], color='black', s=20)
circle_uniform = plt.Circle(center_uniform, r_uniform, color='gray', fill=False, linewidth=2)
ax.add_patch(circle_uniform)
ax.plot(center_uniform[0], center_uniform[1], 'x', color='black', markersize=5)
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.set_aspect('equal')
ax.tick_params(axis='both', which='major', labelsize=tick_fontsize)
plt.tight_layout()
plt.savefig('dispersion_uniformgrid.png', bbox_inches='tight')
plt.close()

# Plot Near-Minimal Dispersion Samples
fig, ax = plt.subplots(figsize=(6, 6))
ax.scatter(points_minimal[:, 0], points_minimal[:, 1], color='black', s=20)
circle_minimal = plt.Circle(center_minimal, r_minimal, color='gray', fill=False, linewidth=2)
ax.add_patch(circle_minimal)
ax.plot(center_minimal[0], center_minimal[1], 'x', color='black', markersize=5)
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.set_aspect('equal')
ax.tick_params(axis='both', which='major', labelsize=tick_fontsize)
plt.tight_layout()
plt.savefig('dispersion_minimal.png', bbox_inches='tight')
plt.close()
