# from imcf_eda.model import AcquisitionSettings
from pulp import LpMinimize, LpProblem, LpVariable, lpSum, LpBinary
import numpy as np



def cover_with_squares(points, square_size):
    points = np.array(points)
    uncovered_points = set(map(tuple, points))
    squares = []

    while uncovered_points:
        best_cover = set()
        best_center = None
        max_min_distance_to_border = 0

        for point in uncovered_points:
            x, y = point
            # Calculate potential square positions to maximize the distance to the border
            candidates = [
                (x - square_size / 2, y - square_size / 2),
                (x - square_size / 2, y + square_size / 2 - square_size),
                (x + square_size / 2 - square_size, y - square_size / 2),
                (x + square_size / 2 - square_size,
                 y + square_size / 2 - square_size)
            ]

            for cx, cy in candidates:
                current_cover = set((px, py) for px, py in uncovered_points
                                    if cx <= px < cx + square_size and cy <= py < cy + square_size)
                if current_cover:
                    min_distance_to_border = min(
                        min(px - cx, cx + square_size - px,
                            py - cy, cy + square_size - py)
                        for px, py in current_cover)

                    if min_distance_to_border > max_min_distance_to_border:
                        max_min_distance_to_border = min_distance_to_border
                        best_cover = current_cover
                        best_center = (cx, cy)

        # Place the square at the best position found
        squares.append(best_center)
        uncovered_points -= best_cover
    plot_squares(points, square_size, squares)
    return squares


def cover_with_squares_max_distance(points, square_size):
    points = np.array(points)
    uncovered_points = set(map(tuple, points))
    squares = []

    while uncovered_points:
        print("Running max dis")
        best_cover = set()
        best_center = None
        max_min_distance_to_border = 0

        for point in uncovered_points:
            x, y = point
            # Calculate the center of the square to maximize distance to the border
            center_x = x - (x % square_size) + square_size / 2
            center_y = y - (y % square_size) + square_size / 2

            # Calculate the bottom-left corner of the square based on the center
            cx, cy = center_x - square_size / 2, center_y - square_size / 2

            current_cover = set((px, py) for px, py in uncovered_points
                                if cx <= px < cx + square_size and cy <= py < cy + square_size)
            if current_cover:
                min_distance_to_border = min(
                    min(px - cx, cx + square_size - px,
                        py - cy, cy + square_size - py)
                    for px, py in current_cover)

                if min_distance_to_border > max_min_distance_to_border:
                    max_min_distance_to_border = min_distance_to_border
                    best_cover = current_cover
                    best_center = (cx, cy)

        # Place the square at the best position found
        if best_center:
            squares.append(best_center)
            uncovered_points -= best_cover
    plot_squares(points, square_size, squares)
    return squares


def cover_with_squares_min_distance(points, square_size):
    points = np.array(points)
    uncovered_points = set(map(tuple, points))
    squares = []

    while uncovered_points:
        # Find the point that covers the most other points when a square is placed around it
        best_cover = set()
        best_point = None

        for point in uncovered_points:
            x, y = point
            current_cover = set((px, py) for px, py in uncovered_points
                                if x <= px < x + square_size and y <= py < y + square_size)

            if len(current_cover) > len(best_cover):
                best_cover = current_cover
                best_point = point

        # Place the square around the best point found
        squares.append(best_point)
        uncovered_points -= best_cover
    plot_squares(points, square_size, squares)

    return squares

import time
def cover_with_squares_ilp(points, square_size, padding, plot=False):
    t0 = time.perf_counter()
    if len(points) == 0:
        print("WARNING: NO DETECTIONS")
        return[(0, 0)]
    # Convert points to numpy array for vectorized operations
    points = np.array(points)
    
    # Determine the bounding box for the points
    min_x, min_y = np.min(points, axis=0)
    max_x, max_y = np.max(points, axis=0)
    
    print("Time to compute bounds:", time.perf_counter() - t0)
    
    # Define the ILP problem
    print("Defining problem...")
    prob = LpProblem("MinimizeSquares", LpMinimize)
    
    print("Time after defining problem:", time.perf_counter() - t0)
    
    # Define the grid of potential square positions, but only within the bounds of the points with some padding
    step = square_size / 100
    grid_x = np.arange(min_x - padding - square_size/2, max_x + padding + square_size/2, step)
    grid_y = np.arange(min_y - padding - square_size/2, max_y + padding + square_size/2, step)
    
    print("Time after making grid:", time.perf_counter() - t0)
    
    # Create binary variables for each potential square position, but only include squares within the padded bounds
    square_vars = LpVariable.dicts("Square", (grid_x, grid_y), cat=LpBinary)
    
    # Objective: minimize the number of squares used, but only include squares near the points
    prob += lpSum(square_vars[x][y] for x in grid_x for y in grid_y)
    
    print("Time after defining objective:", time.perf_counter() - t0)
    
    # Constraints: each point must be covered by at least one square
    for px, py in points:
        # Precompute the potential grid squares that could cover the point (px, py)
        possible_x = grid_x[(grid_x + padding <= px) & (grid_x + square_size - padding > px)]
        possible_y = grid_y[(grid_y + padding <= py) & (grid_y + square_size - padding > py)]
        
        # Add a constraint that the point must be covered by at least one square
        prob += lpSum(square_vars[x][y] for x in possible_x for y in possible_y) >= 1
    print(time.perf_counter() - t0)
    # Solve the problem
    print("Solve...")
    prob.solve()
    print(time.perf_counter() - t0)
    print("Squares to positions...")
    # Extract the positions of the placed squares
    solution = [(x, y)
                for x in grid_x for y in grid_y if square_vars[x][y].varValue == 1]
    print(time.perf_counter() - t0)

    print("Optimize square positions")
    optimized_solution = []
    
    for square_x, square_y in solution:
        # Find all points covered by this square
        covered_points = []
        for px, py in points:
            if (square_x + padding <= px <= square_x + square_size - padding and
                square_y + padding <= py <= square_y + square_size - padding):
                covered_points.append((px, py))
        
        if covered_points:
            # Optimize position for these specific points
            best_pos = optimize_square_position(covered_points, square_size, padding)
            optimized_solution.append(best_pos)
        else:
            optimized_solution.append((square_x, square_y))

    if plot:
        import matplotlib.pyplot as plt
        plot_squares(points, square_size, solution, 'red')
        plot_squares(points, square_size, optimized_solution, 'blue')
        plt.show()

    return optimized_solution

from scipy.optimize import minimize
def optimize_square_position(covered_points, square_size, padding):
    
    points = np.array(covered_points)
    
    def objective(pos):
        x, y = pos
        min_border_distances = []
        
        for px, py in points:
            # Check if point is still covered
            if not (x + padding <= px <= x + square_size - padding and
                    y + padding <= py <= y + square_size - padding):
                return 1e6  # Huge penalty if point not covered
            
            # Calculate distance to borders
            dist_to_left = px - (x + padding)
            dist_to_right = (x + square_size - padding) - px
            dist_to_bottom = py - (y + padding)
            dist_to_top = (y + square_size - padding) - py
            
            min_border_dist = min(dist_to_left, dist_to_right, dist_to_bottom, dist_to_top)
            min_border_distances.append(min_border_dist)
        
        # Maximize the minimum border distance (minimize negative)
        return -min(min_border_distances)
    
    # Initial guess: centroid of points
    initial_x = np.mean(points[:, 0]) - square_size/2
    initial_y = np.mean(points[:, 1]) - square_size/2
    
    result = minimize(objective, [initial_x, initial_y], method='SLSQP')
    
    return tuple(result.x)

def plot_squares(points, square_size, squares, color):
    import matplotlib.pyplot as plt
    plt.scatter(*zip(*points), c=color, label='Points')
    offset = AcquisitionSettings().min_border_distance
    for (x, y) in squares:
        plt.gca().add_patch(plt.Rectangle((x-offset, y-offset),
                                          square_size + offset*2, square_size + offset*2,
                                          fill=None, edgecolor=color, linewidth=2))

    plt.xlabel('X')
    plt.ylabel('Y')
    plt.legend()
    plt.title('Points and Covering Squares')
    plt.axis('equal')


if __name__ == "__main__":
    class AcquisitionSettings:
        min_border_distance: float = 1.
        z_offset = 0 # 77.9
        x_offset  = -13.2
        y_offset  = -33.7
        # ('100x', '10x', '25x', '40x', '4x', '60x')
        pixel_size_config: str= '100x'

        objective:  str = '100x'
        autofocus: bool = False

    # Generate example positions similar to your actual data
    np.random.seed(42)
    
    # Create clustered points at coordinates similar to your data
    clusters = [
        (14700, 1350),  # Bottom left cluster
        (15200, 1400),  # Bottom right cluster
        (14900, 1700),  # Top middle cluster
        (15200, 1600)   # Top right cluster
    ]
    
    points = []
    for cx, cy in clusters:
        # Add 3-4 points around each cluster center
        cluster_size = np.random.randint(3, 5)
        cluster_points = np.random.normal(loc=[cx, cy], scale=[30, 30], size=(cluster_size, 2))
        points.extend(cluster_points)
    
    # Convert to numpy array
    points = np.array(points)
    
    # Parameters to try
    square_size = 300.0  # Size of each square
    padding = 10.0      # Minimum distance from point to square edge
    
    print(f"Testing with {len(points)} points")
    print(f"Square size: {square_size}, Padding: {padding}")
    
    # Run the algorithm
    squares = cover_with_squares_ilp(points, square_size, padding, plot=True)
